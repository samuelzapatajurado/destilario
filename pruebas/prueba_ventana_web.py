# -*- coding: utf-8 -*-
"""Prueba real de la ventana nativa Edge WebView2 de Destilario en un escritorio oculto.

Verifica:
  1. Arranque real en Edge WebView2 sin ventana vacía (3 aperturas consecutivas),
     comprobando que `window.__destilarioListo === true` y el título es "Destilario".
  2. Instancia única real: mientras la ventana tiene el mutex, una segunda llamada
     a `CandadoInstanciaUnica().adquirir()` devuelve False.

No cruza ventanas en la pantalla de Samuel ni toca `%APPDATA%\\Destilario`.

Uso:
    C:\\Herramientas\\mineru4\\.venv\\Scripts\\python.exe pruebas\\prueba_ventana_web.py
"""
import ctypes
from ctypes import wintypes
from pathlib import Path
import shutil
import sys
import tempfile
import threading
import time

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))


def pasar_a_escritorio_oculto():
    user32 = ctypes.windll.user32
    user32.CreateDesktopW.restype = wintypes.HANDLE
    user32.CreateDesktopW.argtypes = [
        wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p,
        wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
    ]
    user32.SetThreadDesktop.argtypes = [wintypes.HANDLE]
    hdesk = user32.CreateDesktopW("DestilarioPruebaWeb", None, None, 0, 0x10000000, None)
    if not hdesk or not user32.SetThreadDesktop(hdesk):
        raise SystemExit(f"No se pudo pasar al escritorio oculto ({ctypes.GetLastError()}).")


def probar_una_apertura(intento: int, tmp: Path) -> None:
    import webview
    from destilario.ui_web.app import ASSETS_DIR
    from destilario.ui_web.bridge import DestilarioBridge
    from destilario.ui_web.instancia_unica import CandadoInstanciaUnica

    mutex = f"Local\\Destilario_WebTest_{int(time.time() * 1000)}_{intento}"
    candado = CandadoInstanciaUnica(mutex)
    assert candado.adquirir() is True

    bridge = DestilarioBridge(
        config_path=tmp / f"cfg_{intento}.json",
        historial_path=tmp / f"hist_{intento}.json",
        indice_path=tmp / f"bib_{intento}.db",
        comprobar_al_iniciar=False,
    )
    resultado = {"listo": False, "titulo": "", "segundo_bloqueado": False}
    url = (ASSETS_DIR / "index.html").resolve().as_uri() + "#tema=claro"
    win = webview.create_window(
        title="Destilario",
        url=url,
        js_api=bridge,
        width=900,
        height=640,
        background_color="#F6F3EC",
    )
    bridge.attach_window(win)

    def vigilar():
        t0 = time.time()
        while time.time() - t0 < 12.0:
            try:
                ok = win.evaluate_js("Boolean(window.__destilarioListo)")
                if ok:
                    resultado["listo"] = True
                    resultado["titulo"] = win.evaluate_js(
                        "document.querySelector('.sidebar-brand-title')?.textContent || ''"
                    )
                    segundo = CandadoInstanciaUnica(mutex)
                    resultado["segundo_bloqueado"] = not segundo.adquirir()
                    segundo.liberar()
                    break
            except Exception:
                pass
            time.sleep(0.1)
        try:
            win.destroy()
        except Exception:
            pass

    def _on_loaded():
        threading.Thread(target=vigilar, daemon=True).start()

    win.events.loaded += _on_loaded
    try:
        webview.start(gui="edgechromium", private_mode=True)
    finally:
        bridge.cerrar_limpio()
        candado.liberar()

    assert resultado["listo"] is True, f"intento {intento}: la ventana abrió vacía"
    assert resultado["titulo"] == "Destilario", resultado
    assert resultado["segundo_bloqueado"] is True, "el candado de instancia única no bloqueó"
    print(f"bien  apertura_webview2_{intento}")


def main():
    pasar_a_escritorio_oculto()
    tmp = Path(tempfile.mkdtemp(prefix="dest_web_"))
    try:
        for i in range(1, 4):
            probar_una_apertura(i, tmp)
        print("3/3 aperturas reales de Edge WebView2 bien")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
