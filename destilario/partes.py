# -*- coding: utf-8 -*-
"""Convertir un PDF largo por partes y unir el resultado.

Los backends de calidad de MinerU (hybrid y vlm) procesan el documento entero de
una vez: con un libro (459 paginas, 2026-10-18) se quedan sin memoria del PC, y
pipeline sin memoria de la tarjeta (8 GB). Partido en tramos de PAGINAS paginas,
cada tramo cabe. Despues se une todo como si fuera una sola conversion:

    <nombre>.md                 los .md de las partes, uno tras otro
    <nombre>_content_list.json  los bloques de todas, con page_idx del libro
    <nombre>_layout.pdf         los layout.pdf de las partes, en orden
    images/                     las figuras de todas (nombres por contenido, no chocan)

Lo usan Audiolector (audiolector.py) y la app de MinerU (mineru_motor.py). Para
partir y unir PDF sirve PyMuPDF, pypdf o pypdfium2: el que haya en el entorno.
"""
import json
import shutil
from pathlib import Path

UMBRAL = 80         # desde cuantas paginas un PDF se convierte por partes
PAGINAS = 40        # paginas por parte


def contar_paginas(pdf):
    """Paginas de un PDF, o 0 si no se pudo abrir."""
    try:
        import pymupdf
        with pymupdf.open(str(pdf)) as d:
            return len(d)
    except ImportError:
        pass
    except Exception:
        return 0
    try:
        from pypdf import PdfReader
        return len(PdfReader(str(pdf)).pages)
    except ImportError:
        pass
    except Exception:
        return 0
    try:
        import pypdfium2
        d = pypdfium2.PdfDocument(str(pdf))
        try:
            return len(d)
        finally:
            d.close()
    except Exception:
        return 0


def tramos(total, paginas=PAGINAS):
    """[(desde, hasta)] en paginas desde 0, hasta excluida. La ultima parte no
    queda de menos de un cuarto: se suma a la anterior."""
    cortes = list(range(0, total, paginas))
    salida = [(a, min(a + paginas, total)) for a in cortes]
    if len(salida) > 1 and salida[-1][1] - salida[-1][0] < paginas // 4:
        ultimo = salida.pop()
        salida[-1] = (salida[-1][0], ultimo[1])
    return salida


def extraer(pdf, desde, hasta, ruta):
    """Escribe las paginas [desde, hasta) del PDF en ruta (desde 0, hasta excluida)."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    try:
        import pymupdf
        with pymupdf.open(str(pdf)) as d, pymupdf.open() as parte:
            parte.insert_pdf(d, from_page=desde, to_page=hasta - 1)
            parte.save(str(ruta), garbage=3, deflate=True)
        return ruta
    except ImportError:
        pass
    try:
        from pypdf import PdfReader, PdfWriter
        lector, w = PdfReader(str(pdf)), PdfWriter()
        for i in range(desde, hasta):
            w.add_page(lector.pages[i])
        with open(ruta, "wb") as f:
            w.write(f)
        return ruta
    except ImportError:
        pass
    import pypdfium2
    d, parte = pypdfium2.PdfDocument(str(pdf)), pypdfium2.PdfDocument.new()
    try:
        parte.import_pages(d, list(range(desde, hasta)))
        parte.save(str(ruta))
    finally:
        parte.close()
        d.close()
    return ruta


def partir(pdf, carpeta, paginas=PAGINAS):
    """Escribe cada tramo como su propio PDF en carpeta: [(ruta, desde, hasta)]."""
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    total = contar_paginas(pdf)
    salida = []
    try:
        import pymupdf
        with pymupdf.open(str(pdf)) as d:
            for k, (a, b) in enumerate(tramos(total, paginas), 1):
                ruta = carpeta / f"p{k:02d}.pdf"
                with pymupdf.open() as parte:
                    parte.insert_pdf(d, from_page=a, to_page=b - 1)
                    parte.save(str(ruta), garbage=3, deflate=True)
                salida.append((ruta, a, b))
        return salida
    except ImportError:
        pass
    try:
        from pypdf import PdfReader, PdfWriter
        lector = PdfReader(str(pdf))
        for k, (a, b) in enumerate(tramos(total, paginas), 1):
            ruta = carpeta / f"p{k:02d}.pdf"
            w = PdfWriter()
            for i in range(a, b):
                w.add_page(lector.pages[i])
            with open(ruta, "wb") as f:
                w.write(f)
            salida.append((ruta, a, b))
        return salida
    except ImportError:
        pass
    import pypdfium2
    d = pypdfium2.PdfDocument(str(pdf))
    try:
        for k, (a, b) in enumerate(tramos(total, paginas), 1):
            ruta = carpeta / f"p{k:02d}.pdf"
            parte = pypdfium2.PdfDocument.new()
            parte.import_pages(d, list(range(a, b)))
            parte.save(str(ruta))
            parte.close()
            salida.append((ruta, a, b))
    finally:
        d.close()
    return salida


def _unir_pdf(rutas, destino):
    rutas = [r for r in rutas if r and Path(r).is_file()]
    if not rutas:
        return
    try:
        import pymupdf
        with pymupdf.open() as todo:
            for r in rutas:
                with pymupdf.open(str(r)) as d:
                    todo.insert_pdf(d)
            todo.save(str(destino), garbage=3, deflate=True)
        return
    except ImportError:
        pass
    try:
        from pypdf import PdfWriter
        w = PdfWriter()
        for r in rutas:
            w.append(str(r))
        with open(destino, "wb") as f:
            w.write(f)
        return
    except ImportError:
        pass
    import pypdfium2
    todo = pypdfium2.PdfDocument.new()
    for r in rutas:
        d = pypdfium2.PdfDocument(str(r))
        todo.import_pages(d)
        d.close()
    todo.save(str(destino))
    todo.close()


def _archivos(carpeta):
    """(.md, _content_list.json, _layout.pdf) de una conversion ya guardada."""
    carpeta = Path(carpeta)
    lista = next(iter(sorted(carpeta.glob("*_content_list.json"))), None)
    if lista is None:
        return None, None, None
    base = lista.name[:-len("_content_list.json")]
    md = carpeta / (base + ".md")
    layout = carpeta / (base + "_layout.pdf")
    return (md if md.is_file() else None), lista, (layout if layout.is_file() else None)


def unir(partes, destino, nombre):
    """Une las conversiones de las partes en destino/<nombre>.*.

    partes es [(carpeta de la conversion de esa parte, primera pagina en el libro)]
    en orden. Devuelve la ruta del .md unido.
    """
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    (destino / "images").mkdir(exist_ok=True)
    bloques, textos, layouts = [], [], []
    for carpeta, desde in partes:
        md, lista, layout = _archivos(carpeta)
        if lista is None:
            raise ValueError(f"A la parte {Path(carpeta).name} le falta el content_list.json")
        for b in json.loads(lista.read_text(encoding="utf-8")):
            if isinstance(b, dict) and isinstance(b.get("page_idx"), int):
                b["page_idx"] += desde
            bloques.append(b)
        if md:
            textos.append(md.read_text(encoding="utf-8").strip())
        layouts.append(layout)
        imagenes = Path(carpeta) / "images"
        if imagenes.is_dir():
            for img in imagenes.iterdir():
                if img.is_file() and not (destino / "images" / img.name).exists():
                    shutil.copy2(img, destino / "images" / img.name)
    (destino / f"{nombre}_content_list.json").write_text(json.dumps(bloques, ensure_ascii=False, indent=4),
                                                        encoding="utf-8")
    md_final = destino / f"{nombre}.md"
    md_final.write_text("\n\n".join(t for t in textos if t) + "\n", encoding="utf-8")
    _unir_pdf(layouts, destino / f"{nombre}_layout.pdf")
    if not any((destino / "images").iterdir()):
        (destino / "images").rmdir()
    return md_final
