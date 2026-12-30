# -*- coding: utf-8 -*-
"""Prueba del adaptador de MinerU 4 (mineru_v4.py), sin GPU ni modelos.

    C:\\Herramientas\\mineru4\\.venv\\Scripts\\python.exe pruebas/prueba_v4.py
"""
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from destilario import mineru_v4 as V  # noqa: E402


def documento(paginas):
    from mineru.parser import ParseResult
    return ParseResult.from_dict({
        "schema": "docvortex.middle", "schema_version": "2.0", "is_full_document": True,
        "metadata": {"file_suffix": "pdf", "producer": {"name": "mineru", "version": "4.4.6"}},
        "pages": [{"page_idx": i, "blocks": [{**x, "index": k} for k, x in enumerate(b)]}
                  for i, b in enumerate(paginas)]}).middle_json


def texto(contenido, sigue=False, **mas):
    b = {"type": "text", "index": 0, "bbox": [.1, .1, .9, .2],
         "content": [{"type": "text", "content": contenido}], **mas}
    if sigue:
        b["continues_prev"] = True
    return b


def prueba_parrafo_que_cruza_de_pagina():
    from mineru.render import RenderFormat, render
    m = documento([[texto("Los otros a menudo dicen")], [texto("tonterias, y es cierto.", True), texto("Otro.")]])
    c = V.anotar_saltos(render(V.parrafos_enteros(m), RenderFormat.CONTENT_LIST))
    assert [(b["text"], b["page_idx"]) for b in c] == [
        ("Los otros a menudo dicen tonterias, y es cierto.", 0), ("Otro.", 1)], c
    assert len(render(m, RenderFormat.CONTENT_LIST)) == 3, "el original no se toca"
    assert [b["saltos"] for b in c] == [[[0, len("Los otros a menudo dicen "), 1]], []], c


def saltos(paginas):
    from mineru.render import RenderFormat, render
    c = V.anotar_saltos(render(V.parrafos_enteros(documento(paginas)), RenderFormat.CONTENT_LIST))
    assert not V._RE_SALTO.search(str(c))
    return c


def prueba_saltos_de_pagina():
    """Tres paginas, una palabra partida, y una columna, que no es cambio de pagina."""
    c = saltos([[texto("Empieza en una colum-"), texto("na y sigue aqu\u00ed con la conduc-", True)],
                [texto("tual, que ocupa toda la hoja", True)], [texto("hasta la tercera.", True)]])
    t = "Empieza en una columna y sigue aqu\u00ed con la conductual, que ocupa toda la hoja hasta la tercera."
    assert len(c) == 1 and c[0]["text"] == t, c
    assert [(t[pos:pos + 5], mas) for _, pos, mas in c[0]["saltos"]] == [("que o", 1), ("hasta", 2)], c


def prueba_salto_en_una_lista():
    lista = {"type": "list", "index": 0, "bbox": [.1, .1, .9, .2], "content": [texto("Uno."), texto("Dos que sigue")]}
    c = saltos([[lista], [texto("en la otra hoja.", True)]])
    assert c[0]["list_items"][1].endswith("Dos que sigue en la otra hoja."), c
    n, pos, mas = c[0]["saltos"][0]
    assert (n, mas, c[0]["list_items"][1][pos:]) == (2, 1, "en la otra hoja."), c


def prueba_corrige_la_lectura():
    from destilario import cotejo
    pdf = cotejo.Pdf(None)
    pdf.crudas = ["Amanda Rojas\nun an\u00e1lisis"]
    d = {"pages": [{"page_idx": 0, "blocks": [
        {"type": "text", "content": [{"type": "text", "content": x}]}
        for x in ("manda Rojas", "un an\u00e1- lisis", "el an\u00e1lisis \u2013al menos- no")]}]}
    V.corregir_lectura(d, pdf)
    assert [x["content"] for x in V.textos_sueltos(d)] == \
        ["Amanda Rojas", "un an\u00e1lisis", "el an\u00e1lisis \u2013al menos- no"], d


def prueba_figuras_por_contenido():
    """Dos partes de un libro con la misma 'page_0_image_2.jpg' no se pueden pisar."""
    a, ia = V.por_contenido({"x": ["images/page_0_image_2.jpg"], "t": '<td><img src="images/page_0_image_2.jpg"></td>'},
                            {"images/page_0_image_2.jpg": b"uno"})
    b, ib = V.por_contenido({"x": ["images/page_0_image_2.jpg"]}, {"images/page_0_image_2.jpg": b"dos"})
    assert a["x"][0] in ia and b["x"][0] in ib and a["x"] != b["x"], (a, b)
    assert f'"{a["x"][0]}"' in a["t"] and a["x"][0].startswith("images/") and a["x"][0].endswith(".jpg")


def prueba_sin_negrillas():
    d = {"a": [{"styles": ["bold", "superscript"]}, {"styles": ["italic"]}]}
    V.sin_negrillas(d)
    assert d == {"a": [{"styles": ["superscript"]}, {"styles": []}]}


def prueba_pdf_de_diagnostico():
    from pypdf import PdfReader, PdfWriter
    with tempfile.TemporaryDirectory() as t:
        w = PdfWriter()
        w.add_blank_page(400, 600)
        w.add_blank_page(400, 600).rotate(90)
        w.write(Path(t) / "a.pdf")
        V.pintar(Path(t) / "a.pdf", [{"type": "text", "bbox": [100, 100, 900, 200], "page_idx": i} for i in (0, 1)],
                 Path(t) / "b.pdf")
        r = PdfReader(Path(t) / "b.pdf")
        assert len(r.pages) == 2 and all("1" in p.extract_text() for p in r.pages)


if __name__ == "__main__":
    import importlib.metadata
    pruebas = [(n, f) for n, f in list(globals().items()) if n.startswith("prueba_")]
    for n, f in pruebas:
        f()
        print("bien ", n)
    print(f"{len(pruebas)}/{len(pruebas)} con MinerU {importlib.metadata.version('mineru')}")
