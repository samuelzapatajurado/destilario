# -*- coding: utf-8 -*-
"""Pruebas de convertir solo algunas paginas de un PDF (2026-10-29).

Sin GPU y sin convertir nada: el calculo de los tramos, la pagina del libro en
el _content_list.json, el pulido de un tramo y lo que la ventana entiende de
"de la ... a la ...".

Uso, con el Python del motor:

    C:\\Herramientas\\mineru4\\.venv\\Scripts\\python.exe prueba_paginas.py
"""
import importlib.machinery
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AQUI))
from destilario import motor, nucleo as N, partes, pulido as M  # noqa: E402


def prueba_tramos():
    t = motor.tramos_de
    assert t(30) == [(0, 30)]                      # entero y corto: de una vez
    assert t(30, (5, 12)) == [(4, 12)]             # "de la 5 a la 12": paginas 4 a 11 desde 0
    assert t(30, (5, 99)) == [(4, 30)]             # mas alla del final: hasta la ultima
    assert t(30, (7, 7)) == [(6, 7)]               # una sola pagina
    assert t(0, (5, 12)) == [(0, 0)]               # no es PDF o no se pudo contar
    for malo in ((0, 3), (12, 5), (31, 40)):
        try:
            t(30, malo)
        except ValueError as e:
            assert "30 páginas" in str(e), e
        else:
            raise AssertionError(malo)
    # Un tramo largo se parte igual que un libro, sin salirse del tramo
    largo = t(459, (101, 300))
    assert largo[0][0] == 100 and largo[-1][1] == 300 and len(largo) > 1
    assert all(b - a <= 2 * partes.PAGINAS for a, b in largo)
    assert all(largo[i][1] == largo[i + 1][0] for i in range(len(largo) - 1))


def prueba_pagina_del_libro():
    with tempfile.TemporaryDirectory() as tmp:
        c = Path(tmp)
        bloques = [{"type": "text", "text": "x", "page_idx": 0}, {"type": "text", "text": "y", "page_idx": 2},
                   {"type": "header", "text": "sin pagina"}]
        (c / "Libro p41-60_content_list.json").write_text(json.dumps(bloques), encoding="utf-8")
        motor.correr_paginas(c, 40)
        dados = json.loads((c / "Libro p41-60_content_list.json").read_text(encoding="utf-8"))
        assert [b.get("page_idx") for b in dados] == [40, 42, None]
        motor.correr_paginas(c, 0)                 # el documento entero no se toca
        assert json.loads((c / "Libro p41-60_content_list.json").read_text(encoding="utf-8")) == dados


def armar_tramo(base):
    """Lo que deja el motor al convertir las paginas 41 a 43 de un libro."""
    c = Path(base) / "Libro p41-43"
    (c / "images").mkdir(parents=True)
    fig = "e" * 64 + ".jpg"
    (c / "images" / fig).write_bytes(b"jpg")
    md = ("# Capítulo 3. La memoria de trabajo\n\nPrimer párrafo del capítulo, en la página 41.\n\n"
          "Segundo párrafo, ya en la 42.\n\nFigura 3.1. Un modelo.  \n"
          f"![](images/{fig})\n\nTercer párrafo, en la 43.\n")
    bloques = [
        {"type": "text", "text": "Capítulo 3. La memoria de trabajo", "text_level": 1, "page_idx": 40},
        {"type": "text", "text": "Primer párrafo del capítulo, en la página 41.", "page_idx": 40},
        {"type": "text", "text": "Segundo párrafo, ya en la 42.", "page_idx": 41},
        {"type": "image", "img_path": f"images/{fig}", "image_caption": ["Figura 3.1. Un modelo."],
         "bbox": [100, 300, 700, 600], "page_idx": 41},
        {"type": "text", "text": "Tercer párrafo, en la 43.", "page_idx": 42},
    ]
    (c / "Libro p41-43.md").write_text(md, encoding="utf-8", newline="")
    (c / "Libro p41-43_content_list.json").write_text(json.dumps(bloques, ensure_ascii=False),
                                                     encoding="utf-8")
    return c


def prueba_pulir_un_tramo():
    with tempfile.TemporaryDirectory() as tmp:
        c = armar_tramo(tmp)
        r = M.pulir(c, origen="Libro.pdf", fecha="2026-10-29", tramo=(41, 43))
        assert r["hecho"], r
        assert (r["paginas"], r["marcadas"]) == (3, 3), r          # "3 de 3 paginas marcadas"
        assert "3 de 3 páginas marcadas" in M.resumen(r)
        md = Path(r["md"]).read_text(encoding="utf-8")
        cabeza = md[:md.index("\n---", 3)]
        assert "paginas: 3" in cabeza and 'paginas_convertidas: "41-43"' in cabeza, cabeza
        # Las marcas dicen la pagina del libro, no 1, 2, 3
        for p in (41, 42, 43):
            assert f"<!-- p. {p} del PDF -->" in md, p
        assert "<!-- p. 1 del PDF -->" not in md
        # La figura lleva la pagina del libro en el nombre
        assert "](images/p42_figura3_eeeeee.jpg)" in md, md
        # Sin titulo en el PDF, el del capitulo (primeras paginas del tramo), y el tramo en el nombre
        assert r["titulo"] == "Capítulo 3. La memoria de trabajo", r["titulo"]
        assert Path(r["carpeta"]).name == "Capitulo 3. La memoria de trabajo p41-43", r["carpeta"]


def prueba_nombre_con_tramo():
    """El tramo va entero al final del nombre, tambien con nombre de cita."""
    with tempfile.TemporaryDirectory() as tmp:
        c = armar_tramo(tmp)
        nueva, md = M._renombrar(c, c / "Libro p41-43.md", "x", "Baddeley_2012_Working_Memory_Theories",
                                 "p41-43")
        assert nueva.name == "Baddeley_2012_Working_Memory_Theories_p41-43", nueva.name
        assert md.is_file() and md.name == nueva.name + ".md"


def prueba_lo_que_entiende_la_ventana():
    for desde, hasta, esperado in (("5", "12", (5, 12)), ("5", "99", (5, 30)), ("7", "7", (7, 7)),
                                   ("12", "5", None), ("0", "3", None), ("31", "40", None),
                                   ("", "8", None), ("a", "8", None)):
        res = N.leer_rango(desde, hasta, 30)
        assert res == esperado, (desde, hasta, res)


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    for p in pruebas:
        p()
        print("bien ", p.__name__)
    print(f"{len(pruebas)} pruebas bien")
