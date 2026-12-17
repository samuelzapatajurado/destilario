# -*- coding: utf-8 -*-
"""Pruebas de mineru_identidad.py (autores, ano y revista desde Zotero o el DOI).

Uso, con el Python del motor:

    C:\\Herramientas\\mineru4\\.venv\\Scripts\\python.exe prueba_identidad.py

Arma una biblioteca de Zotero inventada (la misma forma de tablas, con dos
referencias) y nunca toca la de verdad ni sale a internet.
"""
import json
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

MINERU = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MINERU))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from destilario import identidad as I, pulido as P  # noqa: E402
import prueba_pulido as PP    # noqa: E402


def biblioteca(carpeta):
    """Una zotero.sqlite pequena: un articulo con DOI, uno sin DOI y uno borrado."""
    carpeta.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(carpeta / "zotero.sqlite")
    con.executescript("""
        CREATE TABLE items (itemID INTEGER PRIMARY KEY, key TEXT);
        CREATE TABLE fields (fieldID INTEGER PRIMARY KEY, fieldName TEXT);
        CREATE TABLE itemDataValues (valueID INTEGER PRIMARY KEY, value TEXT);
        CREATE TABLE itemData (itemID INT, fieldID INT, valueID INT);
        CREATE TABLE deletedItems (itemID INT);
        CREATE TABLE creators (creatorID INTEGER PRIMARY KEY, firstName TEXT, lastName TEXT);
        CREATE TABLE creatorTypes (creatorTypeID INTEGER PRIMARY KEY, creatorType TEXT);
        CREATE TABLE itemCreators (itemID INT, creatorID INT, creatorTypeID INT, orderIndex INT);
        INSERT INTO creatorTypes VALUES (1, 'author'), (2, 'editor');
    """)
    campos = {}

    def poner(item, campo, valor):
        fid = campos.setdefault(campo, len(campos) + 1)
        con.execute("INSERT OR IGNORE INTO fields VALUES (?, ?)", (fid, campo))
        vid = con.execute("INSERT INTO itemDataValues (value) VALUES (?)", (valor,)).lastrowid
        con.execute("INSERT INTO itemData VALUES (?, ?, ?)", (item, fid, vid))

    def autor(item, orden, apellido, nombre, tipo=1):
        cid = con.execute("INSERT INTO creators (firstName, lastName) VALUES (?, ?)",
                          (nombre, apellido)).lastrowid
        con.execute("INSERT INTO itemCreators VALUES (?, ?, ?, ?)", (item, cid, tipo, orden))

    con.execute("INSERT INTO items VALUES (1, 'AAAA'), (2, 'BBBB'), (3, 'CCCC')")
    poner(1, "title", "The efficacy of the Friendly Attac serious digital game to promote prosocial bystander behavior")
    poner(1, "DOI", "10.1016/j.chb.2017.10.011")
    poner(1, "date", "2018-02-00 February 2018")
    poner(1, "publicationTitle", "Computers in Human Behavior")
    autor(1, 0, "DeSmet", "Ann")
    autor(1, 1, "Van Cleemput", "Katrien")
    poner(2, "title", "Un estudio de prueba")
    poner(2, "date", "2021")
    poner(2, "extra", "DOI: 10.9999/prueba.1")
    poner(2, "publicationTitle", "Revista Colombiana de Pruebas")
    autor(2, 0, "Pérez Gómez", "María José")
    poner(3, "title", "Borrado del todo")
    con.execute("INSERT INTO deletedItems VALUES (3)")
    con.commit()
    con.close()


def prueba_zotero(tmp):
    biblioteca(tmp / "Zotero")
    z = I.Zotero(tmp / "Zotero")
    assert z.cargar() and z.total == 2, (z.total, z.error)
    f = z.buscar("10.1016/J.CHB.2017.10.011")          # el DOI, sin importar mayusculas
    assert f["autores"][0] == ("DeSmet", "Ann") and f["anio"] == 2018, f
    assert f["revista"] == "Computers in Human Behavior"
    # Por titulo, sin tildes ni signos, y con el subtitulo de mas o de menos.
    assert z.buscar("", "THE EFFICACY of the Friendly-Attac serious digital game to promote")["anio"] == 2018
    assert z.buscar("10.9999/prueba.1")["fuente"] == "Zotero"   # el DOI anotado en "extra"
    assert z.buscar("", "Borrado del todo") is None              # en la papelera
    assert z.buscar("", "corto") is None


def prueba_nombres_y_autores(tmp):
    f = {"autores": [("DeSmet", "Ann"), ("Van Cleemput", "Katrien")], "anio": 2018}
    assert I.nombre_de_cita(f, "The efficacy of the Friendly Attac serious digital game") == \
        "DeSmet_2018_efficacy_Friendly_Attac"
    assert I.nombre_de_cita({"autores": [("Pérez Gómez", "M.")], "anio": 2021}, "Un estudio de prueba") == \
        "PerezGomez_2021_estudio_prueba"
    assert I.nombre_de_cita({"autores": [], "anio": 2021}, "x") == ""
    assert I.autores_en_texto([("DeSmet", "Ann"), ("Pérez Gómez", "María José")]) == \
        "DeSmet, A.; Pérez Gómez, M. J."


def prueba_pulir_con_zotero(tmp):
    biblioteca(tmp / "Zotero")
    I._ZOTERO = I.Zotero(tmp / "Zotero")
    try:
        carpeta = PP.armar(tmp)
        r = P.pulir(carpeta, origen="Estudio de prueba.pdf", fecha="2026-10-16", zotero=True)
        assert r["hecho"] and r["datos_de"] == "Zotero", r
        assert Path(r["carpeta"]).name == "PerezGomez_2021_estudio_prueba", r["carpeta"]
        md = Path(r["md"]).read_text(encoding="utf-8")
        cabeza = md[:md.index("\n---", 3)]
        for renglon in ('autores: "Pérez Gómez, M. J."', "anio: 2021",
                        'revista: "Revista Colombiana de Pruebas"', 'datos_de: "Zotero"'):
            assert renglon in cabeza, (renglon, cabeza)
        # Sin pedirlo, nada de Zotero.
        otra = PP.armar(tmp / "otra")
        r2 = P.pulir(otra, renombrar=False)
        assert r2["datos_de"] == "" and "autores:" not in Path(r2["md"]).read_text(encoding="utf-8")
    finally:
        I._ZOTERO = None


def prueba_doi_en_internet_sin_red(tmp):
    """La respuesta de Crossref, sin salir a internet."""
    respuesta = {"message": {"author": [{"family": "Halperin", "given": "Eran"}],
                             "issued": {"date-parts": [[2013, 3]]},
                             "container-title": ["Psychological Science"],
                             "title": ["Can Emotion Regulation Change Political Attitudes"]}}

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps(respuesta).encode()

    pedidos = []
    original = I.urllib.request.urlopen
    I.urllib.request.urlopen = lambda req, timeout=0: (pedidos.append(req.full_url), Resp())[1]
    try:
        f = I.buscar_doi_en_internet("10.1177/0956797612452572")
        assert f["autores"] == [("Halperin", "Eran")] and f["anio"] == 2013, f
        assert f["fuente"] == "Crossref" and f["revista"] == "Psychological Science"
        assert pedidos == ["https://api.crossref.org/works/10.1177/0956797612452572"], pedidos
        # Con la opcion apagada no se pregunta nada.
        pedidos.clear()
        I._ZOTERO = I.Zotero(tmp / "no hay")
        assert I.ficha_de("10.1177/0956797612452572", "", usar_internet=False) is None
        assert pedidos == []
        assert I.buscar_doi_en_internet("no es un doi") is None and pedidos == []
    finally:
        I.urllib.request.urlopen = original
        I._ZOTERO = None


def main():
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    mal = 0
    for p in pruebas:
        tmp = Path(tempfile.mkdtemp(prefix="mnru_pi_"))
        try:
            p(tmp)
            print("bien ", p.__name__)
        except Exception as e:
            mal += 1
            import traceback
            traceback.print_exc()
            print("MAL  ", p.__name__, repr(e))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    print(f"{len(pruebas) - mal} de {len(pruebas)} pruebas bien")
    sys.exit(1 if mal else 0)


if __name__ == "__main__":
    main()
