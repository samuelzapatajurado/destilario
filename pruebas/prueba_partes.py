# -*- coding: utf-8 -*-
"""Prueba de la conversion por partes del motor de la app (mineru_motor.py).

Sin GPU y en segundos: el MinerU de verdad se reemplaza por uno de mentira que
se queda sin memoria si le dan mas paginas de las que caben en cada calidad.
Revisa que un libro se parta en tramos, que un tramo que no cabe se parta en
dos con la MISMA calidad, que eligiendo "Maxima calidad" nunca se baje a otra,
que en automatico se baje solo cuando ni 10 paginas caben, y que lo unido tenga
todas las paginas del libro en orden.

    C:\\Herramientas\\mineru4\\.venv\\Scripts\\python.exe pruebas\\prueba_partes.py
"""
import json
import queue
import sys
import tempfile
import threading
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
from destilario import motor, partes  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="mnru_prueba_partes_"))
motor._hay_cuda = lambda: True


def pdf_de(paginas, nombre):
    from pypdf import PdfWriter
    w = PdfWriter()
    for _ in range(paginas):
        w.add_blank_page(width=595, height=842)
    ruta = TMP / nombre
    with open(ruta, "wb") as f:
        w.write(f)
    return ruta


def conversor(backend, caben):
    """Un Conversor con el MinerU de mentira: caben = {motor: paginas que caben}."""
    c = motor.Conversor([], TMP / f"salida_{len(list(TMP.iterdir()))}", backend, queue.Queue(), threading.Event())
    c.pedidos = []

    def correr(origen, salida, b):
        c._ultimo_fallo = ""
        n = partes.contar_paginas(origen)
        c.pedidos.append((b, n))
        if n > caben.get(b, 0):
            c._ultimo_fallo = "MemoryError | Error: 1 task(s) failed"
            return False
        raiz = Path(salida) / "d" / "advanced"
        (raiz / "images").mkdir(parents=True)
        (raiz / "images" / f"{b}_{n}_{len(c.pedidos)}.jpg").write_bytes(b"x")
        (raiz / "d_content_list.json").write_text(
            json.dumps([{"type": "text", "text": f"pagina {i + 1}", "page_idx": i} for i in range(n)]), encoding="utf-8")
        (raiz / "d.md").write_text(f"{n} paginas con {b}\n", encoding="utf-8")
        (raiz / "d_middle.json").write_text("{}", encoding="utf-8")
        return True

    c.correr_mineru = correr
    return c


def paginas_de(res):
    lista = next(Path(res["carpeta"]).glob("*_content_list.json"))
    return [b["page_idx"] for b in json.loads(lista.read_text(encoding="utf-8"))]


def prueba_libro_con_maxima():
    """100 paginas con "Maxima calidad", que solo admite 25: tramos de 40 que se
    parten en 20; todo con advanced; las 100 paginas en orden."""
    c = conversor("advanced", {"advanced": 25, "basic": 999})
    res = c.convertir_uno(pdf_de(100, "libro.pdf"))
    assert res and res["backend"] == "advanced", res
    assert {b for b, _ in c.pedidos} == {"advanced"}, c.pedidos
    assert paginas_de(res) == list(range(100))
    assert (Path(res["carpeta"]) / "libro.md").is_file() and len(list((Path(res["carpeta"]) / "images").iterdir())) == 5   # 20+20, 20+20 y 20


def prueba_maxima_no_baja():
    """Si ni 10 paginas caben con la maxima, falla: no se pasa a otra calidad."""
    c = conversor("advanced", {"advanced": 5, "basic": 999})
    assert c.convertir_uno(pdf_de(100, "libro2.pdf")) is None
    assert {b for b, _ in c.pedidos} == {"advanced"} and min(n for _, n in c.pedidos) == 10, c.pedidos


def prueba_automatico_parte_antes_de_bajar():
    """En automatico se parte primero con la maxima; solo si ni 10 paginas caben se baja."""
    c = conversor(None, {"advanced": 25, "standard": 999, "basic": 999})
    res = c.convertir_uno(pdf_de(100, "libro3.pdf"))
    assert res["backend"] == "advanced" and "standard" not in {b for b, _ in c.pedidos}
    c = conversor(None, {"advanced": 5, "standard": 999, "basic": 999})
    res = c.convertir_uno(pdf_de(100, "libro4.pdf"))
    assert res["backend"] == "standard" and paginas_de(res) == list(range(100)), res


def prueba_corto_de_una_vez():
    """Un PDF corto va de una vez y se guarda como siempre (con su nombre, sin auxiliares)."""
    c = conversor("advanced", {"advanced": 25})
    res = c.convertir_uno(pdf_de(20, "articulo.pdf"))
    assert len(c.pedidos) == 1 and paginas_de(res) == list(range(20))
    nombres = sorted(x.name for x in Path(res["carpeta"]).iterdir())
    assert nombres == ["articulo.md", "articulo_content_list.json", "images"], nombres


def prueba_sufijos_sin_mutar_global():
    """Pasar sufijos_utiles a Conversor no muta motor.SUFIJOS_UTILES."""
    antes = set(motor.SUFIJOS_UTILES)
    c = motor.Conversor([], TMP / "salida_suf", "advanced", queue.Queue(), threading.Event(),
                        sufijos_utiles={"", "_middle"})
    assert motor.SUFIJOS_UTILES == antes
    assert motor.vale_la_pena(Path("d_middle.json"), c.sufijos_utiles) is True
    assert motor.vale_la_pena(Path("d_layout.pdf"), c.sufijos_utiles) is False
    assert motor.vale_la_pena(Path("d_layout.pdf")) is True


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    for p in pruebas:
        p()
        print("bien ", p.__name__)
    print(f"{len(pruebas)} pruebas bien")
