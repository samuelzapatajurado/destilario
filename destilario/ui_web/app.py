# -*- coding: utf-8 -*-
"""Ventana nativa de escritorio de Destilario con Edge WebView2 (pywebview).

Arranca con composición GPU a 60 FPS, tema sincronizado con Windows y candado
de instancia única para que abrir el icono dos veces traiga al frente la ventana
existente en vez de abrir otra.
"""
import ctypes
from ctypes import wintypes
from pathlib import Path
import sys
import traceback
from typing import Optional
import winreg

from destilario import nucleo as N
from destilario.ui_web.bridge import DestilarioBridge
from destilario.ui_web.instancia_unica import (
    CandadoInstanciaUnica,
    enfocar_ventana_existente,
    limpiar_ventana_activa,
    registrar_ventana_activa,
)

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
CLAVE_WEBVIEW2 = r"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"


def _medidas_ventana(area, ancho: int = 1120, alto: int = 740) -> dict:
    """Tamaño y lugar de la ventana: centrada y sin salirse de la zona libre.

    `area` es (izquierda, arriba, derecha, abajo), sin la barra de tareas. En un
    portátil pequeño el tamaño normal dejaba el botón de convertir tapado.
    """
    izq, arr, der, aba = area
    ancho, alto = min(ancho, der - izq), min(alto, aba - arr)
    return {
        "width": ancho, "height": alto,
        "x": izq + (der - izq - ancho) // 2, "y": arr + (aba - arr - alto) // 2,
    }


def _zona_libre():
    """La pantalla principal sin la barra de tareas, en píxeles sin escala."""
    try:
        r = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0):
            escala = (ctypes.windll.user32.GetDpiForSystem() or 96) / 96
            return tuple(int(v / escala) for v in (r.left, r.top, r.right, r.bottom))
    except (AttributeError, OSError):
        pass
    return (0, 0, 1280, 720)


def _confirmar_cierre_trabajando() -> bool:
    titulo = f"¿Cerrar {N.TITULO}?"
    mensaje = (
        "Hay una conversión en curso. Si cierras ahora, se cancelará.\n\n"
        f"¿Cancelar y cerrar {N.TITULO}?"
    )
    if sys.platform == "win32":
        try:
            IDYES = 6
            res = ctypes.windll.user32.MessageBoxW(0, mensaje, titulo, 0x4 | 0x30 | 0x100 | 0x40000)
            return res == IDYES
        except Exception:
            pass
    return True


def _hay_webview2() -> bool:
    """Dice si Windows tiene WebView2, que dibuja la ventana.

    Windows 10 puede no traerlo. Sin él, pywebview abre con el motor de Internet
    Explorer y la ventana queda en blanco, sin decir por qué.
    """
    for raiz, base in (
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node"),
        (winreg.HKEY_LOCAL_MACHINE, "SOFTWARE"),
        (winreg.HKEY_CURRENT_USER, "Software"),
    ):
        try:
            with winreg.OpenKey(raiz, base + "\\" + CLAVE_WEBVIEW2) as clave:
                if winreg.QueryValueEx(clave, "pv")[0] not in ("", "0.0.0.0"):
                    return True
        except OSError:
            continue
    return False


def _mostrar_error_arranque(detalle: str) -> None:
    try:
        N.ERROR_LOG.parent.mkdir(parents=True, exist_ok=True)
        N.ERROR_LOG.write_text(detalle, encoding="utf-8")
    except Exception:
        pass
    if sys.platform == "win32":
        try:
            ctypes.windll.user32.MessageBoxW(
                0,
                f"{N.TITULO} no pudo abrir.\n\n" + detalle[-900:],
                N.TITULO,
                0x10,
            )
        except Exception:
            pass


def _obtener_hwnd(window) -> Optional[int]:
    if sys.platform != "win32" or window is None:
        return None
    try:
        native = getattr(window, "native", None)
        if native is not None and hasattr(native, "Handle"):
            h = int(native.Handle.ToInt64())
            if h:
                return h
    except Exception:
        pass
    try:
        h = ctypes.windll.user32.FindWindowW(None, N.TITULO)
        return int(h) if h else None
    except Exception:
        return None


def _aplicar_barra_titulo(window, oscura: bool) -> None:
    """Sincroniza la barra de título nativa de Windows con el tema claro u oscuro."""
    hwnd = _obtener_hwnd(window)
    if not hwnd:
        return
    try:
        valor = ctypes.c_int(1 if oscura else 0)
        for atributo in (20, 19):
            if (
                ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, atributo, ctypes.byref(valor), ctypes.sizeof(valor)
                )
                == 0
            ):
                break
    except Exception:
        pass


def _aplicar_icono(window) -> None:
    """Aplica el icono de Destilario a la ventana WinForms/Win32 si existe."""
    ico = N.AQUI / "destilario.ico"
    if sys.platform != "win32" or not ico.is_file() or window is None:
        return
    try:
        native = getattr(window, "native", None)
        if native is not None:
            import System.Drawing  # type: ignore

            native.Icon = System.Drawing.Icon(str(ico))
    except Exception:
        pass


def lanzar_web(
    rutas_iniciales: Optional[list[str]] = None,
    debug: bool = False,
    instancia_unica: bool = True,
    comprobar_motor: bool = True,
) -> None:
    """Abre la ventana Edge WebView2 de Destilario (una sola instancia por usuario)."""
    N.preparar_proceso()
    candado: Optional[CandadoInstanciaUnica] = None
    if instancia_unica:
        candado = CandadoInstanciaUnica()
        if not candado.adquirir():
            enfocar_ventana_existente()
            return

    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(N.ID_APP)
        except (AttributeError, OSError):
            pass

    try:
        import webview
    except ImportError as exc:
        if candado is not None:
            candado.liberar()
        _mostrar_error_arranque(
            "Falta el paquete pywebview en el entorno.\n"
            "Ejecuta instalar.bat para instalarlo.\n\n" + str(exc)
        )
        return

    if not _hay_webview2():
        if candado is not None:
            candado.liberar()
        _mostrar_error_arranque(
            "Falta WebView2, la pieza de Microsoft que dibuja la ventana.\n"
            "Ejecuta instalar.bat: la descarga e instala. Lo que ya tienes se conserva."
        )
        return

    cfg = N.cargar_cfg()
    tema_ini = N.tema_efectivo(cfg)
    fondo_ini = "#151412" if tema_ini == "oscuro" else "#F6F3EC"

    ventana_ref: dict[str, object] = {"win": None}

    def al_cambiar_tema(tema_eff: str) -> None:
        _aplicar_barra_titulo(ventana_ref["win"], tema_eff == "oscuro")

    bridge = DestilarioBridge(
        comprobar_al_iniciar=comprobar_motor,
        on_theme_change=al_cambiar_tema,
    )
    if rutas_iniciales:
        bridge.agregar_rutas(rutas_iniciales)

    index_url = (ASSETS_DIR / "index.html").resolve().as_uri() + f"#tema={tema_ini}"
    window = webview.create_window(
        title=N.TITULO,
        url=index_url,
        js_api=bridge,
        **_medidas_ventana(_zona_libre()),
        min_size=(440, 460),
        background_color=fondo_ini,
        text_select=True,
    )
    ventana_ref["win"] = window
    bridge.attach_window(window)

    def _on_closing():
        if bridge.esta_trabajando():
            if not _confirmar_cierre_trabajando():
                return False
        bridge.cerrar_limpio()
        return True

    def _on_loaded():
        hwnd = _obtener_hwnd(window)
        if hwnd:
            registrar_ventana_activa(hwnd)
        _aplicar_icono(window)
        _aplicar_barra_titulo(window, N.tema_efectivo(bridge.cfg) == "oscuro")
        try:
            def _handle_drop(e):
                files = e.get("dataTransfer", {}).get("files", []) if isinstance(e, dict) else []
                rutas: list[str] = []
                for item in files:
                    ruta = item.get("pywebviewFullPath") if isinstance(item, dict) else None
                    if ruta:
                        rutas.append(ruta)
                if rutas:
                    pestana = "convertir"
                    try:
                        p = window.evaluate_js("window.__destilarioPestana || 'convertir'")
                        if isinstance(p, str) and p:
                            pestana = p
                    except Exception:
                        pass
                    bridge.soltar_rutas(rutas, pestana)

            window.dom.document.events.drop += _handle_drop
        except Exception:
            pass

    window.events.closing += _on_closing
    window.events.loaded += _on_loaded

    try:
        storage_dir = N.DATOS_LOCALES / "webview2"
        storage_dir.mkdir(parents=True, exist_ok=True)
        webview.start(
            gui="edgechromium",
            debug=debug,
            private_mode=False,
            storage_path=str(storage_dir),
        )
    except Exception:
        _mostrar_error_arranque(traceback.format_exc())
    finally:
        limpiar_ventana_activa()
        if candado is not None:
            candado.liberar()


def main(argv: Optional[list[str]] = None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    debug = "--debug" in args
    rutas = [a for a in args if not a.startswith("-")]
    lanzar_web(rutas_iniciales=rutas or None, debug=debug)


if __name__ == "__main__":
    main()
