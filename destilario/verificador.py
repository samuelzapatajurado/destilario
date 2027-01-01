#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Destilario · Verificador de citas: compara las citas textuales de un escrito con los
documentos de la Biblioteca.

Sin ventana, sin modelos y sin internet. El escrito se lee y no se guarda.

Qué comprueba: que lo que va entre comillas (o en bloque) esté en la obra citada,
con esas palabras y en esa página. Se comparan las palabras; las tildes, las
mayúsculas y la puntuación no cuentan. Qué NO comprueba: si una paráfrasis es
fiel. De esas solo dice si la obra está en la Biblioteca.

Uso desde consola:  python -m destilario.verificador ESCRITO.docx CARPETA [CARPETA...]
"""

import difflib
import json
import re
import unicodedata
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from destilario import biblioteca, cotejo

TIPOS = (".docx", ".pdf", ".md", ".txt")
MIN_PALABRAS = 4            # menos que esto entre comillas es un termino, no una cita
MIN_SIN_CITA = 8            # para avisar de un texto entre comillas sin cita
PARECIDO = 0.6              # desde aqui es "el mismo texto con cambios"

# clave: (rotulo, grupo). El grupo decide el color y si entra en "por revisar".
ESTADOS = {
    "texto": ("No coincide: el texto es distinto", "mal"),
    "ausente": ("No coincide: el texto no está en la obra", "mal"),
    "obra": ("No coincide: el texto está en otra obra", "mal"),
    "anio": ("No coincide: el año es otro", "mal"),
    "pagina": ("No coincide: la página es otra", "mal"),
    "falta_pagina": ("Falta la página", "ojo"),
    "sin_impresa": ("Falta comprobar la página", "ojo"),
    "sin_cita": ("Falta la cita", "ojo"),
    "sin_obra": ("No se puede revisar", "nada"),
    "ok": ("Coincide", "bien"),
    # Dialogos, ejemplos, terminos: la mayoria de lo que va entre comillas en
    # una clase. Se lista aparte para no tapar las citas de verdad.
    "comillas": ("Entre comillas, sin cita", "aparte"),
}


class NoSePuede(Exception):
    """El escrito no se puede leer; el mensaje es para la persona."""


# ----------------------------------------------------------------------
#  Leer el escrito
# ----------------------------------------------------------------------
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"


def _texto_de(nodo):
    partes = []
    for h in nodo:
        # Un cuadro de texto va dentro del parrafo y trae los suyos: se leen aparte.
        if h.tag in (_W + "p", _FALLBACK):
            continue
        if h.tag == _W + "t":
            partes.append(h.text or "")
        elif h.tag in (_W + "tab", _W + "br", _W + "cr"):
            partes.append(" ")
        elif h.tag == _W + "noBreakHyphen":
            partes.append("-")
        else:
            partes.append(_texto_de(h))
    return "".join(partes)


def _parrafos(nodo):
    for h in nodo:
        if h.tag == _FALLBACK:          # la copia para versiones viejas de Word
            continue
        if h.tag == _W + "p":
            yield _texto_de(h)
        yield from _parrafos(h)


def _de_word(ruta):
    salida, notas = [], []
    try:
        with zipfile.ZipFile(ruta) as z:
            salida = list(_parrafos(ElementTree.fromstring(z.read("word/document.xml"))))
            for parte in ("word/footnotes.xml", "word/endnotes.xml"):
                if parte in z.namelist():
                    notas += _parrafos(ElementTree.fromstring(z.read(parte)))
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError) as e:
        raise NoSePuede("No pude leer ese documento de Word. Puede estar dañado o "
                        "protegido con contraseña.") from e
    return salida, notas


def _de_pdf(ruta):
    import pypdfium2
    paginas = []
    with cotejo.PDFIUM:
        try:
            pdf = pypdfium2.PdfDocument(str(ruta))
        except Exception as e:
            raise NoSePuede("No pude abrir ese PDF. Puede estar dañado o protegido.") from e
        try:
            for i in range(len(pdf)):
                t = pdf[i].get_textpage().get_text_bounded()
                # Los renglones no son parrafos: se unen, y con ellos la palabra partida.
                t = re.sub(r"[\ufffe\u00ad]\s*|(?<=[a-záéíóúñ])-\r?\n(?=[a-záéíóúñ])", "", t)
                paginas.append(t)
        finally:
            pdf.close()
    if sum(len(p.split()) for p in paginas) < 20:
        raise NoSePuede("Ese PDF no tiene texto, solo imágenes. Conviértelo primero en la "
                        "pestaña Convertir y revisa el .md que resulta.")
    return paginas, []


def _de_texto(ruta):
    t = Path(ruta).read_text(encoding="utf-8-sig", errors="replace")
    t = re.sub(r"\A---\n.*?\n---\n", "", t.replace("\r\n", "\n"), flags=re.S)
    t = re.sub(r"<!--.*?-->", "", t, flags=re.S)
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t)
    parrafos = [re.sub(r"^\s*(?:>\s?|#{1,6}\s+)", "", p, flags=re.M) for p in re.split(r"\n\s*\n", t)]
    return [re.sub(r"(\*{1,3}|__)(?=\S)(.+?)(?<=\S)\1", r"\2", p) for p in parrafos], []


_RE_REFERENCIAS = re.compile(r"^\W*(?:\d+\.?\s*)?(?:lista de )?(?:referencias(?: bibliogr[aá]ficas)?"
                             r"|bibliograf[ií]a|references|bibliography|works cited)\W*$", re.I)


def leer(ruta):
    """Los parrafos del escrito, sin la lista de referencias."""
    ruta = Path(ruta)
    tipo = ruta.suffix.lower()
    if tipo not in TIPOS:
        raise NoSePuede("Ese tipo de archivo no se puede revisar. Sirven Word (.docx), PDF, "
                        ".md y .txt.")
    try:
        cuerpo, notas = {".docx": _de_word, ".pdf": _de_pdf}.get(tipo, _de_texto)(ruta)
    except OSError as e:
        raise NoSePuede("No pude abrir el archivo. Si está en otra ventana, ciérralo y "
                        "prueba de nuevo.") from e
    limpios = []
    for p in cuerpo:
        p = re.sub(r"\s+", " ", unicodedata.normalize("NFC", p)).strip()
        # El ultimo titulo "Referencias" manda: el primero puede ser el del indice.
        limpios.append(p)
    cortes = [i for i, p in enumerate(limpios) if _RE_REFERENCIAS.match(p)]
    if cortes and cortes[-1] > 0:
        limpios = limpios[:cortes[-1]]
    limpios += [re.sub(r"\s+", " ", unicodedata.normalize("NFC", p)).strip() for p in notas]
    return [p for p in limpios if p]


# ----------------------------------------------------------------------
#  Encontrar las citas del escrito
# ----------------------------------------------------------------------
_ANIO = r"(?:1[5-9]\d\d|20\d\d)"
_FECHA = rf"(?:{_ANIO}[a-z]?|s\. ?f\.?|n\. ?d\.?)"
_NOMBRE = r"[A-ZÁÉÍÓÚÑÜ][\w'’\-]+"
_RE_PAGINA = re.compile(r"\b(?:pp?|p[aá]gs?|p[aá]ginas?)\b\.?\s*(\d+|[ivxlc]+)\b"
                        r"(?:\s*[-‐-―]\s*(\d+|[ivxlc]+)\b)?(\s+del PDF)?", re.I)
_RE_PARENTESIS = re.compile(r"\(([^()]{3,300})\)")
_RE_PIEZA = re.compile(rf"^(?P<quien>.*?[A-ZÁÉÍÓÚÑÜ].*?),\s*(?P<anio>{_FECHA})(?!\d)(?P<resto>.*)$", re.S)
_RE_NARRATIVA = re.compile(
    rf"(?P<quien>{_NOMBRE}(?: (?:de |del |la )*{_NOMBRE})?"
    rf"(?:(?:, | y | e | & |, y | and |, & ){_NOMBRE}(?: {_NOMBRE})?)*(?: et al\.?,?| y (?:cols|colaboradores)\.?)?)"
    rf"\s*\((?P<anio>{_FECHA})(?!\d)(?P<resto>[^()]*)\)")
_RE_SECUNDARIA = re.compile(r"\b(?:citad[oa]s?|cit[oó]|cited|cit\.)\s+(?:en|in|por|by)\s+", re.I)
_RE_PREAMBULO = re.compile(r"^(?:v[eé]ase(?: tambi[eé]n)?|ver|cf\.?|cfr\.?|p\. ?ej\.?|por ejemplo|e\.g\.|"
                           r"seg[uú]n|para|como|en|de|con|por|as[ií]|desde|tambi[eé]n|aunque|"
                           r"adem[aá]s|donde|y|si|cuando)[, ]+", re.I)
_RE_COMILLAS = re.compile(r"“([^“”]+)”|«([^«»]+)»|\"([^\"]+)\"")


def _quien(t):
    t = t.strip(" ,.;")
    while True:
        nuevo = _RE_PREAMBULO.sub("", t)
        if nuevo == t or not nuevo:
            return t + "." if t.endswith("et al") else t
        t = nuevo


def _paginas(t):
    """(["19", "20"], es_del_pdf) de ", pp. 19-20"."""
    m = _RE_PAGINA.search(t or "")
    if not m:
        return [], False
    a, b = m.group(1), m.group(2)
    if b and a.isdigit() and b.isdigit():
        if len(b) < len(a):                       # "123-5"
            b = a[:len(a) - len(b)] + b
        if 0 < int(b) - int(a) < 200:
            return [str(n) for n in range(int(a), int(b) + 1)], bool(m.group(3))
    return [a.lower()] + ([b.lower()] if b else []), bool(m.group(3))


def citas_de(parrafo):
    """Las citas de un parrafo, en orden: {ini, fin, narrativa, obras, texto}.
    Cada obra: {quien, anio, paginas, del_pdf}. Con obras vacias es "(p. 19)"."""
    salida = []
    for m in _RE_NARRATIVA.finditer(parrafo):
        pags, pdf = _paginas(m.group("resto"))
        quien = _quien(m.group("quien"))
        salida.append(dict(ini=m.start(), fin=m.end(), narrativa=True, texto=f"{quien} {m.group()[m.group().rindex('('):]}",
                           obras=[dict(quien=quien, anio=m.group("anio"), paginas=pags, del_pdf=pdf)]))
    ocupado = [(c["ini"], c["fin"]) for c in salida]
    for m in _RE_PARENTESIS.finditer(parrafo):
        if any(a <= m.start() < b for a, b in ocupado):
            continue
        obras, dentro = [], m.group(1)
        # "Foucault, 1975, como se cito en Han, 2022": la fuente leida es Han.
        piezas = [_RE_SECUNDARIA.split(x)[-1] for x in dentro.split(";")]
        for pieza in piezas:
            p = _RE_PIEZA.match(pieza.strip())
            if p:
                pags, pdf = _paginas(p.group("resto"))
                obras.append(dict(quien=_quien(p.group("quien")), anio=p.group("anio"),
                                  paginas=pags, del_pdf=pdf))
        if not obras:
            pags, pdf = _paginas(dentro)
            if not pags:
                continue
            quien = dentro[:_RE_PAGINA.search(dentro).start()].strip(" ,.;:")
            if quien:
                # "(Han, p. 19)" o el codigo de un archivo: "(M3-COR-005, pp. 306-307)".
                obras = [dict(quien=_quien(quien), anio="", paginas=pags, del_pdf=pdf)]
                salida.append(dict(ini=m.start(), fin=m.end(), narrativa=False, texto=m.group(), obras=obras))
                continue
            salida.append(dict(ini=m.start(), fin=m.end(), narrativa=False, texto=m.group(),
                               obras=[], paginas=pags, del_pdf=pdf))
        else:
            salida.append(dict(ini=m.start(), fin=m.end(), narrativa=False, texto=m.group(), obras=obras))
    return sorted(salida, key=lambda c: c["ini"])


def _misma_frase(t):
    return len(biblioteca.frases("X" + t + "X")) == 1


def _cita_de(parrafo, citas, a, b):
    """A que cita pertenece el texto entre comillas que va de a hasta b."""
    antes = [c for c in citas if c["fin"] <= a and c["narrativa"]]
    despues = [c for c in citas if c["ini"] >= b and not c["narrativa"]]
    junto = next((c for c in despues if not re.search(r"\w", parrafo[b:c["ini"]])), None)
    if junto and junto["obras"]:
        return junto
    if antes and (junto or _misma_frase(parrafo[antes[-1]["fin"]:a])):
        c = dict(antes[-1])
        if junto:                                  # Han (2022) dice "..." (p. 19)
            c["obras"] = [dict(c["obras"][0], paginas=junto["paginas"], del_pdf=junto["del_pdf"])]
            c["texto"] += " " + junto["texto"]
        return c
    for c in despues:
        if c["obras"] and _misma_frase(parrafo[b:c["ini"]]):
            return c
    return antes[-1] if antes else None


def textuales(parrafos):
    """(citas textuales, parafrasis). Textual: {texto, cita}; parafrasis: la cita."""
    literales, sueltas = [], []
    for p in parrafos:
        citas = citas_de(p)
        usadas = set()
        ultima = citas[-1] if citas else None
        # Cita en bloque: parrafo largo sin comillas que acaba en punto y su
        # cita con pagina. Sin pagina puede ser una parafrasis larga.
        if (ultima and ultima["obras"] and not ultima["narrativa"] and ultima["obras"][0]["paginas"]
                and not re.search(r"\w", p[ultima["fin"]:]) and p[:ultima["ini"]].rstrip()[-1:] in tuple(".!?…:")
                and len(p[:ultima["ini"]].split()) >= 35 and len(citas) == 1
                and not _RE_COMILLAS.search(p)):
            literales.append(dict(texto=p[:ultima["ini"]].strip(), cita=ultima))
            continue
        for m in _RE_COMILLAS.finditer(p):
            texto = next(g for g in m.groups() if g).strip()
            n = len(re.findall(r"\w+", texto))
            if n < MIN_PALABRAS:
                continue
            c = _cita_de(p, citas, m.start(), m.end())
            if c:
                usadas |= {k["ini"] for k in citas if k["ini"] == c["ini"]}
                literales.append(dict(texto=texto, cita=c))
            elif n >= MIN_SIN_CITA:
                literales.append(dict(texto=texto, cita=None))
        sueltas += [c for c in citas if c["obras"] and c["obras"][0]["anio"] and c["ini"] not in usadas]
    return literales, sueltas


# ----------------------------------------------------------------------
#  Comparar
# ----------------------------------------------------------------------
# La llamada de una nota al pie, pegada a la palabra: "dolor1", "dolor.1".
_RE_LLAMADA = re.compile(r"([^\W\d_][.,;:!?”\"’»)]*)\d{1,3}\b")


def _normal(t):
    t = unicodedata.normalize("NFD", t.replace("ß", "ss")).lower()
    t = re.sub(r"[̀-ͯ­]", "", t)
    return _RE_LLAMADA.sub(r"\1", t)


def _pegado(t):
    """Solo letras y numeros, sin espacios: asi no importan la puntuacion, los
    guiones de fin de renglon ni las palabras que el motor pego."""
    return re.sub(r"[\W_]+", "", _normal(t))


def _palabras(t):
    """[(palabra normalizada, inicio, fin)]"""
    salida = []
    # Con espacios del mismo largo, para que las posiciones sigan valiendo.
    t = _RE_LLAMADA.sub(lambda m: m.group(1) + " " * (len(m.group()) - len(m.group(1))), t)
    for m in re.finditer(r"[^\W_]+", t):
        n = _pegado(m.group())
        if n:
            salida.append((n, m.start(), m.end()))
    return salida


def _trozos(t):
    """Parte la cita por lo omitido ("...", "[...]") y lo intercalado entre
    corchetes, que no son palabras de la obra."""
    partes = re.split(r"\[[^\]]*\]|\(\s*(?:\.\.\.|…)\s*\)|\.\.\.|…", t)
    return [x.strip() for x in partes if len(re.findall(r"\w+", x)) >= 3] or [t]


def _fichas(t):
    return set(re.findall(r"[^\W\d_]{2,}", _normal(t))) - {"et", "al", "de", "del", "la", "los", "y", "and"}


class Verificador:
    def __init__(self, bib, escrito=()):
        self.db = bib.db
        self.docs = {r["id"]: dict(r) for r in self.db.execute(
            """SELECT d.id, d.json, d.carpeta, d.md, d.titulo,
                      COALESCE(m.autores, d.autores) autores, COALESCE(m.anio, d.anio) anio
               FROM docs d LEFT JOIN manual m ON m.json = d.json""")}
        self.filas = {i: [] for i in self.docs}
        for r in self.db.execute("SELECT rowid n, * FROM parrafos ORDER BY rowid"):
            self.filas[r["doc"]].append(dict(r))
        self.donde = {r["n"]: (i, k) for i, fs in self.filas.items() for k, r in enumerate(fs)}
        self._textos = {}
        self._quitar_el_mismo(escrito)

    def _quitar_el_mismo(self, parrafos):
        """Si el escrito tambien esta convertido en la Biblioteca, todo lo suyo
        "apareceria" ahi. Se reconoce porque muchos de sus parrafos estan tal
        cual, y ese documento no cuenta."""
        largos = [p for p in parrafos if len(p.split()) >= 12 and not _RE_COMILLAS.search(p)]
        muestra = largos[::max(1, len(largos) // 30)][:30]
        if len(muestra) < 3:
            return
        agujas = [_pegado(p)[:80] for p in muestra]
        for i in list(self.docs):
            if sum(a in self._texto(i)[0] for a in agujas) >= 0.4 * len(agujas):
                del self.docs[i]

    # ---- obras ----
    def obras(self, quien, anio):
        """(las que coinciden en autor y ano, las del autor con otro ano, las
        que nombran al autor en el titulo pero no tienen los datos completos)."""
        primero = _fichas(re.split(r",| y | e | & | and | et al", quien, maxsplit=1)[0])
        si, otro_anio, quiza = [], [], []
        for i, d in self.docs.items():
            ap = biblioteca.apellidos_de(d["autores"])
            suyo = _fichas(ap[0]) if ap else set()
            if suyo and primero and (suyo <= primero or primero <= suyo):
                if not d["anio"]:
                    quiza.append(i)
                elif not anio or str(d["anio"])[:4] == anio[:4]:
                    si.append(i)
                else:
                    otro_anio.append(i)
            elif not ap and primero and primero <= _fichas(d["titulo"]):
                quiza.append(i)
        return si, otro_anio, quiza

    # ---- texto ----
    def _texto(self, i):
        """(todo pegado, donde empieza cada tramo de una sola pagina, los tramos).
        Tramo: (fila, pagina, impresa). Un parrafo que cruza de pagina trae varios."""
        if i not in self._textos:
            partes, cortes, tramos, n = [], [], [], 0
            for k, f in enumerate(self.filas[i]):
                suyos = biblioteca.tramos(f)
                for (a, pag, imp), (z, _, _) in zip(suyos, suyos[1:] + [(None, 0, "")]):
                    p = _pegado(f["texto"][a:z])
                    cortes.append(n)
                    partes.append(p)
                    tramos.append((k, pag, imp))
                    n += len(p)
            self._textos[i] = ("".join(partes), cortes, tramos)
        return self._textos[i]

    def _exacto(self, i, trozo):
        """[(primer tramo, ultimo tramo)] de cada vez que aparece."""
        import bisect
        todo, cortes, _ = self._texto(i)
        aguja, salida, desde = _pegado(trozo), [], 0
        while aguja and len(salida) < 20:
            k = todo.find(aguja, desde)
            if k < 0:
                break
            salida.append((bisect.bisect_right(cortes, k) - 1,
                           bisect.bisect_right(cortes, k + len(aguja) - 1) - 1))
            desde = k + 1
        return salida

    def _literal(self, i, texto):
        """Donde esta la cita entera en ese documento, o []. Con omisiones, todos
        los trozos deben estar, y cada uno cerca del anterior. En tramos, como _exacto."""
        trozos = _trozos(texto)
        salida = []
        for a, b in self._exacto(i, trozos[0]):
            ultimo = b
            for t in trozos[1:]:
                sigue = [y for x, y in self._exacto(i, t) if ultimo <= x <= ultimo + 12]
                if not sigue:
                    break
                ultimo = sigue[0]
            else:
                salida.append((a, ultimo))
        return salida

    def _con_el_siguiente(self, i, k):
        """La fila con el parrafo que sigue, por si la cita los cruza."""
        f = self.filas[i][k]
        if k + 1 >= len(self.filas[i]):
            return f
        otra, corre = self.filas[i][k + 1], len(f["texto"]) + 1
        cortes = biblioteca.tramos(f)[1:] + [(a + corre, p, m) for a, p, m in biblioteca.tramos(otra)]
        return dict(f, texto=f"{f['texto']} {otra['texto']}", cortes=json.dumps(cortes))

    def _parecido(self, texto, solo=None):
        """El pasaje mas parecido: (doc, fila, pasaje literal, donde empieza,
        tramos distintos en la cita, tramos distintos en la obra) o None."""
        q = _palabras(texto)
        claves = list(dict.fromkeys(w for w, _, _ in q if len(w) > 3))[:40]
        if len(q) < MIN_PALABRAS or not claves:
            return None
        sql = "SELECT rowid n FROM parrafos WHERE parrafos MATCH ?"
        if solo:
            sql += f" AND doc IN ({','.join('?' * len(solo))})"
        filas = self.db.execute(sql + " ORDER BY bm25(parrafos) LIMIT 15",
                                (" OR ".join(f'"{w}"' for w in claves), *(solo or []))).fetchall()
        mejor, marca = None, 0
        qw = [w for w, _, _ in q]
        for r in filas:
            i, k = self.donde[r["n"]]
            if i not in self.docs:
                continue
            junto = self._con_el_siguiente(i, k)["texto"]
            t = _palabras(junto)
            tw = [w for w, _, _ in t]
            ancho, quiero = len(qw), set(qw)
            if not tw:
                continue
            en = [w in quiero for w in tw]
            cuenta = sum(en[:ancho])
            ini, tope = 0, cuenta
            for s in range(1, max(1, len(tw) - ancho + 1)):
                cuenta += en[s + ancho - 1] - en[s - 1]
                if cuenta > tope:
                    ini, tope = s, cuenta
            holgura = max(3, ancho // 4)
            a, z = max(0, ini - holgura), min(len(tw), ini + ancho + holgura)
            sm = difflib.SequenceMatcher(None, qw, tw[a:z], autojunk=False)
            iguales = [b for b in sm.get_matching_blocks() if b.size]
            if not iguales:
                continue
            # La ventana trae palabras de mas en las puntas: se recorta a lo que
            # corresponde a la cita.
            pi = max(0, iguales[0].b - iguales[0].a)
            pf = min(z - a, iguales[-1].b + iguales[-1].size + len(qw) - iguales[-1].a - iguales[-1].size)
            comunes = sum(b.size for b in iguales)
            puntos = 2 * comunes / (len(qw) + pf - pi)
            if puntos > marca and comunes >= MIN_PALABRAS - 1:
                marca = puntos
                base = t[a + pi][1]
                # Con la puntuacion de cierre fuera, como en la cita.
                libro = junto[base:t[a + pf - 1][2]]
                sm = difflib.SequenceMatcher(None, qw, tw[a + pi:a + pf], autojunk=False)
                dq, dl = [], []
                for op, x1, x2, y1, y2 in sm.get_opcodes():
                    if op != "equal":
                        if x2 > x1:
                            dq.append((q[x1][1], q[x2 - 1][2]))
                        if y2 > y1:
                            dl.append((t[a + pi + y1][1] - base, t[a + pi + y2 - 1][2] - base))
                mejor = (i, k, libro, base, dq, dl)
        return mejor if marca >= PARECIDO else None

    # ---- paginas ----
    def _fila(self, i, vez, texto=None):
        """Como un resultado de Biblioteca.buscar: sirve para cita() y para abrir. La
        pagina es la del texto citado, no la del comienzo del parrafo."""
        tramos = self._texto(i)[2]
        (k, p, imp), (_, q, imq) = tramos[vez[0]], tramos[vez[1]]
        return dict(self.docs[i], doc=i, texto=self.filas[i][k]["texto"], pasaje=texto,
                    pagina=p, impresa=imp, hasta=q, impresa_hasta=imq)

    def _pagina(self, i, veces, obra):
        """(estado, vez, nota) segun la pagina que dice la cita."""
        tramos = self._texto(i)[2]
        citadas = set(obra["paginas"])
        primera = self._fila(i, veces[0])
        if not citadas:
            return "falta_pagina", veces[0], f"El texto está en {biblioteca.esta_en(primera)}."
        for vez in veces:
            tramo = tramos[vez[0]:vez[1] + 1]
            suyas = {str(p) if obra["del_pdf"] else imp.lower() for _, p, imp in tramo} - {""}
            if suyas & citadas:
                falta = "" if suyas <= citadas else \
                    f"El texto ocupa {biblioteca.esta_en(self._fila(i, vez))}: cítalas todas."
                return "ok", vez, falta
            # Sin PDF con que cotejar, un parrafo que cruza de pagina quedo en la primera.
            if self.filas[i][tramo[-1][0]]["dudosa"] and {str(int(s) + 1) for s in suyas if s.isdigit()} & citadas:
                return "ok", vez, "El párrafo empieza en la página anterior y puede seguir en la que citas."
        if not obra["del_pdf"] and not primera["impresa"]:
            return "sin_impresa", veces[0], (f"El texto está en la página {primera['pagina']} del PDF, que no "
                                             "tiene número impreso reconocido. Compara con la que citas.")
        return "pagina", veces[0], (f"Las palabras coinciden, pero el texto está en {biblioteca.esta_en(primera)}, "
                                    "no en la página que citas.")

    # ---- el veredicto ----
    def revisar(self, literal):
        texto, cita = literal["texto"], literal["cita"]
        r = dict(texto=texto, cita=cita["texto"] if cita else "", estado="", nota="", fila=None,
                 distinto=[], distinto_obra=[])

        def pon(estado, nota="", fila=None):
            r.update(estado=estado, nota=nota, fila=fila)
            return r

        if not cita:
            for i in self.docs:
                v = self._literal(i, texto)
                if v:
                    f = self._fila(i, v[0], texto)
                    return pon("sin_cita", f"Está en «{f['titulo']}», {biblioteca.pagina_en_texto(f)}.", f)
            return pon("comillas")

        # Con varias obras en el parentesis vale la primera que lo tenga.
        conocidas, otros, probables = [], [], []
        for o in cita["obras"]:
            si, otro, quiza = self.obras(o["quien"], o["anio"])
            conocidas += [(o, i) for i in si]
            otros += [(o, i) for i in otro]
            probables += [(o, i) for i in quiza]
        for o, i in conocidas:
            v = self._literal(i, texto)
            if v:
                estado, vez, nota = self._pagina(i, v, o)
                return pon(estado, nota, self._fila(i, vez, texto))
        for o, i in probables:
            v = self._literal(i, texto)
            if v:
                estado, vez, nota = self._pagina(i, v, o)
                falta = f"Lo encontré en «{self.docs[i]['titulo']}», sin autor o año registrados."
                return pon(estado, f"{nota} {falta}".strip(), self._fila(i, vez, texto))
        for o, i in otros:
            v = self._literal(i, texto)
            if v:
                f = self._fila(i, v[0], texto)
                return pon("anio", f"El texto está en {biblioteca.quien_y_cuando(f)}, "
                                   f"{biblioteca.pagina_en_texto(f)}, no en la obra del año que citas.", f)

        suyas = [i for _, i in conocidas + probables]
        if suyas:
            m = self._parecido(texto, suyas)
            if m:
                i, k, libro, desde, dq, dl = m
                r.update(distinto=dq, distinto_obra=dl, libro=libro)
                f = dict(self.docs[i], **biblioteca.situar(self._con_el_siguiente(i, k), libro, desde))
                f["texto"] = self.filas[i][k]["texto"]
                return pon("texto", f"En la obra, {biblioteca.pagina_en_texto(f)}:", f)
        # Fuera de la obra citada solo cuenta el texto identico: uno parecido
        # en otro libro no prueba nada.
        for i in self.docs:
            if i in suyas:
                continue
            v = self._literal(i, texto)
            if v:
                f = self._fila(i, v[0], texto)
                quien = biblioteca.quien_y_cuando(f)
                if not quien:
                    return pon("sin_obra", f"El texto está tal cual en «{f['titulo']}», "
                               f"{biblioteca.pagina_en_texto(f)}, un documento sin autor o año. Si es la "
                               "obra que citas, complétale los datos en la Biblioteca y revisa de nuevo.", f)
                return pon("obra", f"El texto está tal cual en «{f['titulo']}» ({quien}), "
                           f"{biblioteca.pagina_en_texto(f)}. Puede ser una cita de segunda mano.", f)
        if conocidas:
            return pon("ausente", "La obra está en tu Biblioteca y no encontré ese texto. Puede ser una "
                       "paráfrasis, una traducción tuya o una parte que se leyó mal.")
        if otros:
            d = self.docs[otros[0][1]]
            return pon("sin_obra", f"De ese autor tienes la obra de {d['anio']}, no la que citas.")
        if not any(o["anio"] for o in cita["obras"]):
            return pon("sin_obra", "La cita no trae autor y año con que buscar la obra.")
        return pon("sin_obra", "Esa obra no está en tu Biblioteca, o está sin autor y año.")


def corregida(r):
    """La cita arreglada, con las palabras y la pagina de la obra. "" si no hay
    nada que copiar."""
    f = r.get("fila")
    if not f or r["estado"] in ("ok", "sin_obra", "sin_impresa"):
        return ""
    return biblioteca.con_cita(f, "")


def formatear_informe(res, nombre_escrito=""):
    """Devuelve un informe en Markdown limpio listo para copiar o guardar."""
    titulo = f"Informe de verificación de citas: {nombre_escrito}" if nombre_escrito else "Informe de verificación de citas"
    lineas = [f"# {titulo}", ""]
    textuales_lista = res.get("textuales") or []
    citas = [r for r in textuales_lista if r["estado"] != "comillas"]
    aparte = [r for r in textuales_lista if r["estado"] == "comillas"]
    parafrasis = res.get("parafrasis") or []

    grupos = [ESTADOS[r["estado"]][1] for r in citas]
    bien = grupos.count("bien")
    nada = grupos.count("nada")
    mal = grupos.count("mal")
    ojo = grupos.count("ojo")
    lineas.append(
        f"**Resumen:** {len(citas)} citas textuales revisadas · "
        f"{bien} coinciden · {mal} no coinciden · {ojo} por completar o comprobar · "
        f"{nada} sin obra con que comparar."
    )
    lineas.append("")

    orden = {"mal": 0, "ojo": 1, "nada": 2, "bien": 3}
    citas_ordenadas = sorted(citas, key=lambda r: (orden.get(ESTADOS[r["estado"]][1], 9), r.get("orden", 0)))
    secciones = [
        ("mal", "## No coinciden"),
        ("ojo", "## Por completar o comprobar"),
        ("nada", "## Sin obra con que comparar"),
        ("bien", "## Coinciden"),
    ]
    for grp, cabecera in secciones:
        items = [r for r in citas_ordenadas if ESTADOS[r["estado"]][1] == grp]
        if not items:
            continue
        lineas.append(cabecera)
        lineas.append("")
        for r in items:
            rotulo = ESTADOS[r["estado"]][0]
            cita_txt = f" {r['cita']}" if r.get("cita") else ""
            lineas.append(f"- **[{rotulo}]** “{r['texto']}”{cita_txt}")
            if r.get("nota"):
                lineas.append(f"  - Nota: {r['nota']}")
            if r["estado"] == "texto" and r.get("libro"):
                lineas.append(f"  - En la obra: “{r['libro']}”")
            sugerida = corregida(r)
            if sugerida:
                lineas.append(f"  - Cita sugerida: {sugerida}")
        lineas.append("")

    if aparte:
        lineas.append("## Entre comillas y sin cita")
        lineas.append("")
        for r in aparte:
            lineas.append(f"- “{r['texto']}”")
        lineas.append("")

    if parafrasis:
        lineas.append("## Obras citadas sin comillas (paráfrasis o menciones)")
        lineas.append("")
        for p in parafrasis:
            estado = (
                "está en la Biblioteca"
                if p.get("esta")
                else "puede estar (documento sin autor o año)"
                if p.get("quiza")
                else "no está en la Biblioteca"
            )
            lineas.append(f"- {p['quien']}, {p['anio']}: {estado}")
        lineas.append("")

    return "\n".join(lineas).rstrip() + "\n"


def verificar(ruta, bib, avisar=None):
    """{"textuales": [...], "parafrasis": [...]}. Lo que hay que mirar, primero."""
    parrafos = leer(ruta)
    literales, sueltas = textuales(parrafos)
    v = Verificador(bib, parrafos)
    salida = []
    for n, x in enumerate(literales):
        if avisar:
            avisar(n + 1, len(literales))
        salida.append(dict(v.revisar(x), orden=n))
    vistas, parafrasis = set(), []
    for c in sueltas:
        for o in c["obras"]:
            clave = (_normal(o["quien"]), o["anio"])
            if clave not in vistas:
                vistas.add(clave)
                si, _, quiza = v.obras(o["quien"], o["anio"])
                parafrasis.append(dict(quien=o["quien"], anio=o["anio"], esta=bool(si), quiza=bool(quiza)))
    return dict(textuales=salida, parafrasis=parafrasis)


if __name__ == "__main__":
    import sys
    b = biblioteca.Biblioteca(":memory:")
    b.actualizar(sys.argv[2:])
    res = verificar(sys.argv[1], b)
    for x in res["textuales"]:
        print(f"[{ESTADOS[x['estado']][0]}] “{x['texto'][:110]}” {x['cita']}\n    {x['nota']} {x.get('libro', '')}")
    print("Sin comillas:", [(p["quien"], p["anio"], p["esta"]) for p in res["parafrasis"]])
