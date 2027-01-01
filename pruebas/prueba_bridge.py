# -*- coding: utf-8 -*-
"""Pruebas unitarias de DestilarioBridge y CandadoInstanciaUnica (sin abrir ventana).

    C:\\Herramientas\\mineru4\\.venv\\Scripts\\python.exe pruebas\\prueba_bridge.py
"""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import time

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from destilario.ui_web.bridge import DestilarioBridge, _img_data_url  # noqa: E402
from destilario.ui_web.instancia_unica import CandadoInstanciaUnica  # noqa: E402


def crear_doc_convertido(raiz: Path, nombre: str, texto: str, encabezado: str = "") -> Path:
    c = raiz / nombre
    (c / "images").mkdir(parents=True, exist_ok=True)
    (c / "images" / "fig1.png").write_bytes(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
    )
    bloques = [
        {"type": "page_number", "text": "19", "page_idx": 0},
        {"type": "text", "text": texto, "page_idx": 0},
        {"type": "image", "img_path": "images/fig1.png", "image_caption": ["Figura 1."], "page_idx": 0},
    ]
    (c / f"{nombre}_content_list.json").write_text(json.dumps(bloques, ensure_ascii=False), encoding="utf-8")
    (c / f"{nombre}.md").write_text(encabezado + f"# {nombre}\n\n{texto}\n", encoding="utf-8")
    return c


def _esperar(pred, timeout=5.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if pred():
            return True
        time.sleep(0.03)
    return False


def crear_bridge(tmp: Path) -> DestilarioBridge:
    return DestilarioBridge(
        config_path=tmp / "config.json",
        historial_path=tmp / "historial.json",
        indice_path=tmp / "biblioteca.db",
        comprobar_al_iniciar=False,
        incluir_audiolector=False,
    )


def prueba_falta_webview2(tmp):
    """Sin WebView2 la app lo dice y no abre una ventana en blanco."""
    from destilario.ui_web import app

    assert app._hay_webview2() is True
    clave, mostrar, dichos = app.CLAVE_WEBVIEW2, app._mostrar_error_arranque, []
    app.CLAVE_WEBVIEW2 = r"Microsoft\EdgeUpdate\Clients\{no-existe}"
    app._mostrar_error_arranque = dichos.append
    try:
        app.lanzar_web(instancia_unica=False, comprobar_motor=False)
    finally:
        app.CLAVE_WEBVIEW2, app._mostrar_error_arranque = clave, mostrar
    assert len(dichos) == 1 and "WebView2" in dichos[0] and "instalar.bat" in dichos[0], dichos


def prueba_la_ventana_cabe_en_la_pantalla(tmp):
    """Nunca se sale de la zona libre, tampoco en un portátil pequeño."""
    from destilario.ui_web import app

    for area in [(0, 0, 1920, 1032), (0, 0, 1366, 728), (0, 0, 1024, 720),
                 (0, 0, 910, 485), (60, 40, 1366, 768), app._zona_libre()]:
        m = app._medidas_ventana(area)
        assert area[0] <= m["x"] and m["x"] + m["width"] <= area[2], (area, m)
        assert area[1] <= m["y"] and m["y"] + m["height"] <= area[3], (area, m)
    assert app._medidas_ventana((0, 0, 1920, 1032)) == {
        "width": 1120, "height": 740, "x": 400, "y": 146}


def prueba_estado_inicial_y_ajustes(tmp):
    b = crear_bridge(tmp)
    snap = b.estado_inicial()
    assert snap["app"]["nombre"] == "Destilario"
    assert snap["app"]["licencia"] == "Apache 2.0"
    assert "MinerU" in snap["app"]["credito_motor"]
    assert "Destilario" in snap["app"]["cita_apa"]

    temas = []
    b._on_theme_change = lambda t: temas.append(t)
    r = b.ajustes_guardar({"tema": "oscuro", "calidad": "maxima", "doi_internet": False})
    assert r["ok"] and r["tema_efectivo"] == "oscuro" and temas == ["oscuro"]
    assert b.calidad == "maxima"
    assert (tmp / "config.json").is_file()


def prueba_cola_y_rangos(tmp):
    from pypdf import PdfWriter
    b = crear_bridge(tmp)
    pdf = tmp / "libro.pdf"
    w = PdfWriter()
    for _ in range(15):
        w.add_blank_page(400, 600)
    with open(pdf, "wb") as f:
        w.write(f)
    txt = tmp / "raro.xyz"
    txt.write_text("x", encoding="utf-8")

    r = b.agregar_rutas([str(pdf), str(txt), str(pdf)])
    assert r["ok"] and r["nuevos"] == 1
    assert "formato no compatible" in r["nota"] and "ya estaba" in r["nota"]
    doc_id = r["docs"][0]["id"]

    c = b.contar_paginas_doc(doc_id)
    assert c["n_paginas"] == 15
    rg = b.fijar_rango(doc_id, "tramo", "3", "9")
    assert rg["doc"]["rango"] == [3, 9]
    rg_mal = b.fijar_rango(doc_id, "tramo", "10", "3")
    assert rg_mal["doc"]["rango"] is None

    b.quitar_doc(doc_id)
    assert b.docs == [] and b.fase == "vacia"


def prueba_lectura_y_seguridad_imagenes(tmp):
    b = crear_bridge(tmp)
    carp = crear_doc_convertido(tmp / "conv", "Doc1", "Contenido de prueba.")
    secreto = tmp / "secreto.png"
    secreto.write_bytes(b"NO_LEER")
    assert _img_data_url(carp, "../secreto.png") is None, "debe bloquear path traversal"
    assert _img_data_url(carp, "images/fig1.png").startswith("data:image/png;base64,")

    lec = b.obtener_lectura(str(carp))
    assert lec["ok"] and lec["total_paginas"] == 1
    assert any(x.get("img_url", "").startswith("data:image/png") for x in lec["bloques"])


def prueba_biblioteca_v2_y_carpetas(tmp):
    b = crear_bridge(tmp)
    carp_a = tmp / "A"
    carp_b = tmp / "B"
    crear_doc_convertido(carp_a, "Han_2022_-_La_sociedad_paliativa", "El dolor tiene sentido social.")
    crear_doc_convertido(carp_b, "Guion_Sin_Autor", "La memoria de trabajo integra información.")

    b.ajustes_guardar({"destino": str(carp_a)})
    b.biblioteca_agregar_carpeta_ruta(str(carp_b))
    assert _esperar(lambda: not b.b_ocupada)

    cat = b.biblioteca_listar_docs(solo_faltantes=True)
    assert cat["resumen"]["docs"] == 2 and cat["resumen"]["sin_datos"] == 1, cat
    assert cat["docs"][0]["titulo"] == "Guion_Sin_Autor"

    b.biblioteca_completar(cat["docs"][0]["json"], "Baddeley, A.", "2012")
    busq = b.biblioteca_buscar("memoria de trabajo")
    assert busq["total_parrafos"] == 1
    assert "(Baddeley, 2012, p. 19)" in busq["resultados"][0]["cita"]

    b.biblioteca_quitar_carpeta(str(carp_b))
    assert _esperar(lambda: not b.b_ocupada)
    assert all(str(carp_b) != c["ruta"] for c in b.biblioteca_carpetas())


def prueba_verificar_v2_y_revisar_de_nuevo(tmp):
    b = crear_bridge(tmp)
    conv = tmp / "conv"
    c = crear_doc_convertido(conv, "Sin_Autor_Obra", "La sociedad premoderna tiene una relación muy íntima con el dolor.")
    b.ajustes_guardar({"destino": str(conv)})
    escrito = tmp / "borrador.md"
    escrito.write_text(
        "Se afirma que “tiene una relación muy íntima con el dolor” (Han, 2022, p. 19).\n",
        encoding="utf-8",
    )
    b.verificar_ruta(str(escrito))
    assert _esperar(lambda: not b.v_ocupada)
    s1 = b._serializar_verificar(b.v_res)
    assert s1["textuales"][0]["puede_completar"] is True

    # Completar autor y año y volver a revisar
    b.biblioteca_completar(str(c / "Sin_Autor_Obra_content_list.json"), "Han, B.", "2022")
    b.verificar_revisar_de_nuevo()
    assert _esperar(lambda: not b.v_ocupada)
    s2 = b._serializar_verificar(b.v_res)
    assert s2["textuales"][0]["estado"] == "ok"

    inf = b.verificar_obtener_informe()
    assert inf["ok"] and "borrador.md" in inf["markdown"] and "Coinciden" in inf["markdown"]


def prueba_historial_bridge(tmp):
    b = crear_bridge(tmp)
    dest = tmp / "dest"
    crear_doc_convertido(dest, "Obra_A", "Texto.", '---\ntitulo: "Obra A"\nmotor: "MinerU 4.4.6"\n---\n')
    b.ajustes_guardar({"destino": str(dest)})
    r = b.historial_buscar_anteriores()
    assert r["agregados"] == 1
    lst = b.historial_listar("obra")
    assert lst["total"] == 1 and lst["grupos"][0]["items"][0]["titulo"] == "Obra A"
    b.historial_vaciar()
    assert b.historial_listar()["total"] == 0


def prueba_instancia_unica(tmp):
    nombre = f"Local\\Destilario_Test_{int(time.time() * 1000)}"
    c1 = CandadoInstanciaUnica(nombre)
    c2 = CandadoInstanciaUnica(nombre)
    try:
        assert c1.adquirir() is True
        assert c2.adquirir() is False
    finally:
        c2.liberar()
        c1.liberar()
    c3 = CandadoInstanciaUnica(nombre)
    try:
        assert c3.adquirir() is True
    finally:
        c3.liberar()


def main():
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    mal = 0
    for p in pruebas:
        tmp = Path(tempfile.mkdtemp(prefix="dest_br_"))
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
