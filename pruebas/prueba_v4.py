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
    c = render(V.parrafos_enteros(m), RenderFormat.CONTENT_LIST)
    assert [(b["text"], b["page_idx"]) for b in c] == [
        ("Los otros a menudo dicen tonterias, y es cierto.", 0), ("Otro.", 1)], c
    assert len(render(m, RenderFormat.CONTENT_LIST)) == 3, "el original no se toca"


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
