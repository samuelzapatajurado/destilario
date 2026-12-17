#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Destilario · motor de conversión

Localiza el entorno del motor MinerU 4, lanza la conversión por subproceso,
prueba la cascada de calidades, divide libros largos por partes y guarda el
resultado preparado para IA y Obsidian.
"""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from destilario import APP_NAME, __version__, partes, pulido

PARTE_MINIMA = 10       # paginas: una parte que no cabe se parte en dos hasta este tamano
# 1455: Windows sin memoria virtual (RAM + archivo de paginacion), al cargar el modelo (2026-10-18).
_RE_SIN_MEMORIA = re.compile(r"MemoryError|out of memory|OutOfMemory|os error 1455|archivo de paginaci|paging file is too small", re.I)

APP = APP_NAME
VERSION = __version__

EXTENSIONES = {".pdf", ".png", ".jpg", ".jpeg", ".docx", ".pptx", ".xlsx"}

# Backends de mas a menos exigente en VRAM.
BACKENDS = {
    "Automatico (recomendado)": None,
    "Maxima calidad  ·  8 GB VRAM": "advanced",
    "Equilibrado  ·  ~7 GB VRAM": "standard",
    "Liviano  ·  funciona siempre": "basic",
}
# Calidades de MinerU 4. Con la version 3 se llamaban hybrid-auto-engine,
# vlm-auto-engine y pipeline (hasta el 2026-12-14): esos nombres siguen en el
# historial y en los .md de antes.
CASCADA = ["advanced", "standard", "basic"]

# La causa real de un fallo viene dentro de un JSON larguisimo en la ultima
# linea del motor ("error": "..."). Recortar esa linea a 120 caracteres la
# dejaba fuera, y el registro solo mostraba el identificador de la tarea.
_RE_ERROR = re.compile(r'"error":\s*"([^"]+)"')

# ----------------------------------------------------------------------
#  Que se guarda de la salida de MinerU
#
#  MinerU emite nueve archivos por documento. Para leer, preparar clase y
#  citar fuentes solo hacen falta estos cuatro:
#
#    <nombre>.md                 el texto
#    images/                     las figuras extraidas
#    <nombre>_content_list.json  el texto por bloques CON numero de pagina,
#                                que es lo que permite citar "p. 34"
#    <nombre>_layout.pdf         el PDF con recuadros y el orden de lectura
#                                numerado: para ver por que salio mal algo
#
#  Los otros cinco (middle, model, content_list_v2, origin, span) son
#  material para construir software encima de MinerU. content_list_v2 la
#  propia documentacion lo marca como version de desarrollo sujeta a
#  cambios, y origin es una copia literal del PDF de entrada.
#
#  Los sufijos van sin el nombre del documento, que durante el proceso es
#  siempre "d" (el truco de nombre corto para no pasarse de MAX_PATH).
# ----------------------------------------------------------------------
SUFIJOS_UTILES = {"", "_content_list", "_layout"}


def tramos_de(total, rango=None):
    """Que paginas convertir y en cuantas partes: [(desde, hasta)], desde 0 y
    hasta excluida, en la numeracion del PDF entero.

    rango es (primera, ultima) contando desde 1, como lo escribe la persona
    ("de la 41 a la 60"), o None para todas. Una ultima mas alla del final se
    queda en la ultima pagina. Si el rango no toca ninguna pagina, ValueError.
    Un tramo de UMBRAL paginas o mas se parte igual que un documento largo.
    """
    if not total:
        return [(0, 0)]
    a, b = 0, total
    if rango:
        primera, ultima = int(rango[0]), int(rango[1])
        if primera < 1 or ultima < primera or primera > total:
            raise ValueError(f"El documento tiene {total} páginas: no se puede convertir "
                             f"de la {primera} a la {ultima}.")
        a, b = primera - 1, min(ultima, total)
    if b - a >= partes.UMBRAL:
        return [(a + x, a + y) for x, y in partes.tramos(b - a)]
    return [(a, b)]


def correr_paginas(carpeta: Path, desde: int):
    """Suma desde a cada page_idx del _content_list.json de una conversion.

    Al convertir un tramo, el motor numera sus paginas desde 0: la 41 del libro
    sale como la 1. Con esto vuelve a ser la 41, que es la que se cita y la que
    marca el pulido. Es lo mismo que hace mineru_partes.unir con cada parte."""
    if not desde:
        return
    for lista in Path(carpeta).glob("*_content_list.json"):
        bloques = json.loads(lista.read_text(encoding="utf-8"))
        for b in bloques:
            if isinstance(b, dict) and isinstance(b.get("page_idx"), int):
                b["page_idx"] += desde
        lista.write_text(json.dumps(bloques, ensure_ascii=False, indent=4), encoding="utf-8")


def vale_la_pena(rel: Path, sufijos=None) -> bool:
    """Decide si un archivo de la salida del motor se guarda o se descarta."""
    if rel.parts[0] == "images":
        return True
    stem = rel.stem
    if not stem.startswith("d"):
        # Nombre que no esperabamos: mejor conservarlo que perderlo
        return True
    permitidos = SUFIJOS_UTILES if sufijos is None else sufijos
    return stem[1:] in permitidos


def nombre_de_salida(stem: str) -> str:
    """Nombre de la carpeta y de los archivos de salida de un documento.

    Windows no admite carpetas cuyo nombre termine en espacio o en punto: al
    crearlas se los quita sin avisar. "Articulo .pdf" (con un espacio antes de
    la extension) creaba la carpeta "Articulo" y luego intentaba escribir
    dentro de "Articulo ", que no existe: el documento se convertia bien y se
    perdia al guardar, dejando la carpeta vacia (visto el 2026-10-11).
    """
    return stem.rstrip(" .") or "documento"


def carpeta_vacia(ruta: Path) -> bool:
    """Una carpeta sin nada dentro se puede reutilizar: no hay nada del usuario
    que pisar. Es lo que dejaba el fallo de arriba."""
    try:
        return ruta.is_dir() and not any(ruta.iterdir())
    except OSError:
        return False

CONFIG = Path(os.environ.get("APPDATA", Path.home())) / "Destilario" / "config.json"

# Evita que se abra la ventana negra de consola al llamar a mineru
SIN_CONSOLA = 0
if sys.platform == "win32":
    SIN_CONSOLA = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


# ----------------------------------------------------------------------
#  Configuracion persistente
# ----------------------------------------------------------------------
def cargar_config():
    try:
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    except Exception:
        return {}


def guardar_config(datos):
    try:
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        CONFIG.write_text(json.dumps(datos, indent=2), encoding="utf-8")
    except Exception:
        pass


# ----------------------------------------------------------------------
#  Localizar el motor de MinerU
# ----------------------------------------------------------------------
def _con_consola(py: Path) -> Path:
    """pythonw.exe sirve para la ventana, pero para lanzar el motor y leerle
    la salida por tuberia usamos python.exe si esta al lado."""
    if py.name.lower() == "pythonw.exe":
        alt = py.with_name("python.exe")
        if alt.exists():
            return alt
    return py


_MOTOR_CACHE = None
_CUDA_CACHE = None


def _hay_cuda() -> bool:
    """Dice si el motor puede usar la GPU de verdad.

    Cada backend de GPU tarda ~30 s en rendirse cuando no hay CUDA, asi que la
    cascada por defecto malgastaba alrededor de un minuto en CADA documento
    antes de llegar a "pipeline", que es el que acaba funcionando. Se pregunta
    una sola vez por sesion.
    """
    global _CUDA_CACHE
    if _CUDA_CACHE is not None:
        return _CUDA_CACHE
    _CUDA_CACHE = False
    base = comando_mineru()
    if base and len(base) > 1:
        try:
            r = subprocess.run(
                [base[0], "-c", "import torch; print(torch.cuda.is_available())"],
                capture_output=True, text=True, timeout=180, creationflags=SIN_CONSOLA,
            )
            _CUDA_CACHE = r.stdout.strip().endswith("True")
        except Exception:
            _CUDA_CACHE = False
    return _CUDA_CACHE


def entorno_motor(py: str) -> dict:
    """Variables de entorno con las que se lanza el motor.

    En Windows, las calidades advanced y standard usan lmdeploy con turbomind, y
    turbomind no arranca sin CUDA_PATH ("Can not find $env:CUDA_PATH"): solo la
    usa para localizar las DLL de CUDA. No hace falta instalar el CUDA Toolkit,
    porque el torch del entorno trae esas mismas DLL en torch\\lib. Se le apunta
    ahi, solo para el proceso del motor y solo si el equipo no tiene ya un
    CUDA_PATH propio. Sin esto, las dos fallaban siempre y la cascada caia
    a la liviana (comprobado 2026-09-17).
    """
    env = dict(os.environ)
    if sys.platform == "win32" and not env.get("CUDA_PATH"):
        torch_dir = Path(py).parent.parent / "Lib" / "site-packages" / "torch"
        if any((torch_dir / "lib").glob("cudart64_*.dll")):
            env["CUDA_PATH"] = str(torch_dir)
    return env


def _puede_importar_mineru(py: Path) -> bool:
    """Comprueba que ese interprete tenga MinerU 4 instalado de verdad.

    Antes bastaba con que el ejecutable existiera, y eso no dice nada: un python
    puede existir y no tener el paquete. Es la comprobacion que faltaba.
    """
    try:
        r = subprocess.run(
            [str(py), "-c", "import importlib.metadata as m, sys; "
                            "sys.exit(not m.version('mineru').startswith('4.'))"],
            capture_output=True, timeout=60, creationflags=SIN_CONSOLA,
        )
        return r.returncode == 0
    except Exception:
        return False


def comando_mineru():
    """Devuelve el comando para invocar MinerU, como lista de argumentos.

    Es el python del entorno con mineru_v4.py, que convierte con MinerU 4 y
    deja los archivos como los esperan las apps. No se usa mineru.exe: pip lo
    genera sin firma digital y Windows lo bloquea a ratos (error 4551).
    """
    global _MOTOR_CACHE
    if _MOTOR_CACHE is not None:
        return list(_MOTOR_CACHE)

    pythons = []

    env_venv = os.environ.get("DESTILARIO_ENTORNO") or os.environ.get("MINERU_ENTORNO")
    if env_venv:
        pythons.append(Path(env_venv) / "Scripts" / "python.exe")

    # 1. Lo que anoto el instalador en motor.txt
    pkg = Path(__file__).resolve().parent
    raiz = pkg.parent
    for carpeta in (raiz, raiz.parent, raiz.parent / "Destilario", raiz.parent / "_MinerU"):
        motor_txt = carpeta / "motor.txt"
        if motor_txt.exists():
            try:
                pythons.append(Path(motor_txt.read_text(encoding="utf-8").strip()))
            except Exception:
                pass

    # 2. La ruta por defecto
    pythons.append(Path(r"C:\Herramientas\mineru4\.venv\Scripts\python.exe"))

    # 3. Ultimo recurso: el python desde el que corre esta ventana.
    pythons.append(Path(sys.executable))

    for py in pythons:
        try:
            if py and py.exists() and _puede_importar_mineru(_con_consola(py)):
                _MOTOR_CACHE = [str(_con_consola(py)), str(pkg / "mineru_v4.py")]
                return list(_MOTOR_CACHE)
        except Exception:
            continue
    return None


# ----------------------------------------------------------------------
#  Motor de conversion (corre en un hilo aparte)
# ----------------------------------------------------------------------
class Conversor(threading.Thread):
    def __init__(self, documentos, destino, backend, avisos, cancelar,
                 solo_utiles=True, figuras=False, rangos=None, sufijos_utiles=None,
                 pulir=False, sobra_bloques=False, version="", zotero=False,
                 internet=False):
        super().__init__(daemon=True)
        self.documentos = documentos
        self.destino = Path(destino)
        self.backend = backend
        # Solo algunas paginas de un PDF, por ejemplo un capitulo de un libro:
        # {ruta del documento: (primera, ultima)}, contando desde 1 (2026-10-29).
        self.rangos = {str(k): v for k, v in (rangos or {}).items()}
        # Transcribir lo que dicen las figuras y los graficos. La liviana no puede.
        self.figuras = figuras
        self.avisos = avisos           # cola hacia la interfaz
        self.cancelar = cancelar       # threading.Event
        self.solo_utiles = solo_utiles
        self.sufijos_utiles = set(SUFIJOS_UTILES if sufijos_utiles is None else sufijos_utiles)
        self.pulir = pulir
        self.sobra_bloques = sobra_bloques
        self.version = version
        self.zotero = zotero
        self.internet = internet
        self._causas = []
        self._intento_vivo = False
        self.proceso = None

    def aviso(self, tipo, **datos):
        if tipo == "log":
            t = datos.get("texto", "").strip()
            if t.startswith("probando:"):
                self._intento_vivo = True
            elif t.startswith("no funciono (") or t.startswith("termino sin") \
                    or t.startswith("error al lanzar"):
                self._intento_vivo = False
                self._causas.append(t[13:-1] if t.startswith("no funciono (") else t)
        self.avisos.put({"tipo": tipo, **datos})

    def matar_proceso(self):
        """Mata el arbol completo de procesos, no solo el padre.

        MinerU 3.x levanta un servidor interno propio como proceso hijo. Si solo
        matamos al padre, el hijo sigue vivo consumiendo VRAM y ademas mantiene
        abierta la tuberia de salida, con lo que el hilo lector se queda colgado
        para siempre y el boton Cancelar no hace nada visible.
        """
        p = self.proceso
        if not p or p.poll() is not None:
            return
        try:
            if sys.platform == "win32":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)],
                               capture_output=True, creationflags=SIN_CONSOLA)
            else:
                os.killpg(os.getpgid(p.pid), signal.SIGKILL)
        except Exception:
            pass
        try:
            p.kill()
        except Exception:
            pass

    def correr_mineru(self, origen, salida, backend):
        base = comando_mineru()
        if not base:
            self.aviso("log", texto="No se encuentra el motor de MinerU.", nivel="error")
            return False

        cmd = base + ["-p", str(origen), "-o", str(salida), "-b", backend]
        if not self.figuras:
            cmd.append("--sin-figuras")

        self.aviso("log", texto=f"   probando: {backend}")
        self._ultimo_fallo = ""
        extra = {}
        if sys.platform == "win32":
            extra["creationflags"] = SIN_CONSOLA
        else:
            # Grupo propio, para poder matar el arbol entero al cancelar
            extra["start_new_session"] = True

        ultimas = []
        causa = None
        try:
            self.proceso = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=entorno_motor(base[0]),
                **extra,
            )
            try:
                for linea in self.proceso.stdout:
                    if self.cancelar.is_set():
                        self.matar_proceso()
                        return False
                    linea = linea.strip()
                    if linea:
                        ultimas.append(linea)
                        ultimas = ultimas[-4:]
                        m = _RE_ERROR.search(linea)
                        if m:
                            causa = m.group(1)
            except (ValueError, OSError):
                # La tuberia se cerro porque cancelamos: es lo esperado
                pass
            self.proceso.wait()
        except Exception as e:
            self.aviso("log", texto=f"   error al lanzar: {e}", nivel="error")
            return False

        if self.cancelar.is_set():
            return False

        if self.proceso.returncode != 0:
            self._ultimo_fallo = " | ".join(ultimas + [causa or ""])
            pista = causa or (ultimas[-1][:120] if ultimas else "sin detalle")
            self.aviso("log", texto=f"   no funciono ({pista})", nivel="aviso")
            return False

        if not any(Path(salida).rglob("*.md")):
            self.aviso("log", texto="   termino sin generar Markdown", nivel="aviso")
            return False

        return True

    def _backends(self):
        """Los motores a probar, en orden. Elegido uno, solo ese: si no cabe en la
        memoria, el documento se parte en pedazos mas chicos en vez de bajar de
        calidad (2026-10-18). En automatico, la cascada; tambien ahi se parte
        primero, y solo se baja de calidad si ni PARTE_MINIMA paginas caben.
        Sin CUDA solo puede ir la liviana (asi estuvo hasta 2026-09-17)."""
        backends = [self.backend] if self.backend else list(CASCADA)
        if not _hay_cuda() and any(b != "basic" for b in backends):
            self.aviso("log", texto="   (sin CUDA disponible: se omiten los backends de GPU)")
            backends = ["basic"]
        return backends

    @staticmethod
    def _raiz(salida: Path) -> Path:
        """mineru_v4.py deja out/<nombre>/<calidad>/... Se baja un nivel siempre
        que dentro solo haya una carpeta."""
        raices = [x for x in salida.iterdir() if x.is_dir()]
        raiz = raices[0] if len(raices) == 1 else salida
        hijos = list(raiz.iterdir())
        if len(hijos) == 1 and hijos[0].is_dir() and hijos[0].name != "images":
            raiz = hijos[0]
        return raiz

    def _tramo(self, doc, a, b, total, backends, tmp):
        """Convierte las paginas [a, b) del PDF: [(carpeta de MinerU, a, motor)], o
        None. Si no cabe en la memoria, la parte en dos con el mismo motor."""
        for i, backend in enumerate(backends):
            if self.cancelar.is_set():
                return None
            lugar = tmp / f"t{a:04d}_{b:04d}_{i}"
            lugar.mkdir(parents=True)
            # Nombre corto: Windows corta las rutas en 260 caracteres y MinerU
            # trabaja en carpetas temporales muy anidadas.
            corto = lugar / ("d" + doc.suffix.lower())
            if (a, b) == (0, total) or not total:
                shutil.copy2(doc, corto)
            else:
                partes.extraer(doc, a, b, corto)
            salida = lugar / "out"
            salida.mkdir()
            if self.correr_mineru(corto, salida, backend):
                return [(self._raiz(salida), a, backend)]
            if self.cancelar.is_set():
                return None
            if total and b - a > PARTE_MINIMA and _RE_SIN_MEMORIA.search(getattr(self, "_ultimo_fallo", "")):
                medio = a + (b - a) // 2
                self.aviso("log", texto=f"   las páginas {a + 1} a {b} no cupieron en la memoria: "
                                        f"las parto en dos ({a + 1} a {medio} y {medio + 1} a {b})")
                izquierda = self._tramo(doc, a, medio, total, backends[i:], tmp)
                if izquierda is None:
                    return None
                derecha = self._tramo(doc, medio, b, total, backends[i:], tmp)
                return None if derecha is None else izquierda + derecha
        return None

    def convertir_uno(self, doc: Path):
        backends = self._backends()
        total = partes.contar_paginas(doc) if doc.suffix.lower() == ".pdf" else 0
        rango = self.rangos.get(str(doc))
        if rango and not total:
            self.aviso("log", texto="   no pude leer cuántas páginas tiene: lo convierto entero",
                       nivel="aviso")
            rango = None
        try:
            tramos = tramos_de(total, rango)
        except ValueError as e:
            self.aviso("log", texto=f"   error al lanzar: {e}", nivel="error")
            return None
        # Primera y ultima pagina convertidas, contando desde 1 (None si es el documento entero)
        paginas = (tramos[0][0] + 1, tramos[-1][1]) if rango else None
        if paginas:
            self.aviso("log", texto=f"   solo las páginas {paginas[0]} a {paginas[1]} (de {total})")
        if len(tramos) > 1:
            largo = tramos[-1][1] - tramos[0][0]
            self.aviso("log", texto=f"   documento largo ({largo} páginas): lo convierto en {len(tramos)} "
                                    f"partes y las uno")

        with tempfile.TemporaryDirectory(prefix="mnru_") as tmp:
            tmp = Path(tmp)
            hechos = []
            for k, (a, b) in enumerate(tramos, 1):
                if len(tramos) > 1:
                    self.aviso("log", texto=f"   parte {k} de {len(tramos)}: páginas {a + 1} a {b}")
                res = self._tramo(doc, a, b, total, backends, tmp)
                if not res:
                    return None
                hechos += res
            # La calidad del documento es la mas baja que se haya usado en alguna parte.
            logrado = max((x[2] for x in hechos), key=lambda x: CASCADA.index(x) if x in CASCADA else 0)

            # NUNCA se borra una carpeta del usuario. doc.stem viene del nombre
            # del documento, asi que "Informe.pdf" apuntaba a una carpeta "Informe"
            # que podia ser suya y no de una conversion previa: el rmtree se la
            # llevaba entera y sin preguntar. Si el nombre esta ocupado, se escribe
            # al lado con sufijo.
            nombre = nombre_de_salida(doc.stem)
            if paginas:
                # Dos capitulos del mismo libro no deben chocar
                nombre += f" p{paginas[0]}-{paginas[1]}"
            final = self.destino / nombre
            if final.exists() and not carpeta_vacia(final):
                n = 2
                while (self.destino / f"{nombre}_{n}").exists():
                    n += 1
                final = self.destino / f"{nombre}_{n}"
                self.aviso("log", texto=f"   (ya existia {nombre}: se guarda en {final.name})")
            final.mkdir(parents=True, exist_ok=True)

            if len(hechos) > 1:
                # Por partes se guardan los archivos que se pueden unir: el .md,
                # el content_list (con la pagina del libro), el layout.pdf y las figuras.
                md = partes.unir([(raiz, a) for raiz, a, _ in hechos], final, nombre)
                self.aviso("log", texto=f"   unidas las {len(hechos)} partes")
                return {"md": md, "carpeta": final, "backend": logrado, "paginas": paginas}

            raiz = hechos[0][0]
            descartados = 0
            for item in raiz.rglob("*"):
                if not item.is_file():
                    continue
                rel = item.relative_to(raiz)
                if self.solo_utiles and not vale_la_pena(rel, self.sufijos_utiles):
                    descartados += 1
                    continue
                destino_item = final / rel
                destino_item.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, destino_item)

            if descartados:
                self.aviso("log",
                           texto=f"   ({descartados} archivos auxiliares descartados)")

            # Devolvemos el nombre real a los archivos (venian como d.md, d_middle.json)
            md = None
            for item in sorted(final.rglob("*")):
                if not item.is_file():
                    continue
                if item.stem == "d" or item.stem.startswith("d_"):
                    nuevo = item.with_name(nombre + item.stem[1:] + item.suffix)
                    if not nuevo.exists():
                        item.rename(nuevo)
                        item = nuevo
                if item.suffix.lower() == ".md" and md is None:
                    md = item

            # Un tramo suelto sale numerado desde 0: se le devuelve la pagina del libro.
            correr_paginas(final, hechos[0][1])
            return {"md": md, "carpeta": final, "backend": logrado, "paginas": paginas}

    def _preparar(self, doc, res):
        """Prepara el .md para IA y Obsidian sin tumbar nunca una conversión buena."""
        nombres = {"advanced": "máxima calidad", "standard": "calidad equilibrada",
                   "basic": "calidad liviana"}
        try:
            backend = res["backend"]
            r = pulido.pulir(
                res["carpeta"], origen=doc.name, pdf=doc,
                calidad=f"{nombres.get(backend, '')} ({backend})".strip(),
                version=self.version, fecha=time.strftime("%Y-%m-%d"),
                zotero=self.zotero, internet=self.internet,
                tramo=res.get("paginas"),
            )
            if r["hecho"]:
                self.aviso("log", texto=f"   preparado para IA: {pulido.resumen(r)}")
                if Path(r["carpeta"]) != Path(res["carpeta"]):
                    self.aviso("log", texto=f"   guardado como: {Path(r['carpeta']).name}")
                res["carpeta"], res["md"] = r["carpeta"], r["md"]
            else:
                self.aviso("log", texto=f"   sin preparar para IA: {r['motivo']}", nivel="aviso")
        except Exception as e:
            self.aviso("log", texto=f"   sin preparar para IA: {e}", nivel="aviso")
        if self.sobra_bloques:
            for f in Path(res["carpeta"]).glob("*_content_list.json"):
                try:
                    f.unlink()
                except OSError:
                    pass

    def run(self):
        total = len(self.documentos)
        hechos = 0

        for i, doc in enumerate(self.documentos, 1):
            if self.cancelar.is_set():
                break

            self._causas = []
            self._intento_vivo = False
            self.aviso("progreso", indice=i - 1, total=total, nombre=doc.name)
            self.aviso("log", texto=f"[{i}/{total}] {doc.name}")
            self.aviso("estado", indice=i - 1, estado="trabajando")

            al_guardar = False
            try:
                res = self.convertir_uno(doc)
            except Exception as e:
                res = None
                al_guardar = self._intento_vivo
                self._causas.append(str(e))
                self.aviso("log", texto=f"   error inesperado: {e}", nivel="error")

            if self.cancelar.is_set():
                self.aviso("estado", indice=i - 1, estado="pendiente")
                break

            if res:
                hechos += 1
                if self.pulir:
                    self._preparar(doc, res)
                self.aviso("estado", indice=i - 1, estado="listo",
                           md=str(res["md"]) if res["md"] else "",
                           carpeta=str(res["carpeta"]),
                           backend=res["backend"],
                           causas=list(self._causas))
                self.aviso("log", texto=f"   listo  ({res['backend']})", nivel="ok")
            else:
                self.aviso("estado", indice=i - 1, estado="fallo",
                           al_guardar=al_guardar,
                           causa=self._causas[-1] if self._causas else "")
                self.aviso("log", texto="   no se pudo convertir", nivel="error")

        self.aviso("fin", hechos=hechos, total=total,
                   cancelado=self.cancelar.is_set())
