# -*- coding: utf-8 -*-
"""
Destilario · Cotejo: comparar lo que leyó el motor con el texto que trae el PDF.

El motor une en un solo párrafo el que empieza en una página y termina en la
siguiente, y lo anota entero en la primera. Medido el 2026-12-30 en 29 documentos:
6,5 % de las frases quedaba con una página equivocada. Aquí se halla en qué palabra
cambia la página, y de paso se arreglan dos descuidos del motor:

  - palabras partidas por el guion de fin de renglón ("aná- lisis");
  - la inicial que se pierde cuando va en letra más grande ("manda" por "Amanda").

Nada se adivina: sin una prueba en el PDF o en el propio documento, se deja como está.
Un PDF escaneado no trae texto, y entonces aquí no hay con qué comparar.

Lo usan la Biblioteca (documentos ya convertidos) y mineru_v4 (los nuevos). No importa
nada del motor.
"""
from collections import Counter
import re
import threading
import unicodedata

VENTANA = 24                # letras seguidas que bastan para reconocer un lugar
MAX_PAGINAS = 4             # páginas que puede abarcar un párrafo
PDFIUM = threading.Lock()   # pypdfium2 no admite dos hilos a la vez

# pdfium marca con U+FFFE la palabra partida al final de un renglón.
_RE_CORTE_RENGLON = re.compile("(?:\ufffe|\u00ad|(?<=[^\\W\\d_])-(?=\\r?\\n))\\s*")


# ----------------------------------------------------------------------
#  Texto del PDF
# ----------------------------------------------------------------------
def paginas_del_pdf(ruta):
    """El texto de cada página, o [] si el PDF no se deja leer."""
    try:
        import pypdfium2
    except ImportError:
        return []
    with PDFIUM:
        try:
            pdf = pypdfium2.PdfDocument(str(ruta))
        except Exception:
            return []
        try:
            return [_RE_CORTE_RENGLON.sub("", p.get_textpage().get_text_range()) for p in pdf]
        except Exception:
            return []
        finally:
            pdf.close()


_RE_SIGNOS = re.compile(r"[\W_]+")


def letras(texto):
    """Letras y números seguidos, sin tildes ni signos. Así no estorban espacios,
    guiones ni ligaduras."""
    return _RE_SIGNOS.sub("", unicodedata.normalize("NFKD", texto).lower().replace("ς", "σ"))


_LETRAS_DE = {}


def pegar(texto):
    """(letras(texto), a qué posición del texto corresponde cada una). Es mucho más lenta."""
    salida, donde = [], []
    for i, c in enumerate(texto):
        x = _LETRAS_DE.get(c)
        if x is None:
            x = _LETRAS_DE[c] = letras(c)
        if x:
            salida.append(x)
            donde.extend([i] * len(x))
    return "".join(salida), donde


class Pdf:
    """El texto de un PDF listo para comparar. La página 1 es la primera del archivo
    más el desfase: si solo se convirtió de la 41 a la 60, el desfase es 40."""

    def __init__(self, ruta, desfase=0):
        self.crudas = paginas_del_pdf(ruta) if ruta else []
        self.desfase = desfase
        self._pegadas = {}
        self._palabras = {}

    def __len__(self):
        return len(self.crudas)

    def _cruda(self, pagina):
        i = pagina - 1 - self.desfase
        return self.crudas[i] if 0 <= i < len(self.crudas) else ""

    def pegada(self, pagina):
        if pagina not in self._pegadas:
            self._pegadas[pagina] = letras(self._cruda(pagina))
        return self._pegadas[pagina]

    def palabras(self, pagina):
        """{palabra sin su primera letra: {palabras}} y el conjunto de palabras."""
        if pagina not in self._palabras:
            todas = set(re.findall(r"[^\W\d_]+", self._cruda(pagina)))
            sin_inicial = {}
            for p in todas:
                if p[0].isupper() and len(p) > 3:
                    sin_inicial.setdefault(p[1:], set()).add(p)
            self._palabras[pagina] = (sin_inicial, todas)
        return self._palabras[pagina]


# ----------------------------------------------------------------------
#  Dónde cambia la página
# ----------------------------------------------------------------------
def inicio_de_palabra(texto, pos):
    """La misma posición si ahí empieza una palabra; si no, donde empieza la
    siguiente. None si ya no hay más: una palabra partida es de la página en que empieza."""
    if pos <= 0 or texto[pos - 1:pos].isspace():
        return pos if pos < len(texto) else None
    m = re.search(r"\s+(?=\S)", texto[pos:])
    return pos + m.end() if m else None


def ubicar(texto, pagina, pdf, puede_cruzar=True):
    """(cortes, seguro) de un párrafo que empieza en esa página.

    cortes es [(posición, página)]: desde ahí el texto ya es de esa página. seguro
    dice si el final del párrafo se encontró donde los cortes dicen que está.
    puede_cruzar: solo el último párrafo de una página puede seguir en otra; sirve
    para aceptar como prueba un final muy corto."""
    k = letras(texto)
    if not k or not len(pdf):
        return [], False
    if k in pdf.pegada(pagina):
        return [], True
    donde = pegar(texto)[1]
    # Los comienzos de palabra, en la numeración de k.
    comienzos = [i for i in range(len(k)) if donde[i] == 0 or
                 (i and donde[i] != donde[i - 1] and texto[donde[i] - 1].isspace())]
    cortes, desde, actual = [], 0, pagina
    while actual < pagina + MAX_PAGINAS - 1:
        for mas in (1, 2):      # 2: hay una página entera de figuras de por medio
            corte = _corte(k, comienzos, desde, pdf.pegada(actual), pdf.pegada(actual + mas),
                           puede_cruzar and mas == 1)
            if corte is not None:
                break
        else:
            break
        actual += mas
        desde = corte
        pos = donde[corte]      # "«Hola": la palabra empieza en el signo que la abre
        while pos and not texto[pos - 1].isspace():
            pos -= 1
        cortes.append((pos, actual))
    fin = k[max(desde, len(k) - VENTANA):]
    return cortes, len(fin) >= 4 and fin in pdf.pegada(actual)


def _corte(k, comienzos, desde, esta, sigue, puede_cruzar):
    """En qué comienzo de palabra pasa el texto de una página a la siguiente, o None."""
    if not sigue:
        return None
    suyos = [i for i in comienzos if i >= desde]
    signo = []                  # +1: solo está en la siguiente; -1: solo en esta
    for i in suyos:
        v = k[i:i + VENTANA]
        if len(v) < VENTANA:
            break
        a, b = v in esta, v in sigue
        signo.append((i, b - a))
    despues = sum(s > 0 for _, s in signo)
    if despues:
        # El corte que menos contradice lo hallado: antes de él, esta; después, la otra.
        # Si casi todo sigue estando en esta, no hay corte: fue una frase que se repite.
        mejor, puntos, cuenta = None, sum(s < 0 for _, s in signo), despues
        for i, s in signo:
            if s > 0 and cuenta > puntos:
                mejor, puntos = i, cuenta
            cuenta -= s
        if mejor is None:
            return None
        fin = mejor + VENTANA
        # Las ventanas que pisan el cambio de página no están en ninguna: se retrocede
        # mientras el texto siga seguido en la otra página.
        for i in reversed([x for x in suyos if x < mejor]):
            if k[i:fin] not in sigue:
                break
            mejor = i
        return mejor
    if not puede_cruzar:
        return None
    # Al otro lado quedaron menos letras que una ventana: "...la / conducta verbal."
    ultimo = None
    for i in suyos:
        if k[max(desde, i - VENTANA):i] in esta or i == desde:
            ultimo = i
    if ultimo is None or ultimo == desde:
        return None
    cola = k[ultimo:]
    if k[max(desde, ultimo - VENTANA):] in esta or len(cola) < 4:
        return None
    # Cuanto más corto el final, más cerca del comienzo de la página debe estar.
    return ultimo if cola in (sigue if len(cola) >= 12 else sigue[:500]) else None


# ----------------------------------------------------------------------
#  Palabras partidas
# ----------------------------------------------------------------------
_RE_PARTIDA = re.compile(r"(?<![\w-])([^\W\d_]+)- ([^\W\d_]+)")


def vocabulario(textos):
    """Las palabras del documento, sin contar los pedazos de las partidas."""
    v = Counter()
    for t in textos:
        v.update(re.findall(r"[^\W\d_]+", _RE_PARTIDA.sub(" ", t).lower()))
    return v


def unir_partidas(texto, palabras):
    """"aná- lisis" vuelve a ser "análisis", si el documento lo confirma.

    En los documentos reales, la mayoría de los "- " no son palabras partidas sino
    incisos ("al menos- no perjudicar") o signos ("EC- señala"). Solo se une si la
    palabra entera aparece en otra parte del documento, o si el primer pedazo acaba en
    vocal con tilde ("sistemá- ticos"), y nunca si los dos pedazos son palabras."""
    def una(m):
        a, b = m.group(1).lower(), m.group(2).lower()
        if (a in palabras and b in palabras) or (m.group(2)[0].isupper() and not m.group(1).isupper()):
            return m.group()
        partida = a + b in palabras or (a[-1] in "áéíóú" and len(b) > 1
                                        and a not in palabras and b not in palabras)
        return m.group(1) + m.group(2) if partida else m.group()
    return _RE_PARTIDA.sub(una, texto) if "- " in texto else texto


# ----------------------------------------------------------------------
#  Iniciales perdidas
# ----------------------------------------------------------------------
def con_iniciales(texto, pagina, pdf):
    """"manda M. Muñoz" vuelve a ser "Amanda M. Muñoz".

    Solo si en esa página no existe la palabra sin la letra, existe una única con
    ella, y va seguida del mismo texto."""
    sin_inicial, todas = pdf.palabras(pagina)
    if not sin_inicial:
        return texto

    def una(m):
        w = m.group()
        posibles = sin_inicial.get(w, ())
        if w in todas or len(posibles) != 1:
            return w
        entera = next(iter(posibles))
        hoja = pdf.pegada(pagina)
        sigue = letras(texto[m.start():m.end() + 30])[:len(w) + 10]
        antes = letras(texto[max(0, m.start() - 12):m.start()])[-4:]
        if letras(entera[0]) + sigue not in hoja or (len(antes) >= 2 and antes + sigue in hoja):
            return w
        return entera
    return re.sub(r"(?<![^\s(“«\"])[^\W\d_]{3,}", una, texto)
