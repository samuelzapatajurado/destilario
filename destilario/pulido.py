#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deja el Markdown de MinerU listo para pasarselo a una IA.

MinerU escribe bien el texto, pero al .md le faltan cosas que un modelo de
lenguaje necesita para trabajar solo con el:

  - No dice en que pagina va cada parrafo (eso queda solo en el
    _content_list.json), asi que no se puede citar "p. 34".
  - Las figuras se llaman con un codigo de 64 letras y no llevan descripcion.
  - Los logos y botones de la portada de la revista salen mezclados con las
    figuras de verdad.
  - Los recortes de las tablas quedan en images/ sin que el texto los nombre.

Este modulo corrige las cuatro y pone arriba un encabezado con los datos del
documento. No usa ningun modelo: todo sale del _content_list.json que el motor
ya genera, y tarda menos de un segundo.

Y como estas carpetas terminan en un vault de Obsidian, ademas:

  - Devuelve al texto las notas al pie, que el motor detecta y no escribe.
  - Da a los titulos el nivel que les toca, cuando se puede saber sin adivinar.
  - Lee del propio PDF el titulo y el DOI, los anota en el encabezado y le
    pone el titulo de nombre a la carpeta y a sus archivos. No depende de
    Zotero ni de internet: si el PDF no trae titulo, el nombre no cambia.

MinerU une en un solo parrafo el que empieza en una pagina y termina en la
siguiente. La marca de pagina va al comienzo del primer parrafo que nace en la
pagina nueva, y dentro del que cruza va otra ("sigue en p. 2") en la palabra
exacta (desde el 2026-12-30: mineru_v4 la anota en "saltos").

Uso desde consola, para carpetas ya convertidas:

    python -m destilario.pulido "C:\\ruta\\a\\la carpeta del documento"
"""

import html
import json
import os
import re
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path, PurePosixPath

# Clave del encabezado que dice que el archivo ya paso por aqui.
MARCA = "preparado_para_ia"

VISUALES = ("image", "chart", "table")

# Bloques que MinerU detecta y deja fuera del Markdown a proposito. Las notas
# al pie estan en la lista porque tampoco las escribe (comprobado el 2026-10-12
# con hybrid y con pipeline): solo quedan en el _content_list.json.
FUERA_DEL_MD = ("header", "footer", "page_number", "aside_text", "page_footnote")

# Un logo o un boton no llega a ocupar la centesima parte de la pagina. El
# recuadro viene en milesimas de pagina, asi que la pagina entera mide un millon.
# Medido el 2026-10-12 sobre diez conversiones reales: el icono mas grande (el
# logo alargado de CrossMark, 103 x 31) ocupaba 3 193 y la figura mas pequena
# (311 x 138), 42 918. Se mide el area y no cada lado porque un logo puede ser
# largo y bajito: con "ningun lado mayor de 100" ese se colaba como figura.
ICONO_MAX_AREA = 10000
ICONO_MAX_BYTES = 4096      # por si el bloque no trae recuadro

_RE_ETIQUETA = re.compile(r"<[^>]+>")
_RE_ROTULO = re.compile(
    r"^\W{0,3}(fig(?:ure|ura|\.)?|gr[aá]fic[oa]|chart|graph|tabla|table|cuadro)\s*\.?\s*"
    r"([A-Z]?\d{1,3}[a-z]?|[IVXLC]{1,6})(?!\w)", re.I)
_RE_PAGINA = re.compile(r"(?:p[aá]g(?:ina|e)?\.?)?(\d{1,4})(?:(?:of|de|/)\d{1,4})?", re.I)
_RE_ROMANO = re.compile(r"[ivxlc]{1,7}", re.I)

# Lo que el Markdown puede llevar delante del texto de un bloque: las
# almohadillas de un titulo o la vineta de una lista.
_PREFIJO = r"(?:#{1,6}[ \t]+|[-*+][ \t]+|\d{1,3}[.)][ \t]+)?"


def _plano(texto):
    """El texto sin etiquetas ni saltos, para nombres y descripciones."""
    if not isinstance(texto, str):
        return ""
    return re.sub(r"\s+", " ", html.unescape(_RE_ETIQUETA.sub("", texto))).strip()


def _pagina(b):
    """Numero de pagina de un bloque, contando desde 1, o None si no lo trae."""
    try:
        return int(b["page_idx"]) + 1
    except (KeyError, TypeError, ValueError):
        return None


# ----------------------------------------------------------------------
#  Numeros de pagina impresos
# ----------------------------------------------------------------------
def paginas_impresas(bloques):
    """De cada pagina del PDF, el numero que lleva impreso, si se pudo leer.

    En un articulo de revista la pagina 3 del PDF suele ser la 379 de la
    publicacion, y esa es la que se cita. MinerU la lee como un bloque
    "page_number", pero no siempre limpio ("3 0", o con etiquetas de
    superindice), y a veces no la lee. Si al menos dos paginas coinciden en la
    misma diferencia con el numero del PDF, esa diferencia se aplica a todas
    las que quedan entre la primera y la ultima leidas. Fuera de ese tramo no
    se inventa nada: ahi suelen estar la portada y las paginas preliminares.
    """
    leidos = {}
    for b in bloques:
        if b.get("type") != "page_number":
            continue
        p = _pagina(b)
        t = re.sub(r"\s+", "", _plano(b.get("text", "")))
        if p is None or not t or p in leidos:
            continue
        m = _RE_PAGINA.fullmatch(t)
        if m:
            leidos[p] = int(m.group(1))
        elif _RE_ROMANO.fullmatch(t):
            leidos[p] = t.lower()

    arabigos = {p: n for p, n in leidos.items() if isinstance(n, int)}
    difs = Counter(n - p for p, n in arabigos.items())
    if difs:
        dif, veces = difs.most_common(1)[0]
        if veces >= 2:
            firmes = [p for p, n in arabigos.items() if n - p == dif]
            salida = {p: str(p + dif) for p in range(min(firmes), max(firmes) + 1)}
            # Los romanos de las paginas preliminares se conservan tal cual.
            for p, n in leidos.items():
                if isinstance(n, str) and p not in salida:
                    salida[p] = n
            return salida
    return {p: str(n) for p, n in leidos.items()}


# ----------------------------------------------------------------------
#  Encontrar en el Markdown cada bloque del JSON
# ----------------------------------------------------------------------
def _buscar(md, texto, desde, hasta):
    """Tramo (inicio, fin) donde empieza en el Markdown el texto de un bloque.

    Solo vale al comienzo de un renglon y con un tramo largo del texto: una
    coincidencia corta o a mitad de parrafo casi siempre es otra frase que
    empieza igual, y una marca de pagina mal puesta es peor que una que falta.
    El motor escribe en el Markdown el mismo texto que en el JSON, letra por
    letra (1 340 bloques de nueve conversiones coincidieron en sus primeras
    200 letras), asi que pedir tanto no deja bloques sin encontrar.
    """
    t = (texto or "").strip()
    if not t:
        return None
    if len(t) < 12:
        # Titulos cortos ("Method", "RESUELVE"): tiene que ser el renglon entero.
        m = re.compile("^" + _PREFIJO + re.escape(t) + r"[ \t]*$", re.M).search(md, desde, hasta)
        return (m.start(), m.end()) if m else None
    for n in (200, 60):
        aguja = t[:n].rstrip()
        m = re.compile("^" + _PREFIJO + re.escape(aguja), re.M).search(md, desde, hasta)
        if m:
            return m.start(), m.end()
    return None


def _renglon(md, pos):
    return md.rfind("\n", 0, pos) + 1


def _tramo_visual(md, b, desde, hasta):
    """Lo mismo para una figura o una tabla, que en el Markdown son varios
    renglones: la imagen o la tabla, su pie y sus notas, en el orden en que
    estaban en la pagina."""
    tipo = b.get("type")
    tramos = []
    nombre = PurePosixPath(b.get("img_path") or "").name
    if nombre:
        pos = md.find(nombre, desde, hasta)
        if pos >= 0:
            tramos.append((_renglon(md, pos), pos + len(nombre)))
    cuerpo = b.get("table_body") if tipo == "table" else None
    if isinstance(cuerpo, str) and cuerpo.strip():
        cuerpo = cuerpo.strip()
        aguja = cuerpo[:80]
        pos = md.find(aguja, desde, hasta)
        if pos >= 0:
            # Una tabla puede medir miles de letras: si no se salta entera, lo
            # que viene despues queda fuera de la ventana de busqueda.
            largo = len(cuerpo) if md.startswith(cuerpo, pos) else len(aguja)
            tramos.append((_renglon(md, pos), pos + largo))
    for clave in (f"{tipo}_caption", f"{tipo}_footnote"):
        for x in b.get(clave) or []:
            t = _buscar(md, x, desde, hasta)
            if t:
                tramos.append(t)
    if not tramos:
        return None
    return min(t[0] for t in tramos), max(t[1] for t in tramos)


def _texto_de(b):
    t = b.get("text")
    if isinstance(t, str) and t.strip():
        return t
    items = b.get("list_items")
    if isinstance(items, list) and items and isinstance(items[0], str):
        return items[0]
    return ""


def _peso(b):
    """Cuanto ocupa mas o menos un bloque en el Markdown."""
    n = len(_texto_de(b))
    for clave in ("table_body", "content"):
        if isinstance(b.get(clave), str):
            n += len(b[clave])
    for clave, v in b.items():
        if clave.endswith(("_caption", "_footnote", "list_items")) and isinstance(v, list):
            n += sum(len(x) for x in v if isinstance(x, str))
    if b.get("img_path"):
        n += 90
    return n


def _saltos_de(b):
    """[(texto que hay justo despues del salto, pagina)] de un bloque que cruza."""
    items = b.get("list_items")
    textos = [b.get("text")] + (items if isinstance(items, list) else [])
    return [(textos[n][pos:], _pagina(b) + mas) for n, pos, mas in b.get("saltos") or []
            if n < len(textos) and isinstance(textos[n], str) and _pagina(b)]


def inicios_de_pagina(md, bloques, cruces=None):
    """Posiciones del Markdown donde empieza cada pagina: [(posicion, pagina)].

    Se recorren los bloques en orden y se busca cada uno a partir del anterior.
    La busqueda no pasa de una ventana proporcional a lo que quedo sin
    encontrar: asi un bloque que el motor dejo fuera del Markdown no arrastra
    la marca hasta una frase parecida varias paginas mas abajo.

    En la lista cruces, si se da, deja los puntos donde un parrafo cambia de
    pagina por dentro: [(posicion, pagina)].
    """
    marcas = []
    cursor = 0
    pendiente = 0
    actual = None
    for b in bloques:
        tipo = b.get("type")
        if tipo in FUERA_DEL_MD:
            continue
        hasta = min(len(md), cursor + int(pendiente * 1.3) + 3000)
        if tipo in VISUALES:
            tramo = _tramo_visual(md, b, cursor, hasta)
        else:
            tramo = _buscar(md, _texto_de(b), cursor, hasta)
        if tramo is None:
            pendiente += _peso(b)
            continue
        inicio, fin = tramo
        cursor = fin
        for sigue, p in _saltos_de(b) if cruces is not None else ():
            pos = md.find(sigue[:80], inicio, inicio + 2 * _peso(b) + 400)
            if pos > inicio:
                cruces.append((pos, p))
        # Solo se encontro el comienzo del bloque: el resto de su texto (una
        # lista de veinte referencias, por ejemplo) sigue por delante.
        pendiente = _peso(b)
        p = _pagina(b)
        if p is not None and (actual is None or p > actual):
            marcas.append((inicio, p))
            actual = p
    return marcas


def _texto_marca(p, impresas):
    return f"<!-- {_que_pagina(p, impresas)} -->"


def _que_pagina(p, impresas):
    return f"p. {p} del PDF" + (f"; p. {impresas[p]} impresa" if p in impresas else "")


def notas_al_pie(bloques):
    """Las notas al pie de cada pagina: {pagina: [texto, ...]}.

    El motor las detecta y las deja aparte (ver sin_notas_del_motor). A veces son relleno
    (la direccion del autor), pero a veces dicen lo que el texto no: en la
    Resolucion 1784, una define que es una editorial depredadora.
    """
    notas = {}
    for b in bloques:
        t = b.get("text")
        if b.get("type") == "page_footnote" and es_nota(t):
            notas.setdefault(_pagina(b) or 1, []).append(re.sub(r"\s*\n\s*", " ", t.strip()))
    return notas


_RE_NOTA_DEL_MOTOR = re.compile(r'^<small><span class="docvortex-page-footnote"[^>\n]*>.*</span></small>[ \t]*\n*', re.M)


def sin_notas_del_motor(md, bloques):
    """Quita las notas al pie que el motor 4.4 deja en el Markdown con codigo HTML.

    El pulido las pone limpias al final de su pagina: sin esto quedaban dos veces, y
    volvian los avisos de copyright. Solo se quitan si estan tambien en los bloques."""
    if not any(b.get("type") == "page_footnote" for b in bloques):
        return md
    return _RE_NOTA_DEL_MOTOR.sub("", md)


def es_nota(texto):
    """Dice si lo que el motor marco como nota al pie es una nota o un pedazo.

    El motor a veces toma por nota un trozo suelto de una formula o de una
    frase ("N = 4,920).", "QB ="). En diez conversiones reales (33 notas) los
    pedazos no traian ni una palabra de tres letras, y la nota mas corta traia
    tres ("-C 2011 Wiley Periodicals, Inc."). Se piden tres: con cinco se iban
    tambien las filiaciones de los autores ("2 Concordia University, Montreal,
    Canada"). Lo que se descarta aqui no se pierde: sigue en el
    _content_list.json.

    Tampoco entran los avisos de copyright o de licencia de la revista: Samuel
    pidio quitarlos el 2026-10-29 (ver es_copyright).
    """
    return len(re.findall(r"[^\W\d_]{3,}", _plano(texto))) >= 3 and not es_copyright(texto)


# El aviso de derechos de la revista, como lo deja el motor: "-C 2011 Wiley
# Periodicals, Inc." (asi lee el simbolo de copyright), "1747-938X/(c) 2023 The
# Authors. Published by Elsevier Ltd. This is an open access article under the
# CC BY license (http://creativecommons.org/...)".
_RE_COPYRIGHT = re.compile(
    r"©|\(c\)\s*(19|20)\d{2}|^\W*c\s+(19|20)\d{2}\b|\bcopyright\b|all rights reserved"
    r"|todos los derechos reservados|creativecommons\.org|\bopen access article\b", re.I)


def es_copyright(texto):
    """Dice si una nota al pie es solo el aviso de copyright o de licencia.

    Se exige que sea corta (60 palabras o menos) para no llevarse una nota de
    verdad que mencione los derechos de un cuestionario, por ejemplo."""
    t = _plano(texto)
    return bool(_RE_COPYRIGHT.search(t)) and len(t.split()) <= 60


def _texto_notas(textos):
    return "".join(f"> Nota al pie: {t}\n\n" for t in textos)


def poner_marcas(md, marcas, impresas, notas=None, cruces=()):
    """Escribe las marcas de pagina y, al final de cada pagina, sus notas al pie.

    Las notas de una pagina van justo antes de la marca de la siguiente que
    tenga marca; las de las ultimas paginas, al final del documento. Los cruces
    son los cambios de pagina a mitad de parrafo, que no lo parten.
    """
    notas = dict(notas or {})
    marcas = sorted(marcas)
    antes_de = {}                 # pagina marcada -> notas que van delante de su marca
    for _pos, p in marcas:
        previas = sorted(q for q in notas if q < p)
        antes_de[p] = [t for q in previas for t in notas.pop(q)]
    cola = [t for q in sorted(notas) for t in notas[q]]

    for pos, p, dentro in sorted([(*m, False) for m in marcas] + [(*c, True) for c in cruces], reverse=True):
        antes = md[:pos]
        if dentro:
            md = f"{antes}<!-- sigue en {_que_pagina(p, impresas)} --> {md[pos:]}"
            continue
        if antes and not antes.endswith("\n\n"):
            antes = antes.rstrip("\n") + "\n\n"
        md = antes + _texto_notas(antes_de[p]) + _texto_marca(p, impresas) + "\n\n" + md[pos:]
    if cola:
        md = md.rstrip("\n") + "\n\n" + _texto_notas(cola).rstrip("\n") + "\n"
    return md


# ----------------------------------------------------------------------
#  Jerarquia de titulos
# ----------------------------------------------------------------------
_RE_TITULO_MD = re.compile(r"^(#{1,6})[ \t]+(\S.*?)[ \t]*$")
_RE_NUMERADO = re.compile(r"^(\d{1,2}(?:\.\d{1,2}){0,4})\.?[ \t]+\S")


def _clave(texto):
    return re.sub(r"[^0-9a-z]", "", _sin_tildes(_plano(texto)).lower())


def _sin_tildes(texto):
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def _en_mayusculas(texto):
    letras = [c for c in texto if c.isalpha()]
    return len(letras) >= 4 and sum(c.isupper() for c in letras) / len(letras) > 0.8


def jerarquia(md, titulo=""):
    """Da a cada titulo el nivel que le toca. Devuelve (markdown, cuantos cambio).

    El motor los deja casi todos al mismo nivel, y Obsidian los usa para el
    esquema, para plegar y para enlazar a una seccion. Solo se toca lo que se
    puede saber sin adivinar:

      - Con numeracion ("2.3.1. Instrumentos") el nivel sale del numero. Un
        titulo sin numero metido entre dos numerados cuelga del anterior; los
        de antes y los de despues (Resumen, Referencias) quedan de seccion.
      - Sin numeracion, si las secciones van en MAYUSCULAS y las subsecciones
        no, las segundas cuelgan de las primeras. Se exige que el patron sea
        claro (el primer titulo de seccion y al menos tres en mayusculas).
      - En cualquier otro caso se dejan como estan. El tamano de la letra no
        ayuda: titulos y subtitulos miden casi lo mismo.
    """
    lineas = md.split("\n")
    tit = []                       # (renglon, nivel, texto)
    en_codigo = False
    for i, l in enumerate(lineas):
        if l.lstrip().startswith("```"):
            en_codigo = not en_codigo
        m = None if en_codigo else _RE_TITULO_MD.match(l)
        if m:
            tit.append((i, len(m.group(1)), m.group(2)))
    if len(tit) < 3:
        return md, 0

    # Si el motor ya distinguio el titulo del documento (nivel 1) de lo demas,
    # ese nivel 1 se respeta. Si los dejo todos iguales, el titulo es el que
    # coincide con el del PDF o, a falta de ese dato, el primero.
    plano = len({n for _i, n, _t in tit}) == 1
    if plano:
        k_titulo = 0
        if titulo:
            c = _clave(titulo)[:30]
            k_titulo = next((k for k, (_i, _n, t) in enumerate(tit) if c and _clave(t).startswith(c)), 0)
        fijos = {k_titulo}
    else:
        fijos = {k for k, (_i, n, _t) in enumerate(tit) if n == 1}
    resto = [k for k in range(len(tit)) if k not in fijos]

    nuevo = {k: 1 for k in fijos}
    numerados = [k for k in resto if _RE_NUMERADO.match(tit[k][2])]
    cabezas = [int(_RE_NUMERADO.match(tit[k][2]).group(1).split(".")[0]) for k in numerados]
    mayus = [k for k in resto if _en_mayusculas(tit[k][2])]

    if len(numerados) >= 3 and cabezas == sorted(cabezas) and cabezas[0] <= 2:
        actual = 2
        for k in resto:
            m = _RE_NUMERADO.match(tit[k][2])
            if m:
                actual = min(6, 2 + m.group(1).count("."))
                nuevo[k] = actual
            elif numerados[0] < k < numerados[-1]:
                nuevo[k] = min(6, actual + 1)
            else:
                nuevo[k] = 2
    elif resto and len(mayus) >= 3 and resto[0] in mayus:
        for k in resto:
            nuevo[k] = 2 if k in mayus else 3
    elif plano:
        for k in resto:
            nuevo[k] = 2
    else:
        return md, 0

    cambios = 0
    for k, (i, nivel, texto) in enumerate(tit):
        if nuevo.get(k, nivel) != nivel:
            lineas[i] = "#" * nuevo[k] + " " + texto
            cambios += 1
    return "\n".join(lineas), cambios


# ----------------------------------------------------------------------
#  Quien es el documento: titulo y DOI, sacados del propio PDF
# ----------------------------------------------------------------------
_RE_DOI = re.compile(r"\b10\.\d{4,9}/[^\s\"<>]+")
_RE_NO_ES_TITULO = re.compile(
    r"\.(docx?|rtf|pdf|pptx?|indd|qxd|tex|dvi)\b|^(microsoft|untitled|sin t[ií]tulo|about:|camscanner)",
    re.I)


def _limpiar_doi(texto):
    m = _RE_DOI.search((texto or "").replace("\\", ""))
    return m.group(0).rstrip(".,;:)]}") if m else ""


def datos_del_pdf(ruta):
    """Titulo y DOI que el PDF trae en sus datos internos, si los trae.

    No hace falta internet ni ningun otro programa. Si falta la libreria que
    lee el PDF, o el archivo no se deja leer, devuelve vacio y no pasa nada.
    """
    datos = {"titulo": "", "doi": ""}
    try:
        from pypdf import PdfReader
    except ImportError:
        return datos
    try:
        lector = PdfReader(str(ruta))
        meta = lector.metadata or {}
        datos["titulo"] = _plano(str(meta.get("/Title") or ""))
        sueltos = " ".join(str(v) for v in meta.values())
        try:
            xmp = lector.trailer["/Root"].get("/Metadata")
            sueltos += " " + (xmp.get_object().get_data().decode("utf-8", "replace") if xmp else "")
        except Exception:
            pass
        datos["doi"] = _limpiar_doi(sueltos)
    except Exception:
        pass
    return datos


def titulo_limpio(titulo):
    """El titulo sin la llamada de nota que le cuelga: "... conductual\\*"."""
    t = re.sub(r"\\([_*#\[\]])", r"\1", titulo or "")
    return re.sub(r"[\s*†‡§]+$", "", t)


def titulo_confirmado(titulo, md):
    """El titulo del PDF solo vale si de verdad aparece al comienzo del texto.

    Muchos PDF traen ahi cualquier cosa: "Microsoft PowerPoint - Clase 3", el
    nombre del archivo de origen o el del escaner.
    """
    t = _plano(titulo)
    if len(t) < 12 or _RE_NO_ES_TITULO.search(t):
        return ""
    c = _clave(t)[:40]
    # Si el titulo esta en el texto como renglon propio, vale mas esa version
    # que la del PDF, que a veces pierde los guiones ("METAANALYTIC ...
    # COMPUTERBASED" por "META-ANALYTIC ... COMPUTER-BASED") o viene cortada.
    for renglon in md[:10000].split("\n"):
        r = _plano(re.sub(r"^#{1,6}[ \t]+", "", renglon))
        if 12 <= len(r) <= 400 and _clave(r).startswith(c):
            return titulo_limpio(r)
    return titulo_limpio(t) if c in _clave(md[:10000]) else ""


# ----------------------------------------------------------------------
#  Encabezados de pagina que el motor tomo por texto
# ----------------------------------------------------------------------
_TIPOS_DE_BORDE = {"text", "header", "footer", "aside_text"}


def _clave_sin_numeros(texto):
    """Clave que no cambia con el numero de pagina: "12 Revista, 3(2), 1-20"
    y "Revista, 3(2), 1-20 13" son el mismo encabezado."""
    return re.sub(r"\d+", "", _clave(texto))


def encabezados_repetidos(bloques):
    """Las claves de los renglones que se repiten en el borde de arriba o de
    abajo de tres paginas o mas: el nombre de la revista, el titulo corto, el
    aviso de derechos. Casi siempre el motor ya los marca como encabezado y no
    los escribe; a veces no (en Chee, Gwee y Tan 2011, once veces)."""
    paginas = defaultdict(set)
    for b in bloques:
        if b.get("type") not in _TIPOS_DE_BORDE or b.get("text_level"):
            continue
        t = _plano(b.get("text"))
        caja = b.get("bbox") or []
        if not t or len(t.split()) > 30 or len(caja) != 4:
            continue
        # Las cajas vienen en una escala de 0 a 1000 por pagina.
        if caja[1] > 100 and caja[3] < 900:
            continue
        k = _clave_sin_numeros(t)
        if len(k) >= 8:
            paginas[k].add(_pagina(b))
    return {k for k, ps in paginas.items() if len(ps) >= 3}


def quitar_encabezados(md, bloques):
    """Quita del Markdown los parrafos que son encabezados de pagina repetidos.
    Devuelve (markdown, cuantos quito)."""
    claves = encabezados_repetidos(bloques)
    if not claves:
        return md, 0
    partes = re.split(r"(\n[ \t]*\n)", md)
    quitados = 0
    for i in range(0, len(partes), 2):
        p = partes[i].strip()
        if not p or p.startswith(("#", "<!--", "![", "<table", ">")) or len(p.split()) > 30:
            continue
        if _clave_sin_numeros(p) in claves:
            partes[i] = ""
            quitados += 1
    if not quitados:
        return md, 0
    md = "".join(partes)
    return re.sub(r"\n{3,}", "\n\n", md), quitados


# ----------------------------------------------------------------------
#  Portada de la editorial o del repositorio
# ----------------------------------------------------------------------
# Lo que la editorial le pega al PDF al descargarlo, como primera pagina: Taylor
# & Francis ("To cite this article", "Article views: 636", "View Crossmark
# data"), los repositorios de universidad ("Follow this and additional works
# at", "Recommended Citation") y JSTOR. Visto en Bachen 2015, Barthel 2013 y
# Velez 2021 (2026-10-31). "Published online" no cuenta: Springer lo pone en la
# primera pagina del articulo.
_RE_PORTADA = re.compile(
    r"^(to cite this article|to link to this article|submit your article|article views|"
    r"view related articles|view crossmark data|citing articles|full terms (&|and) conditions|"
    r"follow this and additional works|recommended citation|this article was downloaded by|"
    r"your use of the jstor archive|stable url)\b", re.I)
_RE_CITA_PORTADA = re.compile(r"^(to cite this article|recommended citation)\s*:?\s*", re.I)
PORTADA_MAX_PALABRAS = 250


def _primera_pagina(bloques):
    return min((p for p in (_pagina(b) for b in bloques) if p is not None), default=None)


def es_portada(bloques):
    """Si la primera pagina es la portada de la editorial y no el articulo.

    Hacen falta dos senales distintas de portada, poco texto y ninguna seccion
    (Abstract, Introduccion): la primera pagina de un articulo de verdad trae
    el resumen."""
    primera = _primera_pagina(bloques)
    if primera is None:
        return False
    senales, palabras = set(), 0
    for b in bloques:
        if _pagina(b) != primera:
            continue
        t = _plano(b.get("text"))
        hallado = _RE_PORTADA.match(t)
        if hallado:
            senales.add(hallado.group(1).lower())
        if b.get("type") == "text":
            if b.get("text_level") and _RE_SECCION.search(t):
                return False
            palabras += len(t.split())
    return len(senales) >= 2 and palabras <= PORTADA_MAX_PALABRAS


def cita_de_la_portada(bloques):
    """La cita que trae la portada ("To cite this article: ... 12:4, 378-395"):
    lleva volumen, numero y paginas, que el encabezado no tiene."""
    primera = _primera_pagina(bloques)
    for b in bloques:
        if _pagina(b) != primera:
            continue
        t = _plano(b.get("text"))
        if _RE_CITA_PORTADA.match(t):
            # Sin los escapes del Markdown: "edu\_fac" es "edu_fac".
            return re.sub(r"\\([_*#\[\]])", r"\1", _RE_CITA_PORTADA.sub("", t)).strip()
    return ""


def quitar_portada(md, marcas, bloques):
    """Quita del Markdown la portada de la editorial, si la hay.

    Se corta todo lo que hay antes de la marca de la segunda pagina y en su
    lugar queda un aviso con la marca de la primera, asi que la cuenta de
    paginas no se mueve. Va antes de poner las marcas: las notas al pie de la
    portada, si tuviera, no se pierden. Lo quitado sigue en el
    _content_list.json. Devuelve (markdown, marcas, cita); la cita va vacia si
    no habia portada."""
    if not es_portada(bloques):
        return md, marcas, ""
    primera = _primera_pagina(bloques)
    despues = [pos for pos, p in sorted(marcas) if p > primera]
    if not despues:
        return md, marcas, ""
    corte = despues[0]
    aviso = (f"<!-- p. {primera} del PDF: portada de la editorial, fuera del texto "
             "(sigue en el _content_list.json) -->\n\n")
    marcas = [(pos - corte + len(aviso), p) for pos, p in marcas if pos >= corte]
    return aviso + md[corte:], marcas, cita_de_la_portada(bloques)


# Membretes: el renglon de arriba con la institucion, el programa, el curso o
# el docente ("CORPORACION UNIVERSITARIA MINUTO DE DIOS (UNIMINUTO) Programa de
# Psicologia · ... · Docente: ..."), y la cabecera de una revista.
_RE_INSTITUCION = re.compile(
    r"\b(universidad|university|universitari[ao]|corporaci[oó]n|facultad|faculty|escuela de|"
    r"school of|departamento|department|instituto|institute|colegio|fundaci[oó]n|ministerio|"
    r"secretar[ií]a|programa de|seccional|sede|vicerrector[ií]a|rector[ií]a)\b", re.I)
_RE_MEMBRETE_SEGURO = re.compile(
    r"\b(docente|profesor[a]?|tutor[a]?|asignatura|curso:|nrc|semestre|periodo acad[eé]mico)\b|"
    r"@|\bwww\.|https?://", re.I)
_RE_REVISTA = re.compile(
    r"\b(journal|revista|proceedings|anales|annals|issn|received|accepted|published online|"
    r"copyright)\b|\bvol\.|\bvolume \d|\bdoi:|©", re.I)
_RE_SECCION = re.compile(
    r"^(\d+(\.\d+)*\.?|[IVX]+\.)\s|^(abstract|resumen|introducci[oó]n|introduction|keywords|"
    r"palabras clave|contenido|contents|[ií]ndice|tabla de contenido)\b", re.I)


def es_membrete(texto):
    """Si un renglon es membrete o cabecera de revista y no el titulo.

    Una palabra de institucion sola no basta, porque un titulo puede hablar de
    la universidad: hace falta otra senal (dos palabras de institucion, el
    separador "·" o "|" de los membretes, o estar todo en mayusculas)."""
    t = _plano(texto)
    if not t:
        return True
    if _RE_MEMBRETE_SEGURO.search(t) or _RE_REVISTA.search(t):
        return True
    n = len(_RE_INSTITUCION.findall(t))
    if n >= 2 or (n == 1 and ("·" in t or "|" in t or _en_mayusculas(t.split("(")[0]))):
        return True
    return False


def titulo_del_texto(bloques):
    """El titulo, cuando el PDF no lo trae en sus datos internos: el primer
    titulo de las dos primeras paginas que no sea membrete, antes de que
    empiecen las secciones (Resumen, Introduccion, "1. ...").

    Lo trae casi todo documento hecho en Word (guias, informes), que suele
    llegar sin titulo interno.

    Las dos primeras paginas son las de lo convertido: si se convirtio solo un
    tramo (la 41 a la 60 de un libro), la 41 y la 42."""
    primera = min((p for p in (_pagina(b) for b in bloques) if p is not None), default=1)
    for b in bloques:
        p = _pagina(b)
        if p is not None and p > primera + 1:
            break
        if b.get("type") != "text" or not b.get("text_level"):
            continue
        t = _plano(b.get("text"))
        if _RE_SECCION.search(t):
            break
        palabras = len(t.split())
        if palabras < 2 or palabras > 40 or len(t) < 8 or es_membrete(t):
            continue
        return titulo_limpio(t)
    return ""


def nombre_de_archivo(titulo, largo=60):
    """El titulo convertido en un nombre que valga para Windows y Obsidian:
    sin tildes, sin signos que rompan una ruta o un enlace, y no muy largo."""
    def limpio(x):
        x = re.sub(r'[<>:"/\\|?*#^\[\]\x00-\x1f]', " ", _sin_tildes(x))
        return re.sub(r"\s+", " ", x).strip(" .,;-")

    t = limpio(titulo)
    if len(t) > largo:
        # Si no cabe entero, mejor el titulo sin el subtitulo que una frase
        # cortada: "School-based teaching for democracy: A systematic review...".
        # Pero solo si lo de antes de los dos puntos dice algo por si solo:
        # "ANALISIS DE CASO 2" no distingue una guia de la siguiente, y ahi
        # sirve mas el titulo entero, cortado.
        cabeza = limpio(re.split(r":|\?| [-\u2013\u2014] ", titulo, maxsplit=1)[0])
        if 15 <= len(cabeza) <= largo and _palabras_con_peso(cabeza) >= 4:
            return cabeza
        t = t[:largo + 1].rsplit(" ", 1)[0]
        # Y que no termine en una palabra suelta ("...digital game to") ni con
        # un parentesis sin cerrar ("... DE BECK (CASO")
        while True:
            antes = t
            if t.count("(") > t.count(")"):
                t = t[:t.rfind("(")].rstrip()
            t = re.sub(_RE_PALABRA_SUELTA, "", t)
            if t == antes:
                break
    return t.strip(" .,;-")


_VACIAS = ("a|an|the|of|to|in|on|for|and|or|de|del|la|el|los|las|en|y|o|para|por|con|un|una")
_RE_PALABRA_SUELTA = re.compile(rf" ({_VACIAS})$", re.I)


def _palabras_con_peso(texto):
    """Cuantas palabras de un titulo dicen algo: de tres letras o mas y que no
    sean articulos ni preposiciones."""
    vacias = set(_VACIAS.split("|"))
    return sum(1 for p in re.findall(r"[^\W\d_]{3,}", texto) if p.lower() not in vacias)


# ----------------------------------------------------------------------
#  Figuras, tablas e iconos
# ----------------------------------------------------------------------
def _es_icono(b, ruta):
    if b.get("type") != "image":
        return False
    if any(_plano(x) for x in (b.get("image_caption") or []) + (b.get("image_footnote") or [])):
        return False
    caja = b.get("bbox")
    if isinstance(caja, list) and len(caja) == 4:
        try:
            return (caja[2] - caja[0]) * (caja[3] - caja[1]) <= ICONO_MAX_AREA
        except TypeError:
            pass
    try:
        return ruta.stat().st_size <= ICONO_MAX_BYTES
    except OSError:
        return False


def _letra(n):
    return chr(ord("a") + n) if n < 26 else str(n + 1)


def planear_imagenes(bloques, carpeta):
    """Que se hace con cada imagen que el motor recorto.

    Devuelve una lista de fichas: el nombre viejo y el nuevo (relativos a la
    carpeta del documento), si es un icono, y el texto que la describe.
    """
    paginas = [p for p in (_pagina(b) for b in bloques) if p]
    ancho = max(2, len(str(max(paginas)))) if paginas else 2
    usados = set()
    sin_numero = Counter()
    vistos = set()
    plan = []

    for b in bloques:
        tipo = b.get("type")
        rel = b.get("img_path") or ""
        if tipo not in VISUALES or not rel or rel in vistos:
            continue
        vistos.add(rel)
        viejo = PurePosixPath(rel)
        ruta = carpeta / rel
        pag = _pagina(b)
        pie = _plano(" ".join(x for x in (b.get(f"{tipo}_caption") or []) if isinstance(x, str)))
        icono = _es_icono(b, ruta)

        m = _RE_ROTULO.match(pie)
        if icono:
            clase, numero = "icono", ""
        elif m:
            clase = "tabla" if m.group(1).lower().startswith(("tab", "cua")) else "figura"
            numero = re.sub(r"[^0-9A-Za-z]", "", m.group(2))
        else:
            clase, numero = ("tabla" if tipo == "table" else "imagen"), ""

        prefijo = f"p{pag:0{ancho}d}_" if pag else ""
        if numero:
            base = f"{prefijo}{clase}{numero}"
        else:
            base = f"{prefijo}{clase}_{_letra(sin_numero[(pag, clase)])}"
            sin_numero[(pag, clase)] += 1
        nombre, k = base, 1
        while nombre.lower() in usados:
            nombre = f"{base}_{_letra(k)}"
            k += 1
        usados.add(nombre.lower())
        # En un vault de Obsidian los archivos se buscan por nombre, y todos los
        # articulos tienen una "p04_figura1". Seis letras del codigo original
        # bastan para que no haya dos iguales en toda la boveda.
        if re.fullmatch(r"[0-9a-f]{16,}", viejo.stem):
            nombre += "_" + viejo.stem[:6]

        sub = viejo.parent / "iconos" if icono else viejo.parent
        nuevo = sub / (nombre + viejo.suffix.lower())
        # Sin archivo que mover, o con el nombre ya ocupado, se deja como esta.
        if not ruta.is_file() or (carpeta / nuevo).exists():
            nuevo = viejo

        if pie:
            alt = pie if len(pie) <= 160 else pie[:157].rsplit(" ", 1)[0] + "..."
        elif tipo == "table":
            alt = f"Tabla sin título, página {pag}" if pag else "Tabla sin título"
        else:
            alt = f"Imagen sin pie, página {pag}" if pag else "Imagen sin pie"
        alt = alt.replace("\\", "").replace("[", "\\[").replace("]", "\\]")

        plan.append({"bloque": b, "tipo": tipo, "viejo": viejo, "nuevo": nuevo, "icono": icono,
                     "clase": clase, "numero": numero, "pag": pag, "alt": alt,
                     "existe": ruta.is_file()})
    return plan


def aplicar_imagenes(md, plan):
    """Pone nombre y descripcion a las figuras, saca los iconos del texto y
    enlaza cada tabla con su recorte."""
    cursor_tablas = 0
    enlaces = 0
    for f in plan:
        viejo, nuevo = f["viejo"].as_posix(), f["nuevo"].as_posix()
        if f["icono"]:
            patron = re.compile(r"\n*^[ \t]*!\[[^\]\n]*\]\(" + re.escape(viejo) + r"\)[ \t]*$\n*",
                                re.M)
            md = patron.sub("\n\n", md)
            continue
        md = md.replace(f"![]({viejo})", f"![{f['alt']}]({nuevo})")

        cuerpo = f["bloque"].get("table_body") if f["tipo"] == "table" else None
        if not (isinstance(cuerpo, str) and cuerpo.strip() and f["existe"]):
            continue
        pos = md.find(cuerpo.strip(), cursor_tablas)
        if pos < 0:
            continue
        fin = pos + len(cuerpo.strip())
        cual = f"la tabla {f['numero']}" if f["clase"] == "tabla" and f["numero"] else "esta tabla"
        donde = f", p. {f['pag']}" if f["pag"] else ""
        enlace = f"\n\n[Recorte original de {cual}{donde}]({nuevo})"
        md = md[:fin] + enlace + md[fin:]
        cursor_tablas = fin + len(enlace)
        enlaces += 1
    return md.lstrip("\n"), enlaces


# ----------------------------------------------------------------------
#  Encabezado
# ----------------------------------------------------------------------
def _rango(impresas):
    nums = [int(v) for v in impresas.values() if v.isdigit()]
    if not nums:
        return ""
    return str(nums[0]) if min(nums) == max(nums) else f"{min(nums)}-{max(nums)}"


def encabezado(datos, hay_marcas, hay_impresas, hay_imagenes, hay_notas=False, hay_cruces=False):
    renglones = ["---"]
    for clave, valor in datos:
        if valor in (None, ""):
            continue
        if isinstance(valor, bool):
            valor = "true" if valor else "false"
        elif re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(valor)):
            valor = str(valor)       # las fechas van sin comillas, como en el resto del vault
        elif not isinstance(valor, int):
            valor = json.dumps(str(valor), ensure_ascii=False)
        renglones.append(f"{clave}: {valor}")
    renglones.append("---")

    guia = []
    if hay_marcas:
        guia.append('Cada marca "p. N del PDF" indica dónde empieza esa página.')
        if hay_impresas:
            guia.append('Si trae "p. M impresa", ese es el número que lleva la página en la '
                        "publicación, y es el que se usa para citar.")
        if hay_cruces:
            guia.append('Si un párrafo cruza de página, la marca "sigue en p. N" está en el punto '
                        "exacto: lo que va después de ella ya es de esa página.")
        else:
            guia.append("Un párrafo que empieza en una página y termina en la siguiente queda "
                        "completo bajo la marca de la primera.")
    if hay_notas:
        guia.append('Los renglones que empiezan por "> Nota al pie:" son las notas al pie de la '
                    "página que acaba de terminar.")
    if hay_imagenes:
        guia.append("Las figuras y los recortes originales de las tablas están en la carpeta "
                    "images, al lado de este archivo.")
    if guia:
        renglones += ["", "<!-- Cómo leer este archivo. " + " ".join(guia) + " -->"]
    return "\n".join(renglones) + "\n\n"


def ya_pulido(md):
    if not md.startswith("---"):
        return False
    fin = md.find("\n---", 3)
    return fin > 0 and re.search(rf"^{MARCA}:", md[:fin], re.M) is not None


# ----------------------------------------------------------------------
#  Todo junto
# ----------------------------------------------------------------------
def _el_md(carpeta):
    propio = carpeta / (carpeta.name + ".md")
    if propio.is_file():
        return propio
    todos = sorted(carpeta.glob("*.md"))
    return todos[0] if len(todos) == 1 else None


def _el_json(carpeta, md):
    propio = md.with_name(md.stem + "_content_list.json")
    if propio.is_file():
        return propio
    todos = sorted(carpeta.glob("*_content_list.json"))
    return todos[0] if len(todos) == 1 else None


def _escribir(ruta, datos):
    """Escribe en un archivo temporal al lado; se pone en su sitio al final."""
    tmp = ruta.with_name(ruta.name + ".tmp")
    tmp.write_bytes(datos)
    return tmp, ruta


def _mover(origen, destino, intentos=4):
    """Renombra, con unos reintentos si Windows dice que el archivo esta en uso.

    En OneDrive pasa justo despues de escribir: el programa de OneDrive esta
    subiendo el archivo y lo tiene tomado un momento. El 2026-10-29, de ocho
    carpetas recien preparadas, dos no se dejaron renombrar a la primera y si
    un minuto despues."""
    for intento in range(intentos):
        try:
            origen.rename(destino)
            return
        except PermissionError:
            if intento == intentos - 1:
                raise
            time.sleep(0.5 * (intento + 1))


def _renombrar(carpeta, md_ruta, titulo, nombre=None, tramo=""):
    """Le pone a la carpeta y a sus archivos el titulo del documento, o el
    nombre de cita (Apellido_Ano_Titulo) si se supo quien lo escribio.

    "main (1)" o "s11121-017-0754-8" no dicen nada y en un vault se repiten.
    El titulo va dos veces en la ruta (carpeta y archivo) y Windows se queda
    corto pasados los 260 caracteres, asi que se recorta a lo que quepa.

    Si la carpeta ya esta tan adentro que casi nada cabe (la de la entrega de
    la beca, 2026-10-29), igual se renombra mientras el nombre nuevo no sea
    mas largo que el que ya tiene: esa ruta existe y funciona. Si ni asi caben
    20 letras, el nombre ya esta ocupado o algo falla a medias, se deja todo
    con el nombre que tenia.
    """
    viejo = md_ruta.stem
    archivos = [f for f in carpeta.iterdir() if f.is_file() and f.name.startswith(viejo)]
    cola = max((len(f.name) - len(viejo) for f in archivos), default=3)
    cabe = (238 - len(str(carpeta.parent)) - cola) // 2
    tope = min(60, max(cabe, len(viejo) if carpeta.name == viejo else cabe))
    # Un tramo del PDF ("p41-60") va siempre entero al final: se le hace sitio.
    pegado = (("_" if nombre else " ") + tramo) if tramo else ""
    tope -= len(pegado)
    if tope < 20:
        return carpeta, md_ruta
    if nombre:
        # El nombre de cita se corta entre palabras: "Teegelbeckers_2023_School"
        if len(nombre) > tope:
            nombre = nombre[:tope + 1].rsplit("_", 1)[0]
        nombre = nombre.rstrip("_")
    else:
        nombre = nombre_de_archivo(titulo, tope)
    if nombre:
        nombre += pegado
    destino = carpeta.with_name(nombre)
    if not nombre or nombre == viejo or (destino.exists() and destino != carpeta):
        return carpeta, md_ruta
    hechos = []
    try:
        for f in archivos:
            nuevo = f.with_name(nombre + f.name[len(viejo):])
            _mover(f, nuevo)
            hechos.append((f, nuevo))
        if destino != carpeta:
            _mover(carpeta, destino)
    except OSError:
        for f, nuevo in reversed(hechos):
            try:
                nuevo.rename(f)
            except OSError:
                pass
        return carpeta, md_ruta
    return destino, destino / (nombre + ".md")


def pulir(carpeta, origen=None, calidad=None, version=None, fecha=None, pdf=None,
          renombrar=True, zotero=False, internet=False, tramo=None):
    """Prepara para IA el Markdown de una carpeta de salida de MinerU.

    "pdf" es la ruta del documento original, para leerle el titulo y el DOI.
    Con "zotero", busca autores, ano y revista en el Zotero del computador, si
    lo hay; con "internet", tambien por el DOI en Crossref (solo se envia el
    DOI). Las dos cosas son opcionales: sin ellas el resultado es el mismo de
    siempre.
    "tramo" es (primera, ultima) si se convirtio solo un tramo del PDF: va en
    el encabezado y en el nombre de la carpeta (..._p41-60). Las marcas de
    pagina ya dicen la del libro porque el motor la deja asi en el .json.
    Devuelve un resumen, con la carpeta y el Markdown tal como quedaron (pueden
    haber cambiado de nombre). Si algo impide hacerlo, "hecho" va en False,
    "motivo" dice por que y la carpeta queda como estaba.
    """
    carpeta = Path(carpeta)
    r = {"hecho": False, "motivo": "", "paginas": 0, "marcadas": 0, "figuras": 0,
         "tablas": 0, "iconos": 0, "enlaces": 0, "notas": 0, "pedazos": 0, "titulos": 0, "encabezados": 0,
         "titulo": "", "doi": "", "carpeta": carpeta, "md": None}

    md_ruta = _el_md(carpeta)
    r["md"] = md_ruta
    if md_ruta is None:
        r["motivo"] = "no hay un Markdown claro en la carpeta"
        return r
    js_ruta = _el_json(carpeta, md_ruta)
    if js_ruta is None:
        r["motivo"] = "falta el archivo de bloques (_content_list.json)"
        return r
    try:
        crudo = md_ruta.read_bytes().decode("utf-8")
        bloques = json.loads(js_ruta.read_bytes().decode("utf-8"))
    except (OSError, ValueError) as e:
        r["motivo"] = f"no se pudo leer la conversion: {e}"
        return r
    if not isinstance(bloques, list) or not all(isinstance(b, dict) for b in bloques):
        r["motivo"] = "el archivo de bloques no tiene la forma esperada"
        return r

    fin_de_linea = "\r\n" if "\r\n" in crudo else "\n"
    md = crudo.replace("\r\n", "\n")
    if ya_pulido(md):
        r["motivo"] = "ya estaba preparado"
        return r

    md = sin_notas_del_motor(md, bloques)
    paginas = [p for p in (_pagina(b) for b in bloques) if p]
    total = max(paginas) if paginas else 0
    impresas = paginas_impresas(bloques)
    plan = planear_imagenes(bloques, carpeta)

    # En un documento de una sola pagina (o de Word, que no tiene paginas
    # fijas) las marcas no dicen nada.
    cruces = []
    marcas = inicios_de_pagina(md, bloques, cruces) if total > 1 else []
    entero = md
    md, marcas, cita_portada = quitar_portada(md, marcas, bloques)
    portada = md is not entero
    # La portada se corta por delante: lo demas corre lo mismo.
    corre = len(md) - len(entero)
    cruces = [(pos + corre, p) for pos, p in cruces if not marcas or pos + corre >= marcas[0][0]]
    notas = notas_al_pie(bloques)
    md = poner_marcas(md, marcas, impresas, notas, cruces)
    md, enlaces = aplicar_imagenes(md, plan)
    # Despues de las marcas: si un encabezado era lo primero de su pagina, la
    # marca se queda y solo sale el encabezado.
    md, encabezados = quitar_encabezados(md, bloques)

    # Quien es el documento. El titulo sale de los datos internos del PDF y solo
    # se acepta si aparece en el texto; si no los trae, del primer titulo que no
    # sea membrete (desde el 2026-10-16). El DOI, de esos datos o de las dos
    # primeras paginas (mas abajo estan los DOI de las referencias).
    del_pdf = datos_del_pdf(pdf) if pdf and str(pdf).lower().endswith(".pdf") else {}
    titulo = titulo_confirmado(del_pdf.get("titulo", ""), md) or titulo_del_texto(bloques)
    corte = re.search(r"<!-- p\. 3 del PDF", md)
    doi = (del_pdf.get("doi") or _limpiar_doi(cita_portada)
           or _limpiar_doi(md[:corte.start() if corte else 8000]))

    # Quien lo escribio: de Zotero y, si se permitio, del DOI en internet.
    ficha = None
    if zotero or internet:
        try:
            from destilario import identidad
            ficha = identidad.ficha_de(doi, titulo, usar_zotero=zotero, usar_internet=internet)
        except Exception:
            ficha = None
    if ficha and not titulo and ficha.get("titulo_zotero"):
        titulo = _plano(ficha["titulo_zotero"])
    md, titulos = jerarquia(md, titulo)

    # Con un tramo, las paginas son las convertidas ("3 de 3"), no la ultima del libro.
    # La portada quitada tambien lleva su marca (el aviso).
    r.update(paginas=(tramo[1] - tramo[0] + 1) if tramo else total, marcadas=len(marcas) + portada,
             enlaces=enlaces,
             figuras=sum(1 for f in plan if f["tipo"] != "table" and not f["icono"]),
             tablas=sum(1 for b in bloques if b.get("type") == "table"),
             iconos=sum(1 for f in plan if f["icono"]),
             notas=sum(len(v) for v in notas.values()), titulos=titulos,
             titulo=titulo, doi=doi, encabezados=encabezados, portada=portada,
             datos_de=ficha.get("fuente", "") if ficha else "")
    r["pedazos"] = sum(1 for b in bloques if b.get("type") == "page_footnote"
                       and _plano(b.get("text"))) - r["notas"]

    if fecha is None:
        fecha = datetime.fromtimestamp(md_ruta.stat().st_mtime).date()
    if isinstance(fecha, (date, datetime)):
        fecha = fecha.strftime("%Y-%m-%d")
    autores = anio = revista = None
    if ficha:
        from destilario import identidad
        autores = identidad.autores_en_texto(ficha.get("autores") or []) or None
        anio = ficha.get("anio")
        revista = ficha.get("revista") or None
    datos = [
        ("titulo", titulo),
        ("autores", autores),
        ("anio", anio),
        ("revista", revista),
        ("datos_de", ficha.get("fuente") if ficha else None),
        ("doi", doi),
        ("cita_editorial", cita_portada or None),
        ("origen", origen or md_ruta.stem),
        ("paginas", (tramo[1] - tramo[0] + 1) if tramo else (total or None)),
        ("paginas_convertidas", f"{tramo[0]}-{tramo[1]}" if tramo else None),
        ("paginas_impresas", _rango(impresas)),
        ("convertido", str(fecha)),
        ("motor", f"MinerU {version}" if version else "MinerU"),
        ("calidad", calidad),
        ("figuras", r["figuras"]),
        ("tablas", r["tablas"]),
        ("iconos_omitidos", r["iconos"] or None),
        ("notas_al_pie", r["notas"] or None),
        ("notas_omitidas", r["pedazos"] or None),
        ("encabezados_quitados", encabezados or None),
        ("portada_omitida", True if portada else None),
        (MARCA, True),
    ]
    md = encabezado(datos, bool(marcas), bool(impresas), any(not f["icono"] for f in plan),
                    bool(r["notas"]), bool(cruces)) + md

    # Los nombres viejos son codigos unicos de 64 letras: cambiarlos como texto
    # en cada .json conserva el formato del archivo y alcanza tambien a los
    # archivos tecnicos, si el usuario eligio guardarlos.
    cambios = []
    for f in plan:
        if f["nuevo"] != f["viejo"]:
            dentro = f["nuevo"].relative_to(f["viejo"].parent).as_posix()
            cambios.append((f["viejo"].name.encode(), dentro.encode()))
    temporales = []
    movidos = []
    try:
        for js in sorted(carpeta.glob("*.json")):
            datos_js = js.read_bytes()
            nuevos = datos_js
            for viejo, nuevo in cambios:
                nuevos = nuevos.replace(viejo, nuevo)
            if nuevos != datos_js:
                temporales.append(_escribir(js, nuevos))
        temporales.append(_escribir(md_ruta, md.replace("\n", fin_de_linea).encode("utf-8")))

        for f in plan:
            if f["nuevo"] == f["viejo"]:
                continue
            a, b = carpeta / f["viejo"], carpeta / f["nuevo"]
            b.parent.mkdir(parents=True, exist_ok=True)
            a.rename(b)
            movidos.append((a, b))
        for tmp, final in temporales:
            os.replace(tmp, final)
    except OSError as e:
        # Se deshace lo que se alcanzo a mover: o todo, o nada.
        for a, b in reversed(movidos):
            try:
                b.rename(a)
            except OSError:
                pass
        for tmp, _final in temporales:
            try:
                tmp.unlink()
            except OSError:
                pass
        r["motivo"] = f"no se pudo guardar: {e}"
        return r

    if renombrar and titulo:
        cita = identidad.nombre_de_cita(ficha, titulo) if ficha else ""
        carpeta, md_ruta = _renombrar(carpeta, md_ruta, titulo, cita or None,
                                      f"p{tramo[0]}-{tramo[1]}" if tramo else "")
    r.update(hecho=True, carpeta=carpeta, md=md_ruta)
    return r


def resumen(r):
    """El resultado en una frase, para el registro de la app."""
    if not r.get("hecho"):
        return r.get("motivo") or "no se hizo"
    partes = []
    if r["marcadas"]:
        partes.append(f"{r['marcadas']} de {r['paginas']} páginas marcadas")
    partes.append(f"{r['figuras']} figura" + ("" if r["figuras"] == 1 else "s"))
    partes.append(f"{r['tablas']} tabla" + ("" if r["tablas"] == 1 else "s"))
    if r["iconos"]:
        partes.append(f"{r['iconos']} icono" + ("" if r["iconos"] == 1 else "s") + " fuera del texto")
    if r.get("notas"):
        partes.append(f"{r['notas']} nota" + ("" if r["notas"] == 1 else "s") + " al pie")
    if r.get("pedazos"):
        partes.append(f"{r['pedazos']} nota" + ("" if r["pedazos"] == 1 else "s")
                      + " fuera (pedazos sueltos o copyright)")
    if r.get("titulos"):
        partes.append(f"{r['titulos']} título" + ("" if r["titulos"] == 1 else "s") + " con su nivel")
    if r.get("encabezados"):
        partes.append(f"{r['encabezados']} encabezado" + ("" if r["encabezados"] == 1 else "s")
                      + " de página fuera")
    if r.get("portada"):
        partes.append("portada de la editorial fuera")
    if r.get("titulo"):
        partes.append("con título" + (" y DOI" if r.get("doi") else ""))
    elif r.get("doi"):
        partes.append("con DOI")
    return ", ".join(partes)


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 1
    fallos = 0
    for arg in argv[1:]:
        carpeta = Path(arg)
        if not carpeta.is_dir():
            print(f"[no es una carpeta] {arg}")
            fallos += 1
            continue
        # El PDF original solo esta a mano si se guardo su copia (_origin.pdf).
        copia = next(iter(sorted(carpeta.glob("*_origin.pdf"))), None)
        r = pulir(carpeta, pdf=copia)
        estado = "listo" if r["hecho"] else "sin cambios"
        print(f"[{estado}] {carpeta.name}: {resumen(r)}")
        if r["hecho"] and r["carpeta"] != carpeta:
            print(f"        ahora se llama: {r['carpeta'].name}")
        if not r["hecho"] and r["motivo"] != "ya estaba preparado":
            fallos += 1
    return 1 if fallos else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main(sys.argv))
