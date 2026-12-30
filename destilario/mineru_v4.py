# -*- coding: utf-8 -*-
"""Convierte un documento con MinerU 4 y deja los archivos de siempre.

Lo lanzan mineru_motor.py (la app) y convertir.py (la consola y Audiolector) con el
python.exe del entorno de MinerU, en un proceso aparte:

    python mineru_v4.py -p doc.pdf -o salida -b advanced [--sin-figuras]

MinerU 4 no entrega lo mismo que la version 3: mete las figuras dentro del texto en
base64, escribe las negrillas con asteriscos tambien en el .json y no hace el PDF de
diagnostico. Aqui se deja igual que antes, porque de esos archivos viven la Biblioteca,
el verificador, el pulido y Audiolector (2026-12-14):

    salida/<nombre>/<calidad>/<nombre>.md
                              <nombre>_content_list.json   bloques con pagina y recuadro de 0 a 1000;
                                  "saltos" dice donde cambia la pagina dentro de un parrafo
                              <nombre>_layout.pdf          el PDF con los recuadros numerados
                              <nombre>_origin.pdf, _middle.json, _content_list_v2.json
                              images/
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from destilario import cotejo  # noqa: E402

CALIDADES = ("advanced", "standard", "basic")
# Color del recuadro segun lo que el motor creyo que era cada bloque.
COLORES = {"title": (.80, .20, .20), "text": (.15, .40, .80), "list": (.15, .40, .80),
           "table": (.75, .50, .05), "image": (.10, .55, .30), "chart": (.10, .55, .30),
           "equation": (.50, .25, .70)}
SALTO = 0x10FF00                # letras de uso privado que ninguna fuente usa: marcas pasajeras
_RE_SALTO = re.compile("[\U0010ff01-\U0010ff63]")
GRIS = (.50, .50, .50)          # encabezados, pies, numeros de pagina, notas


def preparar_entorno(raiz):
    """Los modelos y la configuracion viven junto al entorno (C:\\Herramientas\\mineru4).

    Con los modelos ya bajados no hace falta internet, y se cierra: asi ningun
    documento depende de la red ni se baja nada a mitad de una conversion."""
    raiz = Path(raiz)
    os.environ.setdefault("MINERU_HOME", str(raiz / "home"))
    os.environ.setdefault("HF_HOME", str(raiz / "hf"))
    # Sin tarjeta grafica elegiria otros modelos (ONNX) que no estan bajados.
    os.environ.setdefault("MINERU_MODEL_SMALL_BACKEND", "torch")
    if (raiz / "modelos").is_dir():
        os.environ.setdefault("MINERU_MODEL_BASE_DIR", str(raiz / "modelos"))
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
    torch = Path(sys.prefix) / "Lib" / "site-packages" / "torch"
    if not os.environ.get("CUDA_PATH") and any((torch / "lib").glob("cudart64_*.dll")):
        os.environ["CUDA_PATH"] = str(torch)


def sin_negrillas(nodo):
    """Quita negrilla y cursiva de los trozos de texto; superindices y lo demas se quedan."""
    if isinstance(nodo, dict):
        if isinstance(nodo.get("styles"), list):
            nodo["styles"] = [e for e in nodo["styles"] if e not in ("bold", "italic")]
        for v in nodo.values():
            sin_negrillas(v)
    elif isinstance(nodo, list):
        for v in nodo:
            sin_negrillas(v)


def textos_sueltos(nodo):
    """Los trozos de texto del documento, para corregirlos en su sitio."""
    if isinstance(nodo, dict):
        if nodo.get("type") == "text" and isinstance(nodo.get("content"), str):
            yield nodo
        for v in nodo.values():
            yield from textos_sueltos(v)
    elif isinstance(nodo, list):
        for v in nodo:
            yield from textos_sueltos(v)


def corregir_lectura(datos, pdf):
    """Une las palabras partidas por el guion de fin de renglon y devuelve las
    iniciales perdidas, con lo que diga el propio documento (ver cotejo.py)."""
    palabras = cotejo.vocabulario(t["content"] for t in textos_sueltos(datos))
    for i, pagina in enumerate(datos.get("pages") or []):
        for t in textos_sueltos(pagina):
            t["content"] = cotejo.con_iniciales(cotejo.unir_partidas(t["content"], palabras),
                                                pagina.get("page_idx", i) + 1, pdf)


def por_contenido(nodo, imagenes):
    """Nombra cada figura por su contenido, como hacia la version 3.

    La 4 las nombra por el lugar ("page_0_image_2.jpg"), y en un libro convertido por
    partes la primera figura de cada parte pisaria a la de las demas."""
    nombres = {ruta: f"images/{hashlib.sha256(dato).hexdigest()}{Path(ruta).suffix}"
               for ruta, dato in imagenes.items()}

    def cambiar(x):
        if isinstance(x, dict):
            return {k: cambiar(v) for k, v in x.items()}
        if isinstance(x, list):
            return [cambiar(v) for v in x]
        if isinstance(x, str):
            if x in nombres:
                return nombres[x]
            if "<img" in x:             # figuras dentro de una tabla
                for viejo, nuevo in nombres.items():
                    x = x.replace(f'"{viejo}"', f'"{nuevo}"')
        return x
    return cambiar(nodo), {nombres[r]: d for r, d in imagenes.items()}


def parrafos_enteros(middle):
    """Copia del documento con cada parrafo partido por un salto de pagina o de columna
    completo en su primer pedazo, como lo daba la version 3.

    La 4 solo los une en el .md. En el .json quedaban en dos, y una cita que cruza de
    pagina no la encontrarian ni la Biblioteca ni el verificador. Las listas de
    referencias si se dejan por pagina: asi cada una conserva la suya.

    Donde cambia la pagina queda una marca invisible, que anotar_saltos convierte en
    la posicion exacta: sin eso, todo el parrafo pareceria de la primera pagina."""
    from docvortex.content.inline import inline_plain_text, join_inline_spans, slice_inline_spans
    from docvortex.schema import TextSpan
    copia = middle.model_copy(deep=True)
    previo = None                       # el bloque de texto, o el ultimo punto de una lista
    nacio = llega = 0                   # pagina en que empezo previo y hasta la que va
    for pagina in copia.pages:
        quedan = []
        for b in pagina.blocks:
            tipo = str(getattr(b.type, "value", b.type))
            if tipo == "text":
                if b.continues_prev and previo is not None and not (getattr(b, "anchor", "") or "").strip():
                    junto = join_inline_spans([previo.content, b.content])
                    if pagina.page_idx > llega:
                        llega = pagina.page_idx
                        # El pedazo nuevo quedo al final: se cuenta desde alla.
                        corte = len(inline_plain_text(junto)) - len(inline_plain_text(b.content).strip())
                        marca = chr(SALTO + min(llega - nacio, 99))
                        junto = [*slice_inline_spans(junto, 0, corte), TextSpan(type="text", content=marca),
                                 *slice_inline_spans(junto, corte)]
                    previo.content = junto
                    continue
                previo, nacio, llega = b, pagina.page_idx, pagina.page_idx
            elif tipo == "list":
                ultimo = b.content[-1] if b.content else None
                es_texto = ultimo is not None and str(getattr(ultimo.type, "value", ultimo.type)) == "text"
                previo, nacio, llega = (ultimo if es_texto else None), pagina.page_idx, pagina.page_idx
            quedan.append(b)
        pagina.blocks = quedan
    return copia


def anotar_saltos(bloques):
    """Quita las marcas de parrafos_enteros y deja en cada bloque de texto o lista
    "saltos": [[cual, posicion, paginas de mas]]. cual es 0 para "text" y n para el punto
    n de "list_items". Va aunque este vacio: dice que la pagina de ese bloque es exacta.

    Una palabra partida entre las dos paginas se cuenta en la que empieza."""
    for b in bloques:
        if b.get("type") not in ("text", "list"):
            continue
        saltos = []

        def sin_marcas(t, cual):
            while isinstance(t, str) and (m := _RE_SALTO.search(t)):
                t = t[:m.start()] + t[m.end():]
                pos = cotejo.inicio_de_palabra(t, m.start())
                if pos is not None:
                    saltos.append([cual, pos, ord(m.group()) - SALTO])
            return t
        if "text" in b:
            b["text"] = sin_marcas(b["text"], 0)
        if isinstance(b.get("list_items"), list):
            b["list_items"] = [sin_marcas(t, n) for n, t in enumerate(b["list_items"], 1)]
        b["saltos"] = saltos
    return bloques


def pintar(pdf, bloques, destino):
    """El PDF de diagnostico: cada bloque con su recuadro y su orden de lectura."""
    from io import BytesIO
    from pypdf import PdfReader, PdfWriter
    from reportlab.pdfgen import canvas
    por_pagina = {}
    for b in bloques:
        por_pagina.setdefault(b.get("page_idx", 0), []).append(b)
    w = PdfWriter(clone_from=PdfReader(str(pdf)))
    for i, pagina in enumerate(w.pages):
        if not por_pagina.get(i):
            continue
        if pagina.rotation:
            pagina.transfer_rotation_to_content()
        caja = pagina.cropbox
        x0, y0, ancho, alto = float(caja.left), float(caja.bottom), float(caja.width), float(caja.height)
        memoria = BytesIO()
        c = canvas.Canvas(memoria, pagesize=(x0 + ancho, y0 + alto))
        orden = 0
        for b in por_pagina[i]:
            bb = b.get("bbox")
            if not bb or len(bb) != 4:
                continue
            color = COLORES["title"] if b.get("text_level") else COLORES.get(b.get("type"), GRIS)
            izq, der = x0 + bb[0] / 1000 * ancho, x0 + bb[2] / 1000 * ancho
            arriba, abajo = y0 + alto - bb[1] / 1000 * alto, y0 + alto - bb[3] / 1000 * alto
            c.setStrokeColorRGB(*color)
            c.setFillColorRGB(*color, alpha=.10)
            c.rect(izq, abajo, der - izq, arriba - abajo, stroke=1, fill=1)
            if color is not GRIS:
                orden += 1
                c.setFillColorRGB(*color, alpha=1)
                c.setFont("Helvetica-Bold", 8)
                c.drawString(der + 2, arriba - 7, str(orden))
        c.showPage()
        c.save()
        pagina.merge_page(PdfReader(memoria).pages[0])
    with open(destino, "wb") as f:
        w.write(f)


def convertir(origen, salida, calidad, figuras=True):
    from docvortex.export import materialize_middle
    from mineru.parser import ParseResult, parse
    from mineru.render import RenderFormat, render
    origen = Path(origen)
    r = parse(origen, tier=calidad, image_analysis=figuras)
    # Primero las figuras a archivos: ParseResult.to_dict() las deja por fuera en los PDF.
    middle, imagenes = materialize_middle(r.middle_json)
    datos = middle.to_dict()
    sin_negrillas(datos)
    corregir_lectura(datos, cotejo.Pdf(origen if origen.suffix.lower() == ".pdf" else None))
    datos, imagenes = por_contenido(datos, imagenes)
    limpio = ParseResult.from_dict(datos)
    middle = limpio.middle_json
    sueltos = render(middle, RenderFormat.CONTENT_LIST)         # con el recuadro de cada pedazo
    bloques = anotar_saltos(render(parrafos_enteros(middle), RenderFormat.CONTENT_LIST))
    texto = limpio.markdown()
    if not texto.strip() and not bloques:
        raise RuntimeError("el motor no encontro nada en el documento")

    carpeta = Path(salida) / origen.stem / calidad
    carpeta.mkdir(parents=True, exist_ok=True)
    for ruta, contenido in imagenes.items():
        destino = carpeta / ruta
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(contenido)

    def guardar(sufijo, dato):
        (carpeta / f"{origen.stem}{sufijo}.json").write_text(
            json.dumps(dato, ensure_ascii=False, indent=4), encoding="utf-8")
    guardar("_content_list", bloques)
    guardar("_content_list_v2", render(middle, RenderFormat.CONTENT_LIST_V2))
    guardar("_middle", limpio.to_dict())
    if origen.suffix.lower() == ".pdf":
        shutil.copy2(origen, carpeta / f"{origen.stem}_origin.pdf")
        try:
            pintar(origen, sueltos, carpeta / f"{origen.stem}_layout.pdf")
        except Exception as e:          # es un extra: no tumba una conversion buena
            print(f"sin PDF de diagnostico: {e}", flush=True)
    # El .md va de ultimo: si existe, es que todo lo demas quedo escrito.
    (carpeta / f"{origen.stem}.md").write_text(texto, encoding="utf-8")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("-p", required=True)
    p.add_argument("-o", required=True)
    p.add_argument("-b", default="advanced", choices=CALIDADES)
    p.add_argument("--sin-figuras", action="store_true")
    a = p.parse_args()
    preparar_entorno(Path(sys.prefix).parent)
    try:
        convertir(a.p, a.o, a.b, not a.sin_figuras)
    except Exception as e:
        import traceback
        traceback.print_exc()
        # La app busca esta forma para decir la causa y reconocer la falta de memoria.
        print(json.dumps({"error": f"{type(e).__name__}: {e}".replace('"', "'")[:600]}, ensure_ascii=False),
              flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
