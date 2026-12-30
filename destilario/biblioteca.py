#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Destilario · Biblioteca: buscar en todo lo convertido y copiar el pasaje con su cita.

Sin ventana, sin modelos y sin internet. Lee el _content_list.json que deja cada
conversión (cada párrafo con su página) y lo guarda en un índice de SQLite FTS5
en %APPDATA%\\Destilario\\biblioteca.db. Los documentos no se tocan. El índice
contiene una copia del texto: borrarlo no pierde nada salvo los autores y años
escritos a mano, porque se rehace solo.

Reglas:
  - Nunca se inventa una página. Si no se conoce la impresa, la cita dice
    "p. 12 del PDF" y la ventana lo advierte.
  - La página es la del pasaje, no la del comienzo del párrafo: de cada párrafo
    que cruza de página se guarda en qué palabra cambia (ver cotejo.py).
  - Nunca se inventa un autor. Salen del encabezado del .md, de Zotero, del
    nombre del archivo si sigue un patrón inequívoco de autor y año, o de lo
    que escriba la persona.

Uso desde consola:  python -m destilario.biblioteca CARPETA [CARPETA...] --buscar "texto"
"""

from collections import Counter
import html
import json
import os
from concurrent.futures import as_completed
from pathlib import Path
import re
import sqlite3
import threading
import unicodedata

from destilario import cotejo, identidad, lector, pulido

SUFIJO = "_content_list.json"
VERSION_INDICE = 4          # subirlo obliga a reindexar (conservando tabla manual)
PROFUNDIDAD = 3             # carpetas hacia adentro que se miran
NO_ENTRAR = {"images", "node_modules", "__pycache__", "venv", ".venv", ".git", "version_anterior"}
TIPOS = {"text", "list", "page_footnote"}      # "ref_text" no: es obra de otros
LARGO_PASAJE = 60           # palabras: hasta aquí se copia el párrafo entero

_RE_ETIQUETA = re.compile(r"</?[a-zA-Z][^>]*>")
_RE_ESCAPE = re.compile(r"\\([#_*\[\]()&%$])")

# "Rojas, F. (2015). Condiciones...": una entrada de la lista de referencias que
# el motor tomó por párrafo. Copiarla como pasaje del documento le atribuiría a
# su autor el título de otra obra.
_RE_REFERENCIA = re.compile(
    r"^[\W\d]{0,8}[A-ZÁÉÍÓÚÑ][\w'’\-]+(?: [A-ZÁÉÍÓÚÑ][\w'’\-]+)?, (?:[A-ZÁÉÍÓÚÑ]\. ?-?){1,3}"
    r"[^()]{0,300}\((?:1[5-9]\d\d|20\d\d|n\.? ?d|s\.? ?f|en prensa|in press)[^)]*\)")

# Palabras de documentos/títulos que nunca deben confundirse con apellidos de autor.
_NO_AUTOR = {
    "guion", "clase", "capitulo", "cap", "ley", "manual", "resolucion", "decreto",
    "informe", "percepcion", "analisis", "procesos", "terapia", "data", "future",
    "neural", "lenguaje", "pensamiento", "inteligencia", "motivacion", "emociones",
    "dialnet", "lectura", "documento", "articulo", "ensayo", "taller", "examen",
    "parcial", "anexo", "plan", "programa", "guia", "protocolo", "memoria",
    "resumen", "ficha", "tabla", "figura", "cuadro", "proyecto", "propuesta",
    "convocatoria", "acta", "certificado", "formato", "constancia", "boletin",
    "revista", "libro", "cuaderno", "modulo", "unidad", "sesion", "semana",
    "tema", "diapositivas", "presentacion", "introduccion", "historia", "curso",
    "guia", "notas", "apuntes", "bibliografia", "referencias", "norma", "acuerdo",
    "politica", "estrategia", "estudio", "investigacion", "salud", "mental",
    "psicologia", "psicologias", "final", "borrador", "copia", "version",
}
_CONECTORES_AUTOR = {"y", "e", "and", "&", "et", "al", "de", "del", "la", "las", "los", "van", "von", "da", "dos", "di"}

_LOCKS_GUARD = threading.Lock()
_DB_LOCKS: dict[str, threading.RLock] = {}


def _lock_para(ruta: str) -> threading.RLock:
    clave = ":memory:" if ruta == ":memory:" else os.path.normcase(str(Path(ruta).resolve()))
    with _LOCKS_GUARD:
        lock = _DB_LOCKS.get(clave)
        if lock is None:
            lock = threading.RLock()
            _DB_LOCKS[clave] = lock
        return lock


# ----------------------------------------------------------------------
#  Texto
# ----------------------------------------------------------------------
def limpio(t):
    if not isinstance(t, str):
        return ""
    t = _RE_ESCAPE.sub(r"\1", html.unescape(_RE_ETIQUETA.sub("", t)))
    return re.sub(r"\s+", " ", t).strip()


def es_sumario(t):
    """Una tabla de contenido leída como párrafo: mucho texto casi sin
    puntuación. Repite las palabras clave y taparía los pasajes de verdad."""
    palabras = len(t.split())
    return palabras >= 40 and len(re.findall(r"[.,;:?!](?=\s|$)", t)) * 25 < palabras


def plano(t):
    """Sin tildes y en minúsculas, letra por letra: las posiciones coinciden
    con las del texto de entrada, que es lo que permite resaltar."""
    salida = []
    for c in t:
        base = unicodedata.normalize("NFD", c)[0].lower()
        salida.append(base if len(base) == 1 else c)
    return "".join(salida)


def terminos(consulta):
    """[(texto, es_frase)]: lo que va entre comillas se busca seguido."""
    hallados = []
    consulta = re.sub("[«»“”]", '"', unicodedata.normalize("NFC", consulta or ""))
    for frase, suelta in re.findall(r'"([^"]+)"|([^\s"]+)', consulta):
        palabras = re.findall(r"\w+", frase or suelta)
        if not palabras:
            continue
        if frase:
            hallados.append((" ".join(palabras), True))
        else:
            hallados.extend((p, False) for p in palabras)
    return hallados


def consulta_fts(consulta):
    """Cada palabra vale también como comienzo de otra ("migra" encuentra
    migrantes). Van entre comillas para que AND, OR o un guion escritos por la
    persona no se lean como órdenes de SQLite."""
    return " AND ".join(f'"{t}"' if frase else f'"{t}"*' for t, frase in terminos(consulta))


def marcas(texto, consulta):
    """Tramos (inicio, fin) del texto que coinciden con lo buscado."""
    p = plano(texto)
    tramos = []
    for t, frase in terminos(consulta):
        t = plano(t)
        patron = (r"\b" + r"\W+".join(map(re.escape, t.split())) + r"\b") if frase \
            else r"\b" + re.escape(t) + r"\w*"
        tramos += [m.span() for m in re.finditer(patron, p)]
    salida = []
    for a, b in sorted(tramos):
        if salida and a <= salida[-1][1]:
            salida[-1] = (salida[-1][0], max(b, salida[-1][1]))
        else:
            salida.append((a, b))
    return salida


_RE_FRASE = re.compile(r"(?<=[.!?…])[\"”»’)]*\s+(?=[\"“«¿¡(]?[A-ZÁÉÍÓÚÑ])")
_ABREVIADA = re.compile(r"(?:\b(?:et al|p|pp|cf|ed|eds|vol|no|núm|dr|dra|sr|sra|etc|vs|fig|cap|ej|art)"
                        r"|\b[A-Z])\.$", re.I)


def frases(texto):
    """Parte un párrafo en frases, sin cortar en "et al." ni en iniciales."""
    partes, desde = [], 0
    for m in _RE_FRASE.finditer(texto):
        if _ABREVIADA.search(texto[desde:m.start()].rstrip("\"”»’)")):
            continue
        partes.append(texto[desde:m.end()].strip())
        desde = m.end()
    partes.append(texto[desde:].strip())
    return [x for x in partes if x]


def pasaje(texto, consulta):
    """Lo que se copia: el párrafo si es corto; si no, la frase que más
    coincide con lo buscado. Siempre literal."""
    if len(texto.split()) <= LARGO_PASAJE:
        return texto
    buscados = terminos(consulta)

    def puntos(f):
        return sum(bool(marcas(f, f'"{t}"' if fr else t)) for t, fr in buscados)
    partes = frases(texto)
    mejor = max(partes, key=puntos)       # si empatan, la primera
    return mejor


# ----------------------------------------------------------------------
#  Autores y cita
# ----------------------------------------------------------------------
def apellidos_de(autores):
    """["De Smet", "Van Cleemput"] de "De Smet, A.; Van Cleemput, K."."""
    salida = []
    for a in (autores or "").split(";"):
        a = a.strip()
        if not a:
            continue
        salida.append("et al." if a.lower() in ("et al.", "et al") else a.split(",")[0].strip())
    return salida


def _parece_autor(quien: str) -> bool:
    """Comprueba con criterio conservador que la cadena parezca un autor y no un título."""
    tokens = re.findall(r"[A-Za-zÁÉÍÓÚÑÜáéíóúñü0-9'\-]+", quien)
    if not tokens:
        return False
    significativos = 0
    for tok in tokens:
        low = plano(tok)
        if low in _CONECTORES_AUTOR:
            continue
        if re.fullmatch(r"c?\d+", low) or low in _NO_AUTOR:
            return False
        if not tok[0].isupper():
            return False
        significativos += 1
    return 1 <= significativos <= 4


def _normalizar_lista_autores(quien: str) -> str:
    quien = re.sub(r"\s+", " ", quien.replace("_", " ")).strip(" ,.-")
    inicial = re.fullmatch(r"([^,]+),\s*((?:[A-ZÁÉÍÓÚÑÜ]\.?\s*){1,3})", quien)
    if inicial:
        ap = inicial.group(1).strip()
        if not _parece_autor(ap):
            return ""
        return f"{ap}, {inicial.group(2).strip().rstrip('.')}."
    con_et_al = bool(re.search(r"\s+et\.?\s+al\.?$", quien, flags=re.I))
    resto = re.sub(r"\s+et\.?\s+al\.?$", "", quien, flags=re.I).strip(" ,.-")
    if not resto or len(resto.split()) > 6 or not _parece_autor(resto):
        return ""
    lista = [x.strip() for x in re.split(r"\s+(?:y|e|and|&)\s+|\s*,\s*", resto) if x.strip()]
    if not lista:
        return ""
    if con_et_al:
        lista.append("et al.")
    return "; ".join(lista)


def del_nombre(nombre):
    """(autores, año) de un archivo o carpeta con patrón claro de autor y año:
      - "Bhaskar, R. (2008) - A Realist Theory"
      - "Canino y Alegria (2008) - Psychiatric"
      - "Han_2022_-_La_sociedad_paliativa"
      - "Canino_y_Alegria_2008_-_Psychiatric_diagnosis"
      - "Lopez-Mallama_et_al_2026_-_Mental_health"
      - "Perez_Almonacid_2022_Psicologias_No_Mediacionales"

    Conservador a propósito: ante duda devuelve ("", None) para no inventar autores.
    """
    if not nombre:
        return "", None
    # 1. Patrón con año entre paréntesis: "Apellido (2008) - ..."
    m = re.match(r"\s*([^()\d_]{2,60}?)\s*\((1[5-9]\d\d|20\d\d)\)\s*(?:[-_.:]|$)", nombre)
    if m:
        autores = _normalizar_lista_autores(m.group(1))
        if autores:
            return autores, int(m.group(2))
        return "", None

    # 2. Patrón separado por guiones bajos o espacios con año: "Apellido_2022_-_..." / "Apellido_2022_Titulo"
    m2 = re.match(
        r"^\s*([A-ZÁÉÍÓÚÑÜ][A-Za-zÁÉÍÓÚÑÜáéíóúñü'\-_, .]{1,50}?)"
        r"[\s_]+(1[5-9]\d\d|20\d\d)(?:[\s_]+(?:[-_.:][\s_]*)?.*|$)",
        nombre,
    )
    if m2:
        quien = m2.group(1).replace("_", " ").strip(" ,.-")
        # Evitar falsos positivos si el nombre completo no separa con "_" ni " - "
        # y trae palabras genéricas de documento ("Guion Clase 2026").
        autores = _normalizar_lista_autores(quien)
        if autores:
            return autores, int(m2.group(2))
    return "", None


def con_tildes(autores, bloques):
    """"Munoz", del nombre de un archivo, como lo escribe el documento: "Muñoz"."""
    primera = min((p for p in map(pulido._pagina, bloques) if p), default=1)
    vistas = {}
    for b in bloques:
        if (pulido._pagina(b) or primera) <= primera + 1:
            for w in re.findall(r"[^\W\d_]+", limpio(b.get("text"))):
                if w[0].isupper():
                    vistas.setdefault(plano(w), Counter())[w.capitalize() if w.isupper() else w] += 1

    def una(m):
        como = vistas.get(plano(m.group()))
        return como.most_common(1)[0][0] if como and m.group()[0].isupper() else m.group()
    return re.sub(r"[^\W\d_]{3,}", una, autores)


def quien_y_cuando(doc):
    """"Halperin et al., 2013". Vacío si falta el autor o el año."""
    ap = apellidos_de(doc.get("autores"))
    if not ap or not doc.get("anio"):
        return ""
    if len(ap) == 1:
        quien = ap[0]
    elif len(ap) == 2 and ap[1] != "et al.":
        quien = f"{ap[0]} y {ap[1]}"
    else:
        quien = f"{ap[0]} et al."
    return f"{quien}, {doc['anio']}"


def tramos(r):
    """[(comienzo, página, impresa)]: por qué páginas va pasando un párrafo."""
    return [(0, r["pagina"], r["impresa"])] + [tuple(c) for c in json.loads(r["cortes"] or "[]")]


def situar(r, trozo, desde=None):
    """El párrafo con la página en que está ese trozo suyo: "pagina" y "hasta"."""
    a = max(0, r["texto"].find(trozo)) if desde is None else desde
    z, todos = a + len(trozo), tramos(r)
    suyos = [t for t, sigue in zip(todos, todos[1:] + [(z + 1, 0, "")]) if t[0] < max(z, a + 1) and sigue[0] > a]
    (_, p, imp), (_, q, imq) = suyos[0], suyos[-1]
    return dict(r, pasaje=trozo, pagina=p, impresa=imp, hasta=q, impresa_hasta=imq)


def rango(a, b):
    return f"{a}-{b}" if a and b and a != b else str(a)


def pagina_en_texto(r):
    """"p. 508", "pp. 508-509" o, sin número impreso, "p. 8 del PDF"."""
    a, b = r["pagina"], r.get("hasta") or r["pagina"]
    del_pdf = not r.get("impresa") or (a != b and not r.get("impresa_hasta"))
    varias = a != b
    if not del_pdf:
        a, b = r["impresa"], r["impresa_hasta"] if varias else r["impresa"]
    return ("pp. " if varias else "p. ") + rango(a, b) + (" del PDF" if del_pdf else "")


def esta_en(r):
    """"la p. 508" o "las pp. 508-509"."""
    p = pagina_en_texto(r)
    return ("las " if p.startswith("pp.") else "la ") + p


def cita(r):
    """La cita parentética en APA: "(Halperin et al., 2013, p. 387)". Lo que
    falte queda escrito como pendiente. No se usa "s.f.": eso afirma que la obra
    no tiene fecha, y aquí solo se sabe que no la conocemos."""
    quien = quien_y_cuando(r)
    if not quien:
        ap = apellidos_de(r.get("autores"))
        titulo = r.get("titulo", "")
        titulo = titulo if len(titulo) <= 60 else titulo[:60].rsplit(" ", 1)[0] + "…"
        quien = f"{ap[0] if ap else '[falta el autor] «' + titulo + '»'}, {r.get('anio') or '[falta el año]'}"
    return f"({quien}, {pagina_en_texto(r)})"


def con_cita(r, consulta):
    """El pasaje literal con su cita. Desde 40 palabras APA pide bloque aparte,
    sin comillas y con la cita después del punto."""
    t = r.get("pasaje") or pasaje(r["texto"], consulta)
    if len(t.split()) >= 40:
        return f"{t} {cita(r)}"
    # Las comillas de dentro pasan a sencillas: las de fuera son las de la cita.
    t = re.sub(r'["“”«»]', lambda m: {"“": "‘", "«": "‘"}.get(m.group(), "’"), t.rstrip())
    return f"“{t.rstrip('.')}” {cita(r)}."


# ----------------------------------------------------------------------
#  El índice
# ----------------------------------------------------------------------
def _encabezado(md):
    """Los datos del encabezado que pone destilario.pulido."""
    try:
        with open(md, encoding="utf-8", errors="replace") as f:
            m = re.match(r"\A---\n(.*?)\n---\n", f.read(8000), flags=re.S)
    except OSError:
        return {}
    datos = {}
    for renglon in (m.group(1).splitlines() if m else []):
        clave, _, valor = renglon.partition(":")
        valor = valor.strip()
        if valor.startswith('"'):
            try:
                valor = json.loads(valor)
            except ValueError:
                valor = valor.strip('"')
        datos[clave.strip()] = valor
    return datos


# Un párrafo que acaba así ya terminó: el de la página siguiente es otro.
_RE_TERMINADO = re.compile(r"[.!?:;…][\"”»’)\]]*\d{0,3}$")
_RE_TRAMO = re.compile(r"(\d+)-(\d+)")


def _leer_parrafos(bloques):
    """Los párrafos citables, y None donde un título o las referencias cortan el hilo.
    Las conversiones desde el 2026-12-30 traen en "saltos" dónde cambia la página:
    [cuál texto del bloque, posición, páginas más allá]."""
    salida = []
    for b in bloques:
        p = pulido._pagina(b)
        if b.get("type") not in TIPOS or p is None or b.get("text_level"):
            if b.get("text_level") or b.get("type") == "ref_text":
                salida.append(None)
            continue
        textos = [b.get("text")] + (b.get("list_items") if isinstance(b.get("list_items"), list) else [])
        for n, crudo in enumerate(textos):
            t = limpio(crudo)
            if not t:
                continue
            cortes = []
            for cual, pos, mas in b.get("saltos") or []:
                if cual == n:
                    antes = limpio(crudo[:pos])
                    c = cotejo.inicio_de_palabra(t, len(antes) + 1 if antes else 0)
                    if c is not None:
                        cortes.append((c, p + mas))
            salida.append(dict(texto=t, pagina=p, cortes=cortes, dudosa=0,
                               principal=b["type"] != "page_footnote"))
    return salida


def _motor_que_no_une(parrafos):
    """El motor rápido de Audiolector no une nada entre páginas: muchas empiezan en
    minúscula, a mitad de frase. Ahí la página de cada párrafo ya es exacta."""
    primeros, previa = [], None
    for u in parrafos:
        if u and u["principal"]:
            if previa and u["pagina"] > previa:
                primeros.append(u["texto"][0].islower())
            previa = u["pagina"]
    return len(primeros) >= 3 and sum(primeros) >= 0.25 * len(primeros)


def _cotejar(parrafos, abrir_pdf):
    """Pone a cada párrafo dónde cambia de página, según el texto del PDF. Lo que no
    se pudo comprobar y puede estar mal queda como dudoso."""
    suyos = [u for u in parrafos if u]
    palabras = cotejo.vocabulario(u["texto"] for u in suyos)
    for u in suyos:
        u["texto"] = cotejo.unir_partidas(u["texto"], palabras)
    ultimos = {u["pagina"]: u for u in suyos if u["principal"]}
    if len(ultimos) < 2:
        return
    pdf, fin = abrir_pdf(), max(ultimos)
    if not len(pdf) and _motor_que_no_une(parrafos):
        return
    for u in suyos:
        cruzable = ultimos.get(u["pagina"]) is u and u["pagina"] < fin
        u["texto"] = cotejo.con_iniciales(u["texto"], u["pagina"], pdf)
        u["cortes"], seguro = cotejo.ubicar(u["texto"], u["pagina"], pdf, cruzable)
        u["dudosa"] = int(cruzable and not seguro and not u["cortes"])


def _unir_entre_paginas(parrafos):
    """Une los dos pedazos de una frase que el motor dejó sueltos a lado y lado de un
    cambio de página, para poder encontrarla y copiarla entera."""
    salida, previa, palabras = [], None, None
    for u in parrafos:
        if u is None:
            previa = None
            continue
        if not u["principal"]:
            salida.append(u)
            continue
        fin = previa and (previa["cortes"][-1][1] if previa["cortes"] else previa["pagina"])
        if (previa and u["pagina"] == fin + 1 and u["texto"][0].islower()
                and not _RE_TERMINADO.search(previa["texto"])):
            suelto = f"{previa['texto']} {u['texto']}"
            if palabras is None and "- " in suelto:       # casi nunca hace falta
                palabras = cotejo.vocabulario(x["texto"] for x in parrafos if x)
            junto = cotejo.unir_partidas(suelto, palabras)
            corre = len(junto) - len(u["texto"])
            pos = cotejo.inicio_de_palabra(junto, corre)
            if pos is not None:
                previa["cortes"].append((pos, u["pagina"]))
            previa["cortes"] += [(c + corre, p) for c, p in u["cortes"]]
            previa.update(texto=junto, dudosa=u["dudosa"])
            continue
        salida.append(u)
        previa = u
    return salida


def conversiones(raices):
    """Los _content_list.json que hay en esas carpetas, sin repetir."""
    vistos = set()
    for raiz in raices:
        raiz = Path(raiz)
        if not raiz.is_dir():
            continue
        base = len(raiz.parts)
        for dire, subs, archivos in os.walk(raiz):
            hondo = len(Path(dire).parts) - base
            subs[:] = [] if hondo >= PROFUNDIDAD else [
                s for s in subs if s.lower() not in NO_ENTRAR and not s.startswith(".")]
            for a in archivos:
                if a.endswith(SUFIJO):
                    ruta = Path(dire) / a
                    clave = os.path.normcase(str(ruta))
                    if clave not in vistos:
                        vistos.add(clave)
                        yield ruta


def _pdf_de(ruta, datos, ultima):
    """El PDF que quedó junto a la conversión, para cotejar; vacío si no hay o si sus
    páginas no son las de los párrafos."""
    nombre = ruta.name[:-len(SUFIJO)]
    copia = next((c for c in (ruta.with_name(nombre + "_layout.pdf"), ruta.with_name(nombre + "_origin.pdf"))
                  if c.is_file()), None)
    tramo = _RE_TRAMO.fullmatch(str(datos.get("paginas_convertidas", "")))
    pdf = cotejo.Pdf(copia, int(tramo.group(1)) - 1 if tramo else 0)
    return pdf if ultima - pdf.desfase <= len(pdf) else cotejo.Pdf(None)


def leer(ruta, md):
    """Lo que la Biblioteca guarda de una conversión, sin tocar la base: puede correr en
    otro proceso, así que solo devuelve datos que caben en un JSON."""
    bloques = json.loads(ruta.read_text(encoding="utf-8"))
    if not isinstance(bloques, list):
        raise ValueError("no es una lista de párrafos")
    bloques = [b for b in bloques if isinstance(b, dict)]
    impresas = pulido.paginas_impresas(bloques)
    datos = _encabezado(md) if md else {}
    nombre = ruta.name[:-len(SUFIJO)]
    # Por si ni el encabezado ni Zotero dicen de quién es.
    del_archivo = ("", "")
    for candidato in (nombre, ruta.parent.name, datos.get("origen", "")):
        a, n = del_nombre(candidato)
        if a and n:
            del_archivo = (con_tildes(a, bloques), str(n))
            break
    paginas = {pulido._pagina(b) for b in bloques} - {None}
    parrafos = _leer_parrafos(bloques)
    if not any("saltos" in b for b in bloques):
        _cotejar(parrafos, lambda: _pdf_de(ruta, datos, max(paginas)))
    filas = []
    for u in _unir_entre_paginas(parrafos):
        t, p, cortes = u["texto"], u["pagina"], u["cortes"]
        if len(t) < 3 or _RE_REFERENCIA.match(t) or es_sumario(t):
            continue
        while cortes and cortes[0][0] == 0:
            p, cortes = cortes[0][1], cortes[1:]
        filas.append((t, p, impresas.get(p, ""),
                      json.dumps([(c, q, impresas.get(q, "")) for c, q in cortes]) if cortes else "",
                      u["dudosa"]))
    return dict(titulo=pulido.titulo_limpio(limpio(datos.get("titulo", ""))) or nombre,
                autores=datos.get("autores", ""), anio=str(datos.get("anio", "") or ""),
                doi=datos.get("doi", ""), del_archivo=del_archivo, paginas=len(paginas), filas=filas)


def _de_quien(leido, usar_zotero):
    """(autores, año): del encabezado, de Zotero o del nombre del archivo."""
    autores, anio = leido["autores"], leido["anio"]
    if not (autores and anio):
        ficha = identidad.ficha_de(leido["doi"], leido["titulo"], usar_zotero=usar_zotero)
        if ficha and ficha.get("autores") and ficha.get("anio"):
            autores, anio = identidad.autores_en_texto(ficha["autores"]), str(ficha["anio"])
    if not (autores and anio) and leido["del_archivo"][0]:
        autores, anio = leido["del_archivo"]
    return autores, anio


class Biblioteca:
    """Cada hilo debe abrir la suya: SQLite no comparte conexiones.
    Las escrituras se serializan con un RLock por ruta y modo WAL."""

    def __init__(self, ruta):
        self.ruta = str(ruta)
        self._lock = _lock_para(self.ruta)
        self._turno = _lock_para(self.ruta + "#turno")
        if self.ruta != ":memory:":
            Path(ruta).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.ruta, timeout=15)
        self.db.row_factory = sqlite3.Row
        with self._lock:
            if self.ruta != ":memory:":
                try:                    # un índice anterior al 2026-12-30: se rehace solo
                    if self.db.execute("SELECT 1 FROM sqlite_master WHERE name = 'parrafos' "
                                       "AND sql NOT LIKE '%cortes%'").fetchone():
                        self.db.executescript("BEGIN; DROP TABLE parrafos; DROP TABLE IF EXISTS docs; COMMIT;")
                except sqlite3.OperationalError:
                    pass
                try:
                    self.db.execute("PRAGMA journal_mode=WAL;")
                    self.db.execute("PRAGMA busy_timeout=15000;")
                except sqlite3.OperationalError:
                    pass
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS docs(
                    id INTEGER PRIMARY KEY, json TEXT UNIQUE, carpeta TEXT, md TEXT, titulo TEXT,
                    autores TEXT, anio TEXT, sello TEXT, paginas INTEGER);
                CREATE TABLE IF NOT EXISTS manual(
                    json TEXT PRIMARY KEY, autores TEXT, anio TEXT);
                CREATE VIRTUAL TABLE IF NOT EXISTS parrafos USING fts5(
                    texto, doc UNINDEXED, pagina UNINDEXED, impresa UNINDEXED,
                    cortes UNINDEXED, dudosa UNINDEXED,
                    tokenize='unicode61 remove_diacritics 2');""")
            self.db.commit()

    def cerrar(self):
        self.db.close()

    # ---- indexar ----
    def actualizar(self, raices, avisar=None, usar_zotero=True):
        """Pone al día el índice: lo nuevo, lo cambiado y lo que ya no está.
        Devuelve (nuevos o cambiados, quitados, [(archivo, error)])."""
        # De a una: si Biblioteca y Verificar la piden a la vez, no se lee todo dos veces.
        with self._turno:
            return self._actualizar(raices, avisar, usar_zotero)

    def _actualizar(self, raices, avisar, usar_zotero):
        rutas = list(conversiones(raices))
        sellos = {r["json"]: (r["id"], r["sello"]) for r in self.db.execute("SELECT * FROM docs")}
        hechos, fallos, siguen, faltan = 0, [], set(), []
        for ruta in rutas:
            siguen.add(str(ruta))
            try:
                st = ruta.stat()
                md = self._md_de(ruta)
                st_md = md.stat() if md else None
                sello = f"{VERSION_INDICE}|{st.st_mtime_ns}|{st.st_size}|{st_md.st_mtime_ns if st_md else 0}"
                if sellos.get(str(ruta), (0, ""))[1] != sello:
                    faltan.append((ruta, md, sello))
            except Exception as e:
                fallos.append((ruta.name, str(e)))
        for i, (ruta, md, sello, leido) in enumerate(self._leer_todos(faltan)):
            if avisar:
                avisar(i + 1, len(faltan))
            try:
                # El candado se toma solo para guardar: entretanto se puede buscar.
                leido = leido or leer(ruta, md)
                quien = _de_quien(leido, usar_zotero)
                with self._lock, self.db:       # si falla, se deshace antes de soltar el candado
                    self._guardar(ruta, md, sello, leido, *quien)
                hechos += 1
            except Exception as e:
                fallos.append((ruta.name, str(e)))
        with self._lock:
            quitados = 0
            for clave, (ident, _) in sellos.items():
                if clave not in siguen and not Path(clave).exists() and Path(Path(clave).anchor).exists():
                    self._olvidar(ident)
                    quitados += 1
            self.db.commit()
            return hechos, quitados, fallos

    @staticmethod
    def _md_de(ruta):
        propio = ruta.with_name(ruta.name[:-len(SUFIJO)] + ".md")
        if propio.exists():
            return propio
        return next(iter(sorted(ruta.parent.glob("*.md"))), None)

    @staticmethod
    def _leer_todos(faltan):
        """(ruta, md, sello, lo leído) de cada documento, a medida que están. Si son
        varios se leen a la vez (ver lector.py); lo que falte leer va en None."""
        if len(faltan) < 3:
            for ruta, md, sello in faltan:
                yield ruta, md, sello, None
            return
        futuros = lector.leer_varios([(ruta, md) for ruta, md, _ in faltan])
        de_quien = {futuros[ruta, md]: (ruta, md, sello) for ruta, md, sello in faltan}
        try:
            for f in as_completed(de_quien):
                yield *de_quien[f], f.result()
        finally:
            for f in de_quien:
                f.cancel()

    def _olvidar(self, ident):
        self.db.execute("DELETE FROM parrafos WHERE doc = ?", (ident,))
        self.db.execute("DELETE FROM docs WHERE id = ?", (ident,))

    def _guardar(self, ruta, md, sello, leido, autores, anio):
        viejo = self.db.execute("SELECT id FROM docs WHERE json = ?", (str(ruta),)).fetchone()
        if viejo:
            self._olvidar(viejo["id"])
        ident = self.db.execute(
            "INSERT INTO docs(json, carpeta, md, titulo, autores, anio, sello, paginas) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (str(ruta), str(ruta.parent), str(md or ""), leido["titulo"], autores, anio, sello,
             leido["paginas"])).lastrowid
        self.db.executemany("INSERT INTO parrafos(doc, texto, pagina, impresa, cortes, dudosa) "
                            "VALUES(?,?,?,?,?,?)", [(ident, *f) for f in leido["filas"]])

    # ---- preguntar ----
    def cuenta(self):
        r = self.db.execute("SELECT COUNT(*) n, COALESCE(SUM(paginas), 0) p FROM docs").fetchone()
        return r["n"], r["p"]

    def resumen(self):
        """Totales de la Biblioteca, incluyendo cuántos documentos no tienen autor o año."""
        filas = self.db.execute(
            """SELECT d.paginas,
                      COALESCE(m.autores, d.autores) autores,
                      COALESCE(m.anio, d.anio) anio
               FROM docs d LEFT JOIN manual m ON m.json = d.json"""
        ).fetchall()
        docs = len(filas)
        paginas = sum(r["paginas"] or 0 for r in filas)
        sin_datos = sum(1 for r in filas if not quien_y_cuando({"autores": r["autores"], "anio": r["anio"]}))
        return {"docs": docs, "paginas": paginas, "sin_datos": sin_datos}

    def listar_documentos(self, solo_faltantes=False, filtro=""):
        """Catálogo de documentos indexados para revisar y completar autor/año."""
        filas = self.db.execute(
            """SELECT d.id, d.json, d.carpeta, d.md, d.titulo, d.paginas,
                      COALESCE(m.autores, d.autores) autores,
                      COALESCE(m.anio, d.anio) anio,
                      (m.json IS NOT NULL) es_manual
               FROM docs d LEFT JOIN manual m ON m.json = d.json
               ORDER BY LOWER(d.titulo) ASC"""
        ).fetchall()
        palabras = plano(filtro or "").split()
        salida = []
        for r in filas:
            item = dict(r)
            item["completo"] = bool(quien_y_cuando(item))
            item["es_manual"] = bool(item["es_manual"])
            if solo_faltantes and item["completo"]:
                continue
            if palabras:
                bolsa = plano(f"{item['titulo']} {item['autores']} {item['anio']} {Path(item['carpeta']).name}")
                if not all(p in bolsa for p in palabras):
                    continue
            salida.append(item)
        if not solo_faltantes:
            salida.sort(key=lambda x: (x["completo"], plano(x["titulo"])))
        return salida

    def buscar(self, consulta, tope=60, por_documento=8, doc=None):
        """(resultados, total de párrafos, total de documentos). Los mejores
        primero y no más de unos pocos por documento, para que un libro de 500
        páginas no tape a los demás. La página es la del pasaje que se copia.
        Con doc, solo los de ese documento."""
        q = consulta_fts(consulta)
        if not q:
            return [], 0, 0
        donde, datos = ("parrafos MATCH ?", (q,)) if doc is None else ("parrafos MATCH ? AND doc = ?", (q, doc))
        n = self.db.execute(f"SELECT COUNT(*) a, COUNT(DISTINCT doc) b FROM parrafos WHERE {donde}", datos).fetchone()
        salida, usados = [], {}
        for r in self.db.execute(
                f"""SELECT p.texto, p.pagina, p.impresa, p.cortes, p.dudosa, d.id doc, d.json, d.carpeta, d.md, d.titulo,
                          COALESCE(m.autores, d.autores) autores, COALESCE(m.anio, d.anio) anio
                   FROM parrafos p JOIN docs d ON d.id = p.doc LEFT JOIN manual m ON m.json = d.json
                   WHERE {donde} ORDER BY bm25(parrafos)""", datos):
            if usados.get(r["doc"], 0) >= por_documento:
                continue
            usados[r["doc"]] = usados.get(r["doc"], 0) + 1
            salida.append(situar(dict(r), pasaje(r["texto"], consulta)))
            if len(salida) >= tope:
                break
        return salida, n["a"], n["b"]

    def completar(self, clave_json, autores, anio):
        """Autor y año escritos a mano. Mandan sobre lo demás y sobreviven a
        que el documento se vuelva a indexar. Vacíos los dos, se borran."""
        autores = re.sub(r"\s+", " ", autores or "").strip(" ;")
        anio = re.sub(r"\s+", " ", anio or "").strip()
        with self._lock:
            if autores or anio:
                self.db.execute("INSERT OR REPLACE INTO manual VALUES(?,?,?)", (clave_json, autores, anio))
            else:
                self.db.execute("DELETE FROM manual WHERE json = ?", (clave_json,))
            self.db.commit()


if __name__ == "__main__":
    import argparse
    import time
    ap = argparse.ArgumentParser()
    ap.add_argument("carpetas", nargs="+")
    ap.add_argument("--buscar", default="")
    a = ap.parse_args()
    b = Biblioteca(":memory:")
    t0 = time.time()
    hechos, _, fallos = b.actualizar(a.carpetas)
    print(f"{hechos} documentos, {b.cuenta()[1]} páginas, {time.time() - t0:.1f} s; fallos: {fallos}")
    for d in b.listar_documentos():
        print("  ", d["titulo"][:70], "|", d["autores"], "|", d["anio"])
    if a.buscar:
        res, np, nd = b.buscar(a.buscar)
        print(f"\n{np} párrafos en {nd} documentos")
        for r in res[:6]:
            print("-", con_cita(r, a.buscar))
