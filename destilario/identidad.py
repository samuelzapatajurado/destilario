#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Destilario · quién escribió el documento: autores, año y revista.

Dos fuentes, las dos opcionales, y ninguna es requisito:

  1. Zotero, si la persona lo tiene en este computador. Se lee una COPIA de su
     base de datos (zotero.sqlite): no se toca la original, no hace falta que
     Zotero este abierto ni que este cerrado, y no sale nada del computador.
     Se busca por DOI y, si no, por titulo.

  2. El DOI en internet (Crossref), solo si la persona lo enciende en Ajustes.
     Va apagado por defecto: envia el DOI fuera del computador. Solo el DOI.

Lo usa destilario/pulido.py para completar el encabezado del .md y el nombre de la
carpeta (Apellido_Ano_Titulo corto).
"""

import json
import os
import re
import shutil
import sqlite3
import tempfile
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path


def _sin_tildes(texto):
    return "".join(c for c in unicodedata.normalize("NFKD", texto or "") if not unicodedata.combining(c))


def _clave(texto):
    return re.sub(r"[^0-9a-z]", "", _sin_tildes(texto).lower())


def _anio(texto):
    m = re.search(r"\b(1[5-9]\d\d|20\d\d)\b", texto or "")
    return int(m.group(1)) if m else None


# ----------------------------------------------------------------------
#  Zotero
# ----------------------------------------------------------------------
def carpeta_de_zotero():
    """Donde guarda Zotero sus datos: la que diga su configuracion o la de
    siempre (Mis documentos del usuario, carpeta Zotero)."""
    casa = Path.home()
    perfiles = Path(os.environ.get("APPDATA", casa)) / "Zotero" / "Zotero" / "Profiles"
    try:
        for prefs in perfiles.glob("*/prefs.js"):
            texto = prefs.read_text(encoding="utf-8", errors="replace")
            m = re.search(r'user_pref\("extensions\.zotero\.dataDir",\s*"(.+?)"\);', texto)
            if m:
                d = Path(m.group(1).encode().decode("unicode_escape"))
                if (d / "zotero.sqlite").exists():
                    return d
    except OSError:
        pass
    d = casa / "Zotero"
    return d if (d / "zotero.sqlite").exists() else None


class Zotero:
    """Lo minimo de una biblioteca de Zotero para reconocer un documento.

    Se carga una sola vez por sesion (unas decenas de milisegundos con cientos
    de referencias) y se vuelve a leer si la base cambio."""

    def __init__(self, carpeta=None):
        self.carpeta = Path(carpeta) if carpeta else carpeta_de_zotero()
        self.por_doi = {}
        self.por_titulo = {}
        self.total = 0
        self.error = ""
        self._marca = None

    @property
    def disponible(self):
        return bool(self.carpeta) and (self.carpeta / "zotero.sqlite").exists()

    def cargar(self):
        if not self.disponible:
            self.error = "no encontré Zotero en este computador"
            return False
        base = self.carpeta / "zotero.sqlite"
        try:
            marca = base.stat().st_mtime
        except OSError as e:
            self.error = str(e)
            return False
        if marca == self._marca:
            return True
        tmp = Path(tempfile.mkdtemp(prefix="mnru_zot_"))
        try:
            copia = tmp / "z.sqlite"
            shutil.copy2(base, copia)
            con = sqlite3.connect(f"file:{copia.as_posix()}?mode=ro", uri=True)
            try:
                self._leer(con)
            finally:
                con.close()
            self._marca = marca
            self.error = ""
            return True
        except Exception as e:
            self.error = f"no se pudo leer Zotero: {e}"
            return False
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def _leer(self, con):
        campos = {}
        q = """SELECT d.itemID, f.fieldName, v.value
               FROM itemData d JOIN fields f ON f.fieldID = d.fieldID
               JOIN itemDataValues v ON v.valueID = d.valueID
               WHERE f.fieldName IN ('title', 'DOI', 'date', 'publicationTitle', 'bookTitle',
                                     'proceedingsTitle', 'university', 'publisher', 'extra')
                 AND d.itemID NOT IN (SELECT itemID FROM deletedItems)"""
        for item, campo, valor in con.execute(q):
            campos.setdefault(item, {})[campo] = valor
        autores = {}
        q = """SELECT ic.itemID, c.lastName, c.firstName, ct.creatorType
               FROM itemCreators ic JOIN creators c ON c.creatorID = ic.creatorID
               JOIN creatorTypes ct ON ct.creatorTypeID = ic.creatorTypeID
               ORDER BY ic.itemID, ic.orderIndex"""
        for item, apellido, nombre, tipo in con.execute(q):
            autores.setdefault(item, []).append((apellido or "", nombre or "", tipo))
        self.por_doi, self.por_titulo = {}, {}
        for item, c in campos.items():
            titulo = c.get("title", "")
            if not titulo:
                continue
            todos = autores.get(item, [])
            # Los autores; si no hay, los editores (un libro editado).
            elegidos = [a for a in todos if a[2] == "author"] or [a for a in todos if a[2] == "editor"]
            ficha = {
                "autores": [(a[0], a[1]) for a in elegidos if a[0] or a[1]],
                "anio": _anio(c.get("date", "")),
                "revista": (c.get("publicationTitle") or c.get("bookTitle")
                            or c.get("proceedingsTitle") or c.get("university") or ""),
                "titulo_zotero": titulo,
                "fuente": "Zotero",
            }
            doi = c.get("DOI") or ""
            if not doi:
                m = re.search(r"\bDOI:\s*(10\.\S+)", c.get("extra", ""), flags=re.I)
                doi = m.group(1) if m else ""
            if doi:
                self.por_doi[doi.strip().lower()] = ficha
            k = _clave(titulo)
            if len(k) >= 12:
                self.por_titulo.setdefault(k, ficha)
        self.total = len(campos)

    def buscar(self, doi="", titulo=""):
        """La ficha del documento, o None. Primero por DOI, que es inequivoco;
        si no, por titulo completo (sin tildes, signos ni mayusculas)."""
        if not self.cargar():
            return None
        if doi and doi.strip().lower() in self.por_doi:
            return self.por_doi[doi.strip().lower()]
        k = _clave(titulo)
        if len(k) < 12:
            return None
        if k in self.por_titulo:
            return self.por_titulo[k]
        # El titulo del PDF a veces trae el subtitulo y el de Zotero no, o al reves.
        for kz, ficha in self.por_titulo.items():
            corto, largo = sorted((k, kz), key=len)
            if len(corto) >= 25 and largo.startswith(corto):
                return ficha
        return None


_ZOTERO = None


def zotero():
    """Una sola biblioteca por proceso."""
    global _ZOTERO
    if _ZOTERO is None:
        _ZOTERO = Zotero()
    return _ZOTERO


# ----------------------------------------------------------------------
#  DOI en internet (Crossref), solo si la persona lo encendio
# ----------------------------------------------------------------------
def buscar_doi_en_internet(doi, espera=8):
    """La ficha de un DOI segun Crossref, o None. Solo se envia el DOI."""
    doi = (doi or "").strip()
    if not re.match(r"10\.\d{4,9}/\S+$", doi):
        return None
    url = "https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="/")
    pedido = urllib.request.Request(url, headers={"User-Agent": "Destilario/1.0.0"})
    try:
        with urllib.request.urlopen(pedido, timeout=espera) as resp:
            datos = json.loads(resp.read().decode("utf-8")).get("message", {})
    except Exception:
        return None
    autores = [(a.get("family", ""), a.get("given", "")) for a in datos.get("author", [])
               if a.get("family") or a.get("given")]
    fecha = (datos.get("issued") or datos.get("published-print") or datos.get("published-online") or {})
    partes = (fecha.get("date-parts") or [[None]])[0]
    revista = (datos.get("container-title") or [""])[0]
    titulo = (datos.get("title") or [""])[0]
    if not (autores or partes[0] or revista):
        return None
    return {"autores": autores, "anio": partes[0] if partes and partes[0] else None,
            "revista": revista, "titulo_zotero": titulo, "fuente": "Crossref"}


# ----------------------------------------------------------------------
#  Lo que se escribe
# ----------------------------------------------------------------------
def autores_en_texto(autores, tope=12):
    """"De Smet, A.; Van Cleemput, K.; ..." con las iniciales del nombre."""
    partes = []
    for apellido, nombre in autores[:tope]:
        iniciales = " ".join(p[0] + "." for p in re.split(r"[\s.\-]+", nombre) if p)
        partes.append(f"{apellido}, {iniciales}".strip(", ") if apellido else nombre)
    if len(autores) > tope:
        partes.append("et al.")
    return "; ".join(partes)


_VACIAS = {"a", "an", "the", "of", "to", "in", "on", "for", "and", "or", "with", "by", "from",
           "de", "del", "la", "el", "los", "las", "en", "y", "o", "para", "por", "con", "un", "una",
           "al", "lo", "que", "se", "su", "sus", "como", "can", "is", "are", "how", "what", "why"}


def nombre_de_cita(ficha, titulo, palabras=3):
    """El nombre corto de la carpeta: Apellido_Ano_Tres_palabras ("DeSmet_2018_
    Friendly_Attac_serious"). Sin apellido o sin ano no hay nombre de cita."""
    if not ficha or not ficha.get("autores") or not ficha.get("anio"):
        return ""
    apellido = ficha["autores"][0][0] or ficha["autores"][0][1]
    # "Pérez Gómez" -> "PerezGomez"; "DeSmet" se queda como esta (title()
    # lo dejaria en "Desmet").
    apellido = "".join(w[:1].upper() + w[1:] for w in _sin_tildes(apellido).split())
    apellido = re.sub(r"[^A-Za-z0-9]", "", apellido)
    if not apellido:
        return ""
    sueltas = [re.sub(r"[^A-Za-z0-9]", "", _sin_tildes(w))
               for w in re.split(r"[\s:;,.?!()\[\]\"'/\-]+", titulo or ficha.get("titulo_zotero", ""))]
    utiles = [w for w in sueltas if w and w.lower() not in _VACIAS][:palabras]
    return "_".join([apellido, str(ficha["anio"])] + utiles)


def ficha_de(doi, titulo, usar_zotero=True, usar_internet=False):
    """Busca en Zotero y, si alli no esta y la persona lo permitio, por el DOI
    en internet. Devuelve la ficha o None. Nunca lanza errores."""
    try:
        if usar_zotero:
            f = zotero().buscar(doi, titulo)
            if f:
                return f
        if usar_internet and doi:
            return buscar_doi_en_internet(doi)
    except Exception:
        pass
    return None


if __name__ == "__main__":
    import sys
    z = zotero()
    t0 = time.time()
    ok = z.cargar()
    print(f"Zotero: {z.carpeta} · {'leído' if ok else z.error} · {z.total} referencias · "
          f"{len(z.por_doi)} con DOI · {time.time() - t0:.2f} s")
    if len(sys.argv) > 1:
        print(json.dumps(ficha_de(sys.argv[1], " ".join(sys.argv[2:])), ensure_ascii=False, indent=1))
