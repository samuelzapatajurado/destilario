# -*- coding: utf-8 -*-
"""Puente Python <-> JavaScript (`window.pywebview.api`) para Destilario WebView2.

Desacoplado de la ventana para poder probar toda la lógica con pruebas unitarias
sin abrir interfaz gráfica.
"""
import base64
from datetime import datetime
import json
import mimetypes
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import threading
import time
import traceback
from typing import Any, Callable, Optional

from destilario import biblioteca, identidad, motor, nucleo as N, partes, verificador

_PREGUNTA_MOTOR = (
    "import json\n"
    "r = {'cuda': False, 'gpu': '', 'version': ''}\n"
    "try:\n"
    "    import torch\n"
    "    r['cuda'] = bool(torch.cuda.is_available())\n"
    "    r['gpu'] = torch.cuda.get_device_name(0) if r['cuda'] else ''\n"
    "except Exception:\n"
    "    pass\n"
    "try:\n"
    "    import importlib.metadata as m\n"
    "    r['version'] = m.version('mineru')\n"
    "except Exception:\n"
    "    pass\n"
    "print('@@' + json.dumps(r))\n"
)

_MAX_IMG_BYTES = 6 * 1024 * 1024


def _dialog_constant(webview_mod, modern_name: str, legacy_name: str):
    fd = getattr(webview_mod, "FileDialog", None)
    if fd is not None and hasattr(fd, modern_name):
        return getattr(fd, modern_name)
    return getattr(webview_mod, legacy_name)


def _normalize_dialog_result(result: Any) -> list[str]:
    if not result:
        return []
    if isinstance(result, (str, Path)):
        return [str(result)]
    return [str(x) for x in result if x]


def _img_data_url(carpeta: Path, rel_path: str) -> Optional[str]:
    """Convierte una figura local dentro de carpeta/ en data URL segura."""
    if not rel_path:
        return None
    try:
        base = carpeta.resolve()
        objetivo = (carpeta / rel_path).resolve()
        objetivo.relative_to(base)
        if not objetivo.is_file() or objetivo.stat().st_size > _MAX_IMG_BYTES:
            return None
        mime, _ = mimetypes.guess_type(str(objetivo))
        mime = mime or "image/jpeg"
        b64 = base64.b64encode(objetivo.read_bytes()).decode("ascii")
        return f"data:{mime};base64,{b64}"
    except Exception:
        return None


def _copiar_portapapeles_win(texto: str) -> bool:
    """Copia texto Unicode al portapapeles de Windows vía Win32 (sin Tkinter)."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes

        CF_UNICODETEXT = 13
        GMEM_MOVEABLE = 0x0002

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        user32.OpenClipboard.argtypes = [wintypes.HWND]
        user32.OpenClipboard.restype = wintypes.BOOL
        user32.EmptyClipboard.restype = wintypes.BOOL
        user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
        user32.SetClipboardData.restype = wintypes.HANDLE
        user32.CloseClipboard.restype = wintypes.BOOL

        kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
        kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
        kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalUnlock.restype = wintypes.BOOL
        kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalFree.restype = wintypes.HGLOBAL

        datos = (texto + "\0").encode("utf-16-le")
        if not user32.OpenClipboard(None):
            return False
        try:
            user32.EmptyClipboard()
            hmem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(datos))
            if not hmem:
                return False
            ptr = kernel32.GlobalLock(hmem)
            if not ptr:
                kernel32.GlobalFree(hmem)
                return False
            try:
                ctypes.memmove(ptr, datos, len(datos))
            finally:
                kernel32.GlobalUnlock(hmem)
            if not user32.SetClipboardData(CF_UNICODETEXT, hmem):
                kernel32.GlobalFree(hmem)
                return False
            return True
        finally:
            user32.CloseClipboard()
    except Exception:
        return False


class DocEstado:
    """Un documento en la cola de Convertir."""

    def __init__(self, doc_id: int, ruta: Path):
        self.id = doc_id
        self.ruta = ruta
        self.estado = "pendiente"  # pendiente | trabajando | listo | fallo
        self.pedido: Optional[str] = None
        self.backend: Optional[str] = None
        self.md: Optional[Path] = None
        self.carpeta: Optional[Path] = None
        self.causa: Optional[str] = None
        self.al_guardar = False
        self.rebajado = False
        self.motivo = ""
        self.t0 = 0.0
        self.modo = "todas"  # todas | tramo
        self.desde = ""
        self.hasta = ""
        self.rango: Optional[tuple[int, int]] = None
        self.n_paginas: Optional[int] = None
        try:
            n = ruta.stat().st_size
        except OSError:
            n = 0
        self.peso = f"{ruta.suffix[1:].upper()} · {N.tamano(n)}"

    def a_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "nombre": self.ruta.name,
            "ruta": str(self.ruta),
            "es_pdf": self.ruta.suffix.lower() == ".pdf",
            "peso": self.peso,
            "estado": self.estado,
            "backend": self.backend or "",
            "backend_nombre": N.NOMBRE_BACKEND.get(self.backend or "", ""),
            "md": str(self.md) if self.md else "",
            "carpeta": str(self.carpeta) if self.carpeta else "",
            "causa": self.causa or "",
            "explicacion": N.explicar(self.causa or "") if self.estado == "fallo" else "",
            "al_guardar": self.al_guardar,
            "rebajado": self.rebajado,
            "motivo": self.motivo,
            "t0": self.t0,
            "modo": self.modo,
            "desde": self.desde,
            "hasta": self.hasta,
            "rango": list(self.rango) if self.rango else None,
            "n_paginas": self.n_paginas,
        }


class DestilarioBridge:
    """API expuesta a JavaScript en `window.pywebview.api`."""

    def __init__(
        self,
        config_path: Optional[Path] = None,
        historial_path: Optional[Path] = None,
        indice_path: Optional[Path] = None,
        comprobar_al_iniciar: bool = True,
        on_theme_change: Optional[Callable[[str], None]] = None,
        conversor_cls: Any = None,
        incluir_audiolector: bool = True,
    ):
        self._window: Any = None
        self._lock = threading.RLock()
        self._dialog_lock = threading.Lock()
        self._cerrando = False
        self._on_theme_change = on_theme_change
        self._conversor_cls = conversor_cls or motor.Conversor
        self._incluir_audiolector = incluir_audiolector

        self._config_path = Path(config_path) if config_path is not None else N.CONFIG
        self._historial_path = Path(historial_path) if historial_path is not None else N.HISTORIAL
        self._indice_path = Path(indice_path) if indice_path is not None else N.INDICE

        self.cfg = N.cargar_cfg(self._config_path)
        self.historial = N.cargar_historial(self._historial_path)

        # Estado Convertir
        self._next_doc_id = 1
        self.docs: list[DocEstado] = []
        self.fase = "vacia"  # vacia | lista | convirtiendo | terminada | cancelada
        self.calidad = self.cfg.get("calidad", "auto")
        self.cancelando = False
        self._lote_ids: list[int] = []
        self.worker: Any = None
        self.cancelar_ev = threading.Event()
        self.avisos: queue.Queue = queue.Queue()

        # Estado Motor & Registro
        self.estado_motor: Optional[dict[str, Any]] = None
        self.registro: list[dict[str, str]] = []

        # Estado Biblioteca
        self.b_al_dia = False
        self.b_ocupada = False
        self.b_avance = ""
        self.b_error = ""

        # Estado Verificar
        self.v_ruta: Optional[Path] = None
        self.v_res: Optional[dict[str, Any]] = None
        self.v_ocupada = False
        self.v_avance = ""
        self.v_error = ""

        if comprobar_al_iniciar:
            self.comprobar_motor()

    # ------------------------------------------------------------------
    #  Conexión con la ventana
    # ------------------------------------------------------------------
    def attach_window(self, window: Any) -> None:
        self._window = window

    def _emitir(self, tipo: str, **datos: Any) -> None:
        if self._cerrando or self._window is None:
            return
        payload = json.dumps({"tipo": tipo, **datos}, ensure_ascii=False)
        try:
            self._window.evaluate_js(f"window.__destilarioEvento && window.__destilarioEvento({payload})")
        except Exception:
            pass

    def _log(self, texto: str, nivel: str = "") -> None:
        entrada = {"texto": texto, "nivel": nivel}
        with self._lock:
            self.registro.append(entrada)
            if len(self.registro) > 3000:
                self.registro = self.registro[-2000:]
        self._emitir("log", entrada=entrada)

    def esta_trabajando(self) -> bool:
        return self.fase == "convirtiendo"

    def cerrar_limpio(self) -> None:
        self._cerrando = True
        if self.fase == "convirtiendo":
            self.cancelar_ev.set()
            if self.worker is not None:
                try:
                    self.worker.matar_proceso()
                except Exception:
                    pass

    # ------------------------------------------------------------------
    #  Snapshot inicial y metadatos de la app
    # ------------------------------------------------------------------
    def _texto_zotero(self) -> tuple[bool, str]:
        if identidad.carpeta_de_zotero():
            return True, (
                "Encontré Zotero en este computador. Se lee una copia de su biblioteca, sin "
                "tocarla, y la carpeta toma el formato Apellido_Año_Título."
            )
        return False, "No encontré Zotero en este computador: mientras no lo haya, esta opción no hace nada."

    def _ruta_app_corta(self) -> str:
        desde = str(N.AQUI)
        casa = str(Path.home())
        if desde.lower().startswith(casa.lower()):
            return desde[len(casa):].lstrip("\\/")
        return desde

    def estado_inicial(self) -> dict[str, Any]:
        zot_ok, zot_txt = self._texto_zotero()
        resumen_b = self._resumen_biblioteca_seguro()
        with self._lock:
            return {
                "app": {
                    "nombre": N.TITULO,
                    "version": N.VERSION,
                    "autor": N.AUTOR,
                    "filiacion": N.AUTOR_FILIACION,
                    "licencia": N.LICENCIA,
                    "cita_apa": N.CITA_APA,
                    "credito_motor": N.CREDITO_MOTOR,
                    "ubicacion": self._ruta_app_corta(),
                },
                "cfg": dict(self.cfg),
                "tema_efectivo": N.tema_efectivo(self.cfg),
                "calidades": [
                    {"clave": c, "nombre": n, "detalle": N.DETALLE_CALIDAD[c]}
                    for c, n in N.CALIDADES
                ],
                "salidas": [
                    {
                        "clave": s[0],
                        "nombre": s[2],
                        "detalle": s[3],
                        "es_util": s[4],
                        "fijo": s[5],
                    }
                    for s in N.SALIDAS
                ],
                "zotero": {"disponible": zot_ok, "texto": zot_txt},
                "motor": self.estado_motor,
                "convertir": {
                    "fase": self.fase,
                    "calidad": self.calidad,
                    "cancelando": self.cancelando,
                    "docs": [d.a_dict() for d in self.docs],
                    "destino": self.cfg.get("destino", ""),
                    "destino_corto": N.corto(self.cfg.get("destino", "")),
                },
                "biblioteca": {
                    "resumen": resumen_b,
                    "ocupada": self.b_ocupada,
                    "avance": self.b_avance,
                    "error": self.b_error,
                },
                "verificar": {
                    "ruta": str(self.v_ruta) if self.v_ruta else "",
                    "nombre": self.v_ruta.name if self.v_ruta else "",
                    "ocupada": self.v_ocupada,
                    "avance": self.v_avance,
                    "error": self.v_error,
                    "res": self._serializar_verificar(self.v_res) if self.v_res else None,
                },
                "historial_total": len(self.historial),
            }

    # ------------------------------------------------------------------
    #  Motor y diagnóstico
    # ------------------------------------------------------------------
    def comprobar_motor(self) -> dict[str, Any]:
        with self._lock:
            self.estado_motor = None
        self._emitir("motor", motor=None)

        def _hilo():
            info: dict[str, Any] = {"motor": False, "cuda": False, "gpu": "", "version": ""}
            try:
                base = motor.comando_mineru()
                info["motor"] = bool(base)
                if base and len(base) > 1:
                    r = subprocess.run(
                        [base[0], "-c", _PREGUNTA_MOTOR],
                        capture_output=True,
                        text=True,
                        timeout=240,
                        creationflags=motor.SIN_CONSOLA,
                    )
                    for linea in r.stdout.splitlines():
                        if linea.startswith("@@"):
                            info.update(json.loads(linea[2:]))
            except Exception:
                pass
            with self._lock:
                self.estado_motor = info
                motor._CUDA_CACHE = bool(info.get("cuda"))
            self._emitir("motor", motor=info)

        threading.Thread(target=_hilo, daemon=True).start()
        return {"ok": True}

    def obtener_registro(self) -> list[dict[str, str]]:
        with self._lock:
            return list(self.registro)

    def limpiar_registro(self) -> dict[str, Any]:
        with self._lock:
            self.registro.clear()
        return {"ok": True}

    # ------------------------------------------------------------------
    #  Convertir
    # ------------------------------------------------------------------
    def _hay_gpu(self) -> bool:
        return True if self.estado_motor is None else bool(self.estado_motor.get("cuda"))

    def _recalcular_fase(self) -> None:
        if not self.docs:
            self.fase = "vacia"
        elif any(d.estado == "pendiente" for d in self.docs):
            hechos = any(d.estado in ("listo", "fallo") for d in self.docs)
            self.fase = "cancelada" if (self.fase == "cancelada" and hechos) else "lista"
        else:
            self.fase = "terminada"

    def _emitir_convertir(self) -> None:
        with self._lock:
            estado = {
                "fase": self.fase,
                "calidad": self.calidad,
                "cancelando": self.cancelando,
                "docs": [d.a_dict() for d in self.docs],
                "destino": self.cfg.get("destino", ""),
                "destino_corto": N.corto(self.cfg.get("destino", "")),
            }
        self._emitir("convertir", **estado)

    def elegir_archivos(self) -> dict[str, Any]:
        if self._window is None or not self._dialog_lock.acquire(blocking=False):
            return {"ok": False, "ocupado": True}
        try:
            import webview

            ft = (
                "Documentos (*.pdf;*.docx;*.pptx;*.xlsx;*.png;*.jpg;*.jpeg)",
                "Todos (*.*)",
            )
            res = self._window.create_file_dialog(
                _dialog_constant(webview, "OPEN", "OPEN_DIALOG"),
                allow_multiple=True,
                file_types=ft,
            )
            rutas = _normalize_dialog_result(res)
        finally:
            self._dialog_lock.release()
        if rutas:
            return self.agregar_rutas(rutas)
        return {"ok": True, "nuevos": 0}

    def elegir_carpeta(self) -> dict[str, Any]:
        if self._window is None or not self._dialog_lock.acquire(blocking=False):
            return {"ok": False, "ocupado": True}
        try:
            import webview

            res = self._window.create_file_dialog(
                _dialog_constant(webview, "FOLDER", "FOLDER_DIALOG")
            )
            rutas = _normalize_dialog_result(res)
        finally:
            self._dialog_lock.release()
        if rutas:
            return self.agregar_rutas(rutas)
        return {"ok": True, "nuevos": 0}

    def soltar_rutas(self, rutas: list[str], pestana_activa: str = "convertir") -> dict[str, Any]:
        """Despacha archivos soltados sobre la ventana según la pestaña activa."""
        if not rutas:
            return {"ok": True, "nuevos": 0}
        if pestana_activa == "verificar":
            return self.verificar_ruta(rutas[0])
        res = self.agregar_rutas(rutas)
        if res.get("nuevos"):
            self._emitir("ir_a", pestana="convertir")
        return res

    def agregar_rutas(self, rutas: list[str]) -> dict[str, Any]:
        with self._lock:
            if self.fase == "convirtiendo":
                return {"ok": False, "nota": "Espera a que termine para añadir más documentos."}
            nuevos = repetidos = raros = 0
            ya = {os.path.normcase(str(d.ruta)) for d in self.docs}
            agregados: list[DocEstado] = []
            for r in rutas:
                p = Path(str(r).strip().strip('"'))
                if p.is_dir():
                    hijos = sorted(
                        x for x in p.iterdir() if x.is_file() and x.suffix.lower() in motor.EXTENSIONES
                    )
                elif p.is_file() and p.suffix.lower() in motor.EXTENSIONES:
                    hijos = [p]
                else:
                    if p.is_file():
                        raros += 1
                    continue
                for h in hijos:
                    clave = os.path.normcase(str(h))
                    if clave in ya:
                        repetidos += 1
                        continue
                    ya.add(clave)
                    d = DocEstado(self._next_doc_id, h)
                    self._next_doc_id += 1
                    self.docs.append(d)
                    agregados.append(d)
                    nuevos += 1
            partes_nota = []
            if raros:
                partes_nota.append(
                    "1 archivo no se añadió: formato no compatible"
                    if raros == 1
                    else f"{raros} archivos no se añadieron: formato no compatible"
                )
            if repetidos:
                partes_nota.append(
                    "1 ya estaba en la lista" if repetidos == 1 else f"{repetidos} ya estaban en la lista"
                )
            nota = (". ".join(partes_nota) + ".") if partes_nota else ""
            self._recalcular_fase()
        self._emitir_convertir()
        return {"ok": True, "nuevos": nuevos, "nota": nota, "docs": [d.a_dict() for d in self.docs]}

    def contar_paginas_doc(self, doc_id: int) -> dict[str, Any]:
        with self._lock:
            d = next((x for x in self.docs if x.id == doc_id), None)
        if d is None:
            return {"ok": False, "n_paginas": 0}
        if d.n_paginas is None and d.ruta.suffix.lower() == ".pdf":
            d.n_paginas = partes.contar_paginas(d.ruta)
            self._emitir_convertir()
        return {"ok": True, "n_paginas": d.n_paginas or 0}

    def fijar_rango(self, doc_id: int, modo: str, desde: str = "", hasta: str = "") -> dict[str, Any]:
        with self._lock:
            if self.fase == "convirtiendo":
                return {"ok": False}
            d = next((x for x in self.docs if x.id == doc_id), None)
            if d is None or d.estado != "pendiente":
                return {"ok": False}
            if d.n_paginas is None and d.ruta.suffix.lower() == ".pdf":
                d.n_paginas = partes.contar_paginas(d.ruta)
            d.modo = "tramo" if modo == "tramo" else "todas"
            d.desde = str(desde or "").strip()
            d.hasta = str(hasta or "").strip()
            if d.modo == "todas" or not d.n_paginas:
                d.rango = None
            else:
                d.rango = N.leer_rango(d.desde, d.hasta, d.n_paginas)
            dato = d.a_dict()
        self._emitir_convertir()
        return {"ok": True, "doc": dato}

    def quitar_doc(self, doc_id: int) -> dict[str, Any]:
        with self._lock:
            if self.fase == "convirtiendo":
                return {"ok": False}
            self.docs = [d for d in self.docs if d.id != doc_id]
            self._recalcular_fase()
        self._emitir_convertir()
        return {"ok": True}

    def vaciar_docs(self) -> dict[str, Any]:
        with self._lock:
            if self.fase == "convirtiendo":
                return {"ok": False}
            self.docs = []
            self.fase = "vacia"
        self._emitir_convertir()
        return {"ok": True}

    def cambiar_calidad_sesion(self, calidad: str) -> dict[str, Any]:
        if calidad in N.BACKEND:
            with self._lock:
                self.calidad = calidad
            self._emitir_convertir()
        return {"ok": True, "calidad": self.calidad}

    def reintentar(self, doc_ids: Optional[list[int]] = None) -> dict[str, Any]:
        with self._lock:
            if self.fase == "convirtiendo":
                return {"ok": False}
            objetivos = set(doc_ids) if doc_ids else {d.id for d in self.docs if d.estado == "fallo"}
            for d in self.docs:
                if d.id in objetivos:
                    d.estado = "pendiente"
                    d.causa = None
                    d.al_guardar = False
                    d.rebajado = False
                    d.motivo = ""
        return self.iniciar_conversion()

    def iniciar_conversion(self) -> dict[str, Any]:
        with self._lock:
            if self.fase == "convirtiendo":
                return {"ok": False, "nota": "Ya hay una conversión en marcha."}
            pend = [d for d in self.docs if d.estado == "pendiente"]
            if not pend:
                return {"ok": False, "nota": "No hay documentos pendientes."}
            malos = [d for d in pend if d.modo == "tramo" and not d.rango]
            if malos:
                return {
                    "ok": False,
                    "doc_invalido": malos[0].id,
                    "nota": f"Revisa qué páginas convertir de {malos[0].ruta.name}.",
                }
            destino = str(self.cfg.get("destino", "")).strip()
        if not destino:
            res_dest = self.elegir_destino()
            destino = str(res_dest.get("destino", "")).strip()
            if not destino:
                return {"ok": False, "nota": "Elige una carpeta de destino para continuar."}
        try:
            Path(destino).mkdir(parents=True, exist_ok=True)
        except Exception as e:
            return {"ok": False, "nota": f"No puedo usar esa carpeta: {e}"}

        with self._lock:
            backend = N.BACKEND[self.calidad] if self._hay_gpu() else "basic"
            for d in pend:
                d.pedido = backend
            rangos = {d.ruta: d.rango for d in pend if d.modo == "tramo" and d.rango}
            guardar = N.guardar_de(self.cfg)
            sufijos = N.sufijos_de(guardar)
            preparar = bool(self.cfg.get("pulir", True))
            sobra = preparar and "_content_list" not in sufijos
            if sobra:
                sufijos.add("_content_list")

            self._lote_ids = [d.id for d in pend]
            self.cancelando = False
            self.cancelar_ev.clear()
            self.fase = "convirtiendo"
            self.avisos = queue.Queue()
            self.worker = self._conversor_cls(
                [d.ruta for d in pend],
                destino,
                backend,
                self.avisos,
                self.cancelar_ev,
                solo_utiles=set(guardar) != set(N.TODAS),
                sufijos_utiles=sufijos,
                pulir=preparar,
                sobra_bloques=sobra,
                version=(self.estado_motor or {}).get("version", ""),
                zotero=bool(self.cfg.get("zotero", True)),
                internet=bool(self.cfg.get("doi_internet", False)),
                figuras=bool(self.cfg.get("figuras", True)),
                rangos=rangos,
            )

        self._log("")
        self._log(f"--- Convirtiendo {N.n_docs(len(pend))} ---")
        self._emitir_convertir()
        self.worker.start()
        threading.Thread(target=self._consumir_cola_conversion, daemon=True).start()
        return {"ok": True}

    def cancelar_conversion(self) -> dict[str, Any]:
        with self._lock:
            if self.fase != "convirtiendo" or self.cancelando:
                return {"ok": False}
            self.cancelando = True
            self.cancelar_ev.set()
            w = self.worker
        if w is not None:
            w.matar_proceso()
        self._emitir_convertir()
        return {"ok": True}

    def _consumir_cola_conversion(self) -> None:
        while True:
            try:
                m = self.avisos.get(timeout=0.5)
            except queue.Empty:
                if self.worker is None or not self.worker.is_alive():
                    if self.avisos.empty():
                        break
                continue
            tipo = m.get("tipo")
            if tipo == "log":
                self._log(m.get("texto", ""), m.get("nivel") or "")
            elif tipo == "estado":
                self._al_estado_doc(m)
            elif tipo == "fin":
                self._al_fin_conversion(m)
                break

    def _al_estado_doc(self, m: dict[str, Any]) -> None:
        idx = m.get("indice", -1)
        doc_listo_id = None
        with self._lock:
            if not (0 <= idx < len(self._lote_ids)):
                return
            doc_id = self._lote_ids[idx]
            d = next((x for x in self.docs if x.id == doc_id), None)
            if d is None:
                return
            est = m.get("estado")
            if est == "trabajando":
                d.estado = "trabajando"
                d.t0 = time.time()
            elif est == "pendiente":
                d.estado = "pendiente"
            elif est == "listo":
                d.estado = "listo"
                d.md = Path(m["md"]) if m.get("md") else None
                d.carpeta = Path(m["carpeta"]) if m.get("carpeta") else None
                d.backend = m.get("backend")
                d.rebajado = d.backend == "basic" and d.pedido != "basic" and self._hay_gpu()
                if d.rebajado:
                    sin_mem = any("out of memory" in c.lower() for c in m.get("causas", []))
                    d.motivo = (
                        "faltó memoria en la tarjeta gráfica"
                        if sin_mem
                        else "la mejor calidad no funcionó"
                    )
                doc_listo_id = d.id
                try:
                    self._anotar_historial(d)
                except Exception as ex:
                    self._log(f"   no se pudo anotar en el historial: {ex}", "aviso")
            elif est == "fallo":
                d.estado = "fallo"
                d.causa = m.get("causa", "")
                d.al_guardar = bool(m.get("al_guardar"))
        self._emitir_convertir()
        if doc_listo_id is not None:
            self._emitir("doc_listo", doc_id=doc_listo_id)

    def _al_fin_conversion(self, m: dict[str, Any]) -> None:
        abrir_dest = False
        destino = ""
        with self._lock:
            self.worker = None
            self.b_al_dia = False
            self.cancelando = False
            for d in self.docs:
                if d.estado == "trabajando":
                    d.estado = "pendiente"
            quedan = any(d.estado == "pendiente" for d in self.docs)
            self.fase = "cancelada" if (m.get("cancelado") and quedan) else "terminada"
            abrir_dest = bool(not m.get("cancelado") and m.get("hechos") and self.cfg.get("abrir", True))
            destino = str(self.cfg.get("destino", ""))
        if m.get("cancelado"):
            self._log("Cancelado.", "aviso")
        else:
            hechos, total = m.get("hechos", 0), m.get("total", 0)
            self._log(f"--- Terminado: {hechos} de {total} ---", "ok" if hechos == total else "aviso")
        self._emitir_convertir()
        self._emitir("historial_cambio", total=len(self.historial))
        if abrir_dest and destino:
            self.abrir_ruta(destino)

    # ------------------------------------------------------------------
    #  Hoja de lectura (Convertir / Biblioteca / Verificar / Historial)
    # ------------------------------------------------------------------
    def obtener_lectura(self, carpeta_str: str, md_str: str = "") -> dict[str, Any]:
        """Devuelve los bloques estructurados (con figuras en data URL) y el Markdown crudo."""
        carpeta = Path(carpeta_str) if carpeta_str else (Path(md_str).parent if md_str else None)
        md_path = Path(md_str) if md_str else None
        if md_path is None and carpeta and carpeta.is_dir():
            md_path = next(iter(sorted(carpeta.glob("*.md"))), None)
        md_texto = ""
        if md_path and md_path.is_file():
            try:
                md_texto = md_path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                md_texto = ""

        bloques_salida = []
        total_paginas = 0
        if carpeta and carpeta.is_dir():
            for f in sorted(carpeta.glob("*_content_list.json")):
                try:
                    crudos = json.loads(f.read_text(encoding="utf-8"))
                except Exception:
                    continue
                if isinstance(crudos, list) and crudos:
                    paginas_idx = []
                    for b in crudos:
                        if not isinstance(b, dict):
                            continue
                        try:
                            p = int(b.get("page_idx", 0) or 0)
                        except (TypeError, ValueError):
                            p = 0
                        paginas_idx.append(p)
                    total_paginas = (max(paginas_idx) + 1) if paginas_idx else 0
                    for b in crudos:
                        if not isinstance(b, dict):
                            continue
                        tipo = b.get("type", "")
                        if tipo in ("header", "footer", "page_number"):
                            continue
                        try:
                            p = int(b.get("page_idx", 0) or 0) + 1
                        except (TypeError, ValueError):
                            p = 1
                        item: dict[str, Any] = {"tipo": tipo, "pagina": p}
                        if tipo in ("image", "table", "chart"):
                            item["pies"] = [
                                N.limpiar(x) for x in (b.get(f"{tipo}_caption") or []) if N.limpiar(x)
                            ]
                            item["notas"] = [
                                N.limpiar(x) for x in (b.get(f"{tipo}_footnote") or []) if N.limpiar(x)
                            ]
                            if b.get("img_path"):
                                item["img_url"] = _img_data_url(carpeta, b["img_path"])
                            if tipo == "table" and b.get("table_body"):
                                item["table_html"] = b["table_body"]
                            bloques_salida.append(item)
                        else:
                            txt = b.get("text", "")
                            if not txt and isinstance(b.get("list_items"), list):
                                txt = "\n".join(str(x) for x in b["list_items"] if x)
                            if not N.limpiar(txt):
                                continue
                            item["texto"] = txt
                            item["text_level"] = b.get("text_level") or 0
                            bloques_salida.append(item)
                    break

        titulo = N.titulo_de(md_path, carpeta.name if carpeta else "") if md_path else (carpeta.name if carpeta else "")
        return {
            "ok": True,
            "titulo": titulo,
            "carpeta": str(carpeta) if carpeta else "",
            "md_ruta": str(md_path) if md_path else "",
            "markdown": md_texto,
            "total_paginas": total_paginas,
            "bloques": bloques_salida,
        }

    # ------------------------------------------------------------------
    #  Biblioteca v2
    # ------------------------------------------------------------------
    def _carpetas_biblioteca(self) -> list[dict[str, Any]]:
        """Devuelve las carpetas rastreadas, distinguiendo automáticas y añadidas."""
        extras = [str(x) for x in (self.cfg.get("biblioteca") or []) if x]
        extras_norm = {os.path.normcase(x) for x in extras}
        base: list[tuple[str, str]] = []
        dest = str(self.cfg.get("destino", "")).strip()
        if dest:
            base.append((dest, "Carpeta de destino"))
        if self._incluir_audiolector:
            audio_conv = N.AQUI.parent / "Audiolector" / "convertidos"
            if audio_conv.is_dir():
                base.append((str(audio_conv), "Audiolector (convertidos)"))
        for e in self.historial:
            c = e.get("carpeta", "")
            if c:
                base.append((c, "Historial"))
        vistas = set()
        salida = []
        for ruta, origen in base:
            clave = os.path.normcase(ruta)
            if clave not in vistas:
                vistas.add(clave)
                salida.append({
                    "ruta": ruta,
                    "corto": N.corto(ruta),
                    "origen": origen,
                    "extra": clave in extras_norm,
                    "existe": Path(ruta).is_dir(),
                })
        for ruta in extras:
            clave = os.path.normcase(ruta)
            if clave not in vistas:
                vistas.add(clave)
                salida.append({
                    "ruta": ruta,
                    "corto": N.corto(ruta),
                    "origen": "Añadida",
                    "extra": True,
                    "existe": Path(ruta).is_dir(),
                })
        return salida

    def _raices_biblioteca(self) -> list[Path]:
        return [Path(c["ruta"]) for c in self._carpetas_biblioteca()]

    def _resumen_biblioteca_seguro(self) -> dict[str, int]:
        try:
            b = biblioteca.Biblioteca(self._indice_path)
            try:
                return b.resumen()
            finally:
                b.cerrar()
        except Exception:
            return {"docs": 0, "paginas": 0, "sin_datos": 0}

    def biblioteca_carpetas(self) -> list[dict[str, Any]]:
        return [c for c in self._carpetas_biblioteca() if c["origen"] != "Historial" or c["extra"]]

    def biblioteca_anadir_carpeta(self) -> dict[str, Any]:
        if self._window is None or not self._dialog_lock.acquire(blocking=False):
            return {"ok": False, "ocupado": True}
        try:
            import webview

            res = self._window.create_file_dialog(
                _dialog_constant(webview, "FOLDER", "FOLDER_DIALOG"),
                directory=self.cfg.get("destino") or str(Path.home()),
            )
            rutas = _normalize_dialog_result(res)
        finally:
            self._dialog_lock.release()
        if not rutas:
            return {"ok": True, "agregada": False}
        carpeta = rutas[0]
        return self.biblioteca_agregar_carpeta_ruta(carpeta)

    def biblioteca_agregar_carpeta_ruta(self, carpeta: str) -> dict[str, Any]:
        carpeta = str(carpeta or "").strip()
        if not carpeta:
            return {"ok": False}
        with self._lock:
            actuales = list(self.cfg.get("biblioteca") or [])
            if os.path.normcase(carpeta) not in {os.path.normcase(x) for x in actuales}:
                actuales.append(carpeta)
                self.cfg["biblioteca"] = actuales
                N.guardar_cfg(self.cfg, self._config_path)
        self.biblioteca_actualizar(forzar=True)
        return {"ok": True, "agregada": True, "carpetas": self.biblioteca_carpetas()}

    def biblioteca_quitar_carpeta(self, carpeta: str) -> dict[str, Any]:
        objetivo = os.path.normcase(str(carpeta or ""))
        with self._lock:
            actuales = [x for x in (self.cfg.get("biblioteca") or []) if os.path.normcase(x) != objetivo]
            self.cfg["biblioteca"] = actuales
            N.guardar_cfg(self.cfg, self._config_path)
        self.biblioteca_actualizar(forzar=True)
        return {"ok": True, "carpetas": self.biblioteca_carpetas()}

    def biblioteca_actualizar(self, forzar: bool = False) -> dict[str, Any]:
        with self._lock:
            if self.b_ocupada or (self.b_al_dia and not forzar):
                return {"ok": True, "resumen": self._resumen_biblioteca_seguro(), "ocupada": self.b_ocupada}
            self.b_ocupada = True
            self.b_al_dia = True
            self.b_error = ""
            self.b_avance = "Revisando si hay documentos nuevos…"
            raices = self._raices_biblioteca()
            zot = bool(self.cfg.get("zotero", True))

        self._emitir("biblioteca", ocupada=True, avance=self.b_avance, error="")

        def _trabajo():
            fallos, error = [], ""
            resumen = {"docs": 0, "paginas": 0, "sin_datos": 0}
            try:
                b = biblioteca.Biblioteca(self._indice_path)
                try:
                    _, _, fallos = b.actualizar(
                        raices,
                        usar_zotero=zot,
                        avisar=lambda i, n: self._emitir(
                            "biblioteca", ocupada=True, avance=f"Leyendo documentos: {i} de {n}…", error=""
                        ),
                    )
                    resumen = b.resumen()
                finally:
                    b.cerrar()
            except Exception as ex:
                error = str(ex)
                self._log(f"Biblioteca: {error}", "error")
            for nombre, causa in fallos:
                self._log(f"Biblioteca: no pude leer {nombre}: {causa}", "aviso")
            with self._lock:
                self.b_ocupada = False
                self.b_avance = ""
                self.b_error = error
            self._emitir("biblioteca", ocupada=False, avance="", error=error, resumen=resumen, fin=True)

        threading.Thread(target=_trabajo, daemon=True).start()
        return {"ok": True, "ocupada": True}

    def biblioteca_buscar(self, consulta: str) -> dict[str, Any]:
        consulta = str(consulta or "")
        if len(consulta.strip()) < 3:
            return {
                "ok": True,
                "resultados": [],
                "total_parrafos": 0,
                "total_docs": 0,
                "resumen": self._resumen_biblioteca_seguro(),
            }
        try:
            b = biblioteca.Biblioteca(self._indice_path)
            try:
                res, np, nd = b.buscar(consulta)
                resumen = b.resumen()
            finally:
                b.cerrar()
        except Exception as ex:
            return {"ok": False, "error": str(ex), "resultados": [], "total_parrafos": 0, "total_docs": 0}

        items = []
        for e in res:
            texto = e["texto"]
            copia = biblioteca.pasaje(texto, consulta)
            a = max(0, texto.find(copia))
            z = a + len(copia)
            ini, fin = max(0, a - 160), min(len(texto), z + 160)
            marcas_rel = [
                [x - ini, y - ini]
                for x, y in biblioteca.marcas(texto, consulta)
                if x >= ini and y <= fin
            ]
            items.append({
                "doc": e["doc"],
                "json": e["json"],
                "carpeta": e["carpeta"],
                "md": e["md"],
                "titulo": e["titulo"],
                "autores": e["autores"],
                "anio": e["anio"],
                "pagina": e["pagina"],
                "impresa": e["impresa"],
                "texto": texto,
                "pasaje": copia,
                "fragmento": texto[ini:fin],
                "pasaje_en_fragmento": [a - ini, z - ini],
                "prefijo_elipsis": ini > 0,
                "sufijo_elipsis": fin < len(texto),
                "marcas": marcas_rel,
                "cita": biblioteca.cita(e),
                "con_cita": biblioteca.con_cita(e, consulta),
                "faltan_datos": not biblioteca.quien_y_cuando(e),
                "sin_impresa": not bool(e["impresa"]),
            })
        return {
            "ok": True,
            "resultados": items,
            "total_parrafos": np,
            "total_docs": nd,
            "resumen": resumen,
        }

    def biblioteca_listar_docs(self, solo_faltantes: bool = False, filtro: str = "") -> dict[str, Any]:
        try:
            b = biblioteca.Biblioteca(self._indice_path)
            try:
                docs = b.listar_documentos(solo_faltantes=bool(solo_faltantes), filtro=str(filtro or ""))
                resumen = b.resumen()
            finally:
                b.cerrar()
            return {"ok": True, "docs": docs, "resumen": resumen}
        except Exception as ex:
            return {"ok": False, "error": str(ex), "docs": [], "resumen": {"docs": 0, "paginas": 0, "sin_datos": 0}}

    def biblioteca_completar(self, clave_json: str, autores: str, anio: str) -> dict[str, Any]:
        try:
            b = biblioteca.Biblioteca(self._indice_path)
            try:
                b.completar(str(clave_json), str(autores or ""), str(anio or ""))
                resumen = b.resumen()
            finally:
                b.cerrar()
            return {"ok": True, "resumen": resumen}
        except Exception as ex:
            return {"ok": False, "error": str(ex)}

    # ------------------------------------------------------------------
    #  Verificar v2
    # ------------------------------------------------------------------
    def _serializar_verificar(self, res: dict[str, Any]) -> dict[str, Any]:
        orden = {"mal": 0, "ojo": 1, "nada": 2, "bien": 3, "aparte": 4}
        textuales_out = []
        for r in sorted(
            res.get("textuales") or [],
            key=lambda x: (orden.get(verificador.ESTADOS[x["estado"]][1], 9), x.get("orden", 0)),
        ):
            rotulo, grupo = verificador.ESTADOS[r["estado"]]
            fila = r.get("fila")
            fila_out = None
            puede_completar = False
            if fila:
                puede_completar = not bool(biblioteca.quien_y_cuando(fila))
                fila_out = {
                    "json": fila.get("json", ""),
                    "carpeta": fila.get("carpeta", ""),
                    "md": fila.get("md", ""),
                    "titulo": fila.get("titulo", ""),
                    "autores": fila.get("autores", ""),
                    "anio": fila.get("anio", ""),
                    "pagina": fila.get("pagina", 1),
                    "impresa": fila.get("impresa", ""),
                    "texto": fila.get("texto", ""),
                    "cita": biblioteca.cita(fila),
                }
            textuales_out.append({
                "estado": r["estado"],
                "rotulo": rotulo,
                "grupo": grupo,
                "texto": r["texto"],
                "cita": r.get("cita", ""),
                "nota": r.get("nota", ""),
                "libro": r.get("libro", ""),
                "distinto": [list(p) for p in (r.get("distinto") or [])],
                "distinto_obra": [list(p) for p in (r.get("distinto_obra") or [])],
                "corregida": verificador.corregida(r),
                "fila": fila_out,
                "puede_completar": puede_completar,
                "orden": r.get("orden", 0),
            })

        citas = [r for r in textuales_out if r["estado"] != "comillas"]
        bien = sum(1 for r in citas if r["grupo"] == "bien")
        nada = sum(1 for r in citas if r["grupo"] == "nada")
        mirar = len(citas) - bien - nada
        return {
            "resumen": {"total": len(citas), "bien": bien, "mirar": mirar, "nada": nada},
            "textuales": textuales_out,
            "parafrasis": res.get("parafrasis") or [],
        }

    def verificar_elegir(self) -> dict[str, Any]:
        if self._window is None or not self._dialog_lock.acquire(blocking=False):
            return {"ok": False, "ocupado": True}
        try:
            import webview

            ft = (
                "Escritos (" + ";".join("*" + x for x in verificador.TIPOS) + ")",
                "Todos (*.*)",
            )
            res = self._window.create_file_dialog(
                _dialog_constant(webview, "OPEN", "OPEN_DIALOG"),
                allow_multiple=False,
                file_types=ft,
            )
            rutas = _normalize_dialog_result(res)
        finally:
            self._dialog_lock.release()
        if rutas:
            return self.verificar_ruta(rutas[0])
        return {"ok": True, "elegido": False}

    def verificar_revisar_de_nuevo(self) -> dict[str, Any]:
        if not self.v_ruta:
            return {"ok": False, "error": "No hay ningún escrito elegido."}
        return self.verificar_ruta(str(self.v_ruta))

    def verificar_ruta(self, ruta: str) -> dict[str, Any]:
        with self._lock:
            if self.v_ocupada:
                return {"ok": False, "ocupado": True}
            self.v_ocupada = True
            self.v_ruta = Path(ruta)
            self.v_res = None
            self.v_error = ""
            self.v_avance = "Poniendo al día la Biblioteca…"
            raices = self._raices_biblioteca()
            zot = bool(self.cfg.get("zotero", True))

        self._emitir(
            "verificar",
            ocupada=True,
            ruta=str(self.v_ruta),
            nombre=self.v_ruta.name,
            avance=self.v_avance,
            error="",
            res=None,
        )

        def _trabajo():
            res_raw = None
            error = ""
            detalle = ""
            try:
                b = biblioteca.Biblioteca(self._indice_path)
                try:
                    b.actualizar(raices, usar_zotero=zot)
                    res_raw = verificador.verificar(
                        ruta,
                        b,
                        avisar=lambda i, n: self._emitir(
                            "verificar",
                            ocupada=True,
                            ruta=str(self.v_ruta),
                            nombre=self.v_ruta.name if self.v_ruta else "",
                            avance=f"Revisando citas: {i} de {n}…",
                            error="",
                        ),
                    )
                finally:
                    b.cerrar()
            except verificador.NoSePuede as ex:
                error = str(ex)
            except Exception:
                error = "No pude revisar ese documento. El detalle está en el registro."
                detalle = traceback.format_exc()
            if detalle:
                self._log("Verificar: " + detalle, "error")
            serializado = self._serializar_verificar(res_raw) if res_raw is not None else None
            with self._lock:
                self.v_ocupada = False
                self.v_avance = ""
                self.v_res = res_raw
                self.v_error = error
                self.b_al_dia = True
            self._emitir(
                "verificar",
                ocupada=False,
                ruta=str(self.v_ruta) if self.v_ruta else "",
                nombre=self.v_ruta.name if self.v_ruta else "",
                avance="",
                error=error,
                res=serializado,
                fin=True,
            )

        threading.Thread(target=_trabajo, daemon=True).start()
        return {"ok": True, "ocupada": True}

    def verificar_obtener_informe(self) -> dict[str, Any]:
        if not self.v_res:
            return {"ok": False, "error": "Todavía no hay resultados para exportar."}
        nombre = self.v_ruta.name if self.v_ruta else ""
        md = verificador.formatear_informe(self.v_res, nombre)
        return {"ok": True, "markdown": md}

    def verificar_copiar_informe(self) -> dict[str, Any]:
        inf = self.verificar_obtener_informe()
        if not inf.get("ok"):
            return inf
        ok = _copiar_portapapeles_win(inf["markdown"])
        return {"ok": True, "copiado_win": ok, "markdown": inf["markdown"]}

    def verificar_guardar_informe(self) -> dict[str, Any]:
        inf = self.verificar_obtener_informe()
        if not inf.get("ok"):
            return inf
        if self._window is None or not self._dialog_lock.acquire(blocking=False):
            return {"ok": False, "ocupado": True}
        try:
            import webview

            base = self.v_ruta.stem if self.v_ruta else "informe_citas"
            res = self._window.create_file_dialog(
                _dialog_constant(webview, "SAVE", "SAVE_DIALOG"),
                directory=str(self.v_ruta.parent) if self.v_ruta else str(Path.home()),
                save_filename=f"{base}_verificacion.md",
                file_types=("Markdown (*.md)", "Texto (*.txt)"),
            )
            rutas = _normalize_dialog_result(res)
        finally:
            self._dialog_lock.release()
        if not rutas:
            return {"ok": True, "guardado": False}
        destino = Path(rutas[0])
        try:
            destino.write_text(inf["markdown"], encoding="utf-8")
            return {"ok": True, "guardado": True, "ruta": str(destino)}
        except OSError as e:
            return {"ok": False, "error": f"No se pudo guardar el informe: {e}"}

    # ------------------------------------------------------------------
    #  Historial
    # ------------------------------------------------------------------
    def _anotar_historial(self, d: DocEstado) -> None:
        if not d.md:
            return
        e = {
            "titulo": N.titulo_de(d.md, d.ruta.stem),
            "origen": d.ruta.name,
            "ruta_origen": str(d.ruta),
            "md": str(d.md),
            "carpeta": str(d.carpeta or Path(d.md).parent),
            "calidad": d.backend or "",
            "fecha": datetime.now().isoformat(timespec="seconds"),
        }
        clave = os.path.normcase(e["carpeta"])
        self.historial = [x for x in self.historial if os.path.normcase(x.get("carpeta", "")) != clave]
        self.historial.insert(0, e)
        del self.historial[N.TOPE_HISTORIAL:]
        N.guardar_historial(self.historial, self._historial_path)

    def historial_listar(self, filtro: str = "") -> dict[str, Any]:
        with self._lock:
            visibles = N.filtrar_historial(self.historial, filtro)
            total_historial = len(self.historial)
        ahora = datetime.now()
        hoy = ahora.date()
        grupos: list[dict[str, Any]] = []
        for e in visibles[: N.TOPE_VISIBLE]:
            f_e = N.fecha_de(e)
            g = N.grupo_de(f_e, hoy)
            if not grupos or grupos[-1]["grupo"] != g:
                grupos.append({"grupo": g, "items": []})
            md_path = Path(e.get("md", ""))
            existe = md_path.is_file()
            partes_meta = [
                N.cuando(f_e, ahora) if g == "Hoy" else N.hora(f_e),
                N.CALIDAD_CORTA.get(e.get("calidad", ""), ""),
            ]
            grupos[-1]["items"].append({
                "titulo": e.get("titulo") or md_path.stem,
                "origen": e.get("origen", ""),
                "md": e.get("md", ""),
                "carpeta": e.get("carpeta", ""),
                "meta": " · ".join(p for p in partes_meta if p),
                "existe": existe,
            })
        return {
            "ok": True,
            "grupos": grupos,
            "total": total_historial,
            "visibles": len(visibles),
            "resto": max(0, len(visibles) - N.TOPE_VISIBLE),
            "destino_corto": N.corto(self.cfg.get("destino", "")),
        }

    def historial_buscar_anteriores(self) -> dict[str, Any]:
        destino = str(self.cfg.get("destino", "") or "").strip()
        if not destino:
            return {"ok": False, "nota": "Primero elige una carpeta de destino."}
        with self._lock:
            nuevos = N.buscar_conversiones_anteriores(destino, self.historial)
            if nuevos:
                self.historial = sorted(
                    self.historial + nuevos,
                    key=lambda x: x.get("fecha", ""),
                    reverse=True,
                )[: N.TOPE_HISTORIAL]
                N.guardar_historial(self.historial, self._historial_path)
        nota = (
            f"Se añadieron al historial {N.n_docs(len(nuevos))} de {N.corto(destino)}."
            if nuevos
            else f"No encontré conversiones nuevas en {N.corto(destino)}."
        )
        return {"ok": True, "agregados": len(nuevos), "nota": nota}

    def historial_quitar(self, carpeta: str) -> dict[str, Any]:
        clave = os.path.normcase(str(carpeta or ""))
        with self._lock:
            self.historial = [
                x for x in self.historial if os.path.normcase(x.get("carpeta", "")) != clave
            ]
            N.guardar_historial(self.historial, self._historial_path)
        return {"ok": True}

    def historial_vaciar(self) -> dict[str, Any]:
        with self._lock:
            self.historial = []
            N.guardar_historial(self.historial, self._historial_path)
        return {"ok": True}

    # ------------------------------------------------------------------
    #  Ajustes, portapapeles y sistema
    # ------------------------------------------------------------------
    def ajustes_guardar(self, parche: dict[str, Any]) -> dict[str, Any]:
        cambio_tema = False
        with self._lock:
            for k, v in (parche or {}).items():
                if k == "guardar" and isinstance(v, list):
                    self.cfg["guardar"] = [c for c in N.TODAS if c in v or c in N.FIJAS]
                elif k == "calidad" and v in N.BACKEND:
                    self.cfg["calidad"] = v
                    self.calidad = v
                elif k == "tema" and v in ("claro", "oscuro", "sistema"):
                    self.cfg["tema"] = v
                    cambio_tema = True
                elif k in ("abrir", "pulir", "zotero", "doi_internet", "figuras"):
                    self.cfg[k] = bool(v)
                elif k == "destino":
                    self.cfg["destino"] = str(v or "")
                    self.b_al_dia = False
            N.guardar_cfg(self.cfg, self._config_path)
            tema_eff = N.tema_efectivo(self.cfg)
            cfg_copia = dict(self.cfg)
        if cambio_tema and self._on_theme_change:
            try:
                self._on_theme_change(tema_eff)
            except Exception:
                pass
        self._emitir_convertir()
        return {"ok": True, "cfg": cfg_copia, "tema_efectivo": tema_eff}

    def elegir_destino(self) -> dict[str, Any]:
        if self._window is None or not self._dialog_lock.acquire(blocking=False):
            return {"ok": False, "ocupado": True}
        try:
            import webview

            inicial = self.cfg.get("destino") or str(Path.home())
            res = self._window.create_file_dialog(
                _dialog_constant(webview, "FOLDER", "FOLDER_DIALOG"),
                directory=inicial,
            )
            rutas = _normalize_dialog_result(res)
        finally:
            self._dialog_lock.release()
        if not rutas:
            return {"ok": True, "destino": self.cfg.get("destino", "")}
        carpeta = rutas[0]
        self.ajustes_guardar({"destino": carpeta})
        return {"ok": True, "destino": carpeta, "destino_corto": N.corto(carpeta)}

    def copiar_texto(self, texto: str) -> dict[str, Any]:
        ok = _copiar_portapapeles_win(str(texto or ""))
        return {"ok": True, "copiado_win": ok}

    def copiar_md_archivo(self, md_ruta: str) -> dict[str, Any]:
        p = Path(str(md_ruta or ""))
        if not p.is_file():
            return {"ok": False, "error": "No se encontró el archivo Markdown."}
        texto = p.read_text(encoding="utf-8", errors="replace")
        ok = _copiar_portapapeles_win(texto)
        return {"ok": True, "copiado_win": ok, "texto": texto}

    def copiar_cita_app(self) -> dict[str, Any]:
        ok = _copiar_portapapeles_win(N.CITA_APA)
        return {"ok": True, "copiado_win": ok, "texto": N.CITA_APA}

    def abrir_ruta(self, ruta: str) -> dict[str, Any]:
        p = Path(str(ruta or ""))
        if not str(ruta) or not p.exists():
            return {"ok": False, "error": "Esa carpeta o archivo ya no existe."}
        try:
            os.startfile(str(p))
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}
