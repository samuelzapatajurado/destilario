# -*- coding: utf-8 -*-
"""Núcleo compartido de Destilario: rutas, migración, configuración, historial y metadatos.

No depende de ninguna interfaz gráfica: puede importarse desde WebView2, consola y pruebas.
"""
from datetime import datetime, timedelta
import html
import json
import os
from pathlib import Path
import re
import shutil
import sys
import unicodedata

from destilario import APP_ID, APP_NAME, __version__
from destilario import pulido

TITULO = APP_NAME
ID_APP = APP_ID
VERSION = __version__

AQUI = Path(__file__).resolve().parent.parent
APPDATA_BASE = Path(os.environ.get("APPDATA", Path.home()))
LOCALAPPDATA_BASE = Path(os.environ.get("LOCALAPPDATA", Path.home()))

DATOS_DIR = APPDATA_BASE / APP_NAME
DATOS_LOCALES = LOCALAPPDATA_BASE / APP_NAME
DATOS_ANTERIORES = APPDATA_BASE / "MinerU"

CONFIG = DATOS_DIR / "config.json"
HISTORIAL = DATOS_DIR / "historial.json"
INDICE = DATOS_DIR / "biblioteca.db"
ERROR_LOG = DATOS_DIR / "error.log"

TOPE_HISTORIAL = 2000
TOPE_VISIBLE = 300

CALIDADES = [
    ("auto", "Automática (recomendada)"),
    ("maxima", "Máxima"),
    ("equilibrada", "Equilibrada"),
    ("liviana", "Liviana"),
]
BACKEND = {"auto": None, "maxima": "advanced", "equilibrada": "standard", "liviana": "basic"}
NOMBRE_CALIDAD = {
    "auto": "automática",
    "maxima": "máxima",
    "equilibrada": "equilibrada",
    "liviana": "liviana",
}
NOMBRE_BACKEND = {
    "advanced": "máxima calidad",
    "standard": "calidad equilibrada",
    "basic": "calidad liviana",
}
DETALLE_CALIDAD = {
    "auto": "Empieza por la mejor y baja sola si la tarjeta gráfica no alcanza.",
    "maxima": "Tablas y fórmulas más limpias. Usa casi toda la memoria de la tarjeta gráfica.",
    "equilibrada": "Algo menos de memoria, pero a veces parte palabras o pierde celdas de las tablas.",
    "liviana": "Funciona siempre, incluso sin tarjeta gráfica. Puede pegar palabras dentro de las tablas.",
}

TEMAS = [("claro", "Claro"), ("oscuro", "Oscuro"), ("sistema", "Predeterminado")]

# clave, sufijo del archivo, título, explicación, entra en "lo útil", fijo (se guarda siempre)
SALIDAS = [
    (
        "md",
        "",
        "Texto en Markdown (.md)",
        "El documento destilado. Es lo que lees o le pasas a una IA.",
        True,
        True,
    ),
    (
        "figuras",
        None,
        "Figuras (carpeta images)",
        "Las figuras y tablas recortadas que el texto enlaza.",
        True,
        True,
    ),
    (
        "paginas",
        "_content_list",
        "Texto con número de página (.json)",
        "Cada párrafo con su página. Sirve para citar «p. 34», para la Biblioteca y para Verificar.",
        True,
        False,
    ),
    (
        "diagnostico",
        "_layout",
        "PDF de diagnóstico",
        "Tu PDF con recuadros que muestran qué detectó el motor y en qué orden lo leyó.",
        True,
        False,
    ),
    (
        "original",
        "_origin",
        "Copia del original (.pdf)",
        "Una copia idéntica del PDF que convertiste.",
        False,
        False,
    ),
    (
        "analisis",
        "_middle",
        "Análisis interno (.json)",
        "Todo lo que el motor calculó. Sirve para programar encima.",
        False,
        False,
    ),
    (
        "bloques2",
        "_content_list_v2",
        "Texto por bloques, versión 2 (.json)",
        "Otro formato del texto por bloques emitido por el motor.",
        False,
        False,
    ),
]
TODAS = [s[0] for s in SALIDAS]
UTILES = [s[0] for s in SALIDAS if s[4]]
FIJAS = [s[0] for s in SALIDAS if s[5]]

AUTOR = "Samuel Zapata Jurado"
AUTOR_FILIACION = (
    "Psicólogo clínico, Mente con Ciencia\n"
    "Docente investigador, UNIMINUTO (Seccional Bello)\n"
    "Docente e investigador, Universidad EAFIT"
)
LICENCIA = "Apache 2.0"
CITA_APA = (
    f"Zapata-Jurado, S. (2026). {APP_NAME}: aplicación de escritorio 100 % local "
    f"para convertir documentos a Markdown, gestionar una biblioteca citable y "
    f"verificar citas textuales (Versión {VERSION}) [Software de computación]. "
    "Medellín, Colombia."
)
CREDITO_MOTOR = (
    "El motor de conversión subyacente es MinerU (OpenDataLab, MinerU Open Source License), "
    "ejecutado en un entorno aislado. Destilario añade la interfaz de escritorio, la preparación "
    "de Markdown para IA y Obsidian, la integración con Zotero, la Biblioteca local con citas APA "
    "y el verificador de citas."
)

MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]
CALIDAD_CORTA = {
    "advanced": "máxima",
    "standard": "equilibrada",
    "basic": "liviana",
    "hybrid-auto-engine": "máxima",
    "vlm-auto-engine": "equilibrada",
    "pipeline": "liviana",
}

_RE_ETIQUETA = re.compile(r"</?[a-zA-Z][^>]*>")
_RE_ESCAPE = re.compile(r"\\([#_*\[\]()&%$])")


# ----------------------------------------------------------------------
#  Migración automática desde %APPDATA%\MinerU (una sola vez, sin borrar)
# ----------------------------------------------------------------------
def migrar_datos_desde_mineru(
    destino_dir: Path = DATOS_DIR,
    origen_dir: Path = DATOS_ANTERIORES,
) -> list[str]:
    """Copia config.json, historial.json y biblioteca.db desde la carpeta vieja
    de MinerU si todavía no existen en Destilario. Nunca borra el origen."""
    copiados: list[str] = []
    origen_dir = Path(origen_dir)
    destino_dir = Path(destino_dir)
    if not origen_dir.is_dir():
        return copiados
    destino_dir.mkdir(parents=True, exist_ok=True)
    for nombre in ("config.json", "historial.json", "biblioteca.db"):
        src = origen_dir / nombre
        dst = destino_dir / nombre
        if src.is_file() and not dst.exists():
            try:
                shutil.copy2(src, dst)
                copiados.append(nombre)
            except OSError:
                pass
    return copiados


def preparar_proceso() -> None:
    """Ajustes de arranque seguro cuando corre bajo pythonw (sin consola)."""
    for nombre in ("stdout", "stderr"):
        if getattr(sys, nombre) is None:
            setattr(sys, nombre, open(os.devnull, "w", encoding="utf-8"))
    migrar_datos_desde_mineru()


# ----------------------------------------------------------------------
#  Tema de Windows
# ----------------------------------------------------------------------
def tema_de_windows() -> str:
    """Lee si Windows está en modo claro u oscuro."""
    if sys.platform != "win32":
        return "claro"
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        ) as k:
            val, _ = winreg.QueryValueEx(k, "AppsUseLightTheme")
            return "claro" if val else "oscuro"
    except Exception:
        return "claro"


def tema_efectivo(cfg: dict) -> str:
    t = (cfg or {}).get("tema", "sistema")
    return t if t in ("claro", "oscuro") else tema_de_windows()


# ----------------------------------------------------------------------
#  Configuración e historial persistentes
# ----------------------------------------------------------------------
def _leer_json(ruta: Path):
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
        return datos if isinstance(datos, dict) else {}
    except Exception:
        return {}


def _escribir_atomico(ruta: Path, texto: str) -> None:
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(ruta.suffix + ".tmp")
    tmp.write_text(texto, encoding="utf-8")
    os.replace(tmp, ruta)


def cfg_por_defecto() -> dict:
    return {
        "calidad": "auto",
        "abrir": True,
        "destino": "",
        "tema": "sistema",
        "guardar": list(UTILES),
        "pulir": True,
        "zotero": True,
        "doi_internet": False,
        "figuras": True,
        "biblioteca": [],
    }


def cargar_cfg(ruta: Path = CONFIG) -> dict:
    cfg = cfg_por_defecto()
    guardado = _leer_json(ruta)
    cfg.update(guardado)
    cfg["guardar"] = guardar_de(cfg)
    if not isinstance(cfg.get("biblioteca"), list):
        cfg["biblioteca"] = []
    if cfg.get("calidad") not in BACKEND:
        cfg["calidad"] = "auto"
    if cfg.get("tema") not in ("claro", "oscuro", "sistema"):
        cfg["tema"] = "sistema"
    return cfg


def guardar_de(cfg: dict) -> list[str]:
    """Qué archivos se guardan, en el orden de SALIDAS y con los fijos dentro."""
    elegidos = cfg.get("guardar")
    if not isinstance(elegidos, list):
        elegidos = UTILES if cfg.get("solo_utiles", True) else TODAS
    return [c for c in TODAS if c in elegidos or c in FIJAS]


def sufijos_de(claves: list[str]) -> set[str]:
    return {s[1] for s in SALIDAS if s[0] in claves and s[1] is not None}


def guardar_cfg(cfg: dict, ruta: Path = CONFIG) -> None:
    try:
        _escribir_atomico(ruta, json.dumps(cfg, indent=2, ensure_ascii=False))
    except Exception:
        pass


def cargar_historial(ruta: Path = HISTORIAL) -> list[dict]:
    try:
        datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    except Exception:
        return []
    return [e for e in datos if isinstance(e, dict) and e.get("md")] if isinstance(datos, list) else []


def guardar_historial(entradas: list[dict], ruta: Path = HISTORIAL) -> None:
    try:
        _escribir_atomico(ruta, json.dumps(entradas, indent=1, ensure_ascii=False))
    except Exception:
        pass


# ----------------------------------------------------------------------
#  Utilidades de texto, fechas y formato
# ----------------------------------------------------------------------
def limpiar(txt, bordes: bool = True) -> str:
    """Quita del texto las marcas que solo sirven a una máquina."""
    if not isinstance(txt, str):
        return ""
    txt = _RE_ETIQUETA.sub("", txt)
    txt = _RE_ESCAPE.sub(r"\1", html.unescape(txt))
    return txt.strip() if bordes else txt


def sin_tildes(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in t if not unicodedata.combining(c)).lower()


def tamano(n: int) -> str:
    if n >= 104858:
        return f"{n / 1048576:.1f} MB".replace(".", ",")
    return f"{max(1, n // 1024)} KB"


def corto(ruta) -> str:
    """De una ruta larga, lo que importa: la carpeta y la que la contiene."""
    if not ruta:
        return ""
    partes = [x for x in Path(ruta).parts if x.strip("\\/")]
    if len(partes) >= 2:
        return f"{partes[-2]} › {partes[-1]}"
    return str(ruta)


def n_docs(n: int) -> str:
    return f"{n} documento" + ("" if n == 1 else "s")


def explicar(causa: str) -> str:
    """Traduce lo que dijo el motor a algo claro para la persona."""
    c = (causa or "").lower()
    if "cuda_path" in c or "cuda is not available" in c:
        return "El motor no pudo usar la tarjeta gráfica."
    if "out of memory" in c or "memoryerror" in c or "1455" in c:
        return "Faltó memoria en el equipo o en la tarjeta gráfica."
    if "sin generar markdown" in c:
        return "El motor terminó sin producir texto para este archivo."
    if "errno 13" in c or "winerror 5" in c or "permission" in c:
        return "Windows no dio permiso para escribir en la carpeta de destino."
    if "errno 28" in c or "no space" in c:
        return "No queda espacio en el disco."
    if "errno 2" in c or "winerror 3" in c or "no such file" in c:
        return "No se encontró el archivo o la carpeta al guardar."
    if "no se puede convertir de la" in c:
        return causa.split(": ", 1)[-1] if causa.startswith("error al lanzar") else causa
    if c:
        return "El motor no dio una razón clara. El detalle está en el registro."
    return "No quedó registrada la causa. Mira el registro."


def encabezado_md(texto: str) -> dict:
    """Los datos del encabezado YAML que escribe destilario.pulido."""
    m = re.match(r"\A---\n(.*?)\n---\n", texto, flags=re.S)
    datos = {}
    if not m:
        return datos
    for renglon in m.group(1).splitlines():
        clave, _, valor = renglon.partition(":")
        valor = valor.strip()
        if valor.startswith('"'):
            try:
                valor = json.loads(valor)
            except ValueError:
                valor = valor.strip('"')
        datos[clave.strip()] = valor
    return datos


def titulo_de(md, respaldo: str = "") -> str:
    """El título del documento: del encabezado, del primer título sin membrete o respaldo."""
    try:
        with open(md, encoding="utf-8", errors="replace") as f:
            texto = f.read(80_000)
    except OSError:
        return respaldo
    titulo = encabezado_md(texto).get("titulo", "")
    if not titulo:
        cuerpo = re.sub(r"\A---\n.*?\n---\n", "", texto, flags=re.S)
        cuerpo = re.sub(r"<!--.*?-->", "", cuerpo, flags=re.S)
        titulo = ""
        for m in re.finditer(r"^#{1,6}[ \t]+(.+)$", cuerpo[:20_000], flags=re.M):
            t = re.sub(r"(\*\*|__)(.+?)\1", r"\2", limpiar(m.group(1))).strip("*_ ")
            if t and not pulido.es_membrete(t):
                titulo = t
                break
    titulo = " ".join(str(titulo).split())
    return (titulo[:240] if titulo else "") or respaldo


def fecha_de(e: dict):
    try:
        return datetime.fromisoformat(e.get("fecha", ""))
    except (TypeError, ValueError):
        return None


def grupo_de(f, hoy) -> str:
    if f is None:
        return "Sin fecha"
    d = f.date()
    if d == hoy:
        return "Hoy"
    if d == hoy - timedelta(days=1):
        return "Ayer"
    texto = f"{d.day} de {MESES[d.month - 1]}"
    return texto if d.year == hoy.year else f"{texto} de {d.year}"


def hora(f) -> str:
    if f is None:
        return ""
    h = f.hour % 12 or 12
    return f"{h}:{f.minute:02d} {'a. m.' if f.hour < 12 else 'p. m.'}"


def cuando(f, ahora) -> str:
    if f is None:
        return ""
    seg = (ahora - f).total_seconds()
    if 0 <= seg < 60:
        return "Hace un momento"
    if 0 <= seg < 3600:
        return f"Hace {int(seg // 60)} min"
    return hora(f)


def filtrar_historial(entradas: list[dict], filtro: str) -> list[dict]:
    palabras = sin_tildes(filtro).split()
    if not palabras:
        return list(entradas)
    return [
        e
        for e in entradas
        if all(p in sin_tildes(f"{e.get('titulo', '')} {e.get('origen', '')}") for p in palabras)
    ]


def carpetas_biblioteca(cfg: dict, historial: list[dict], incluir_audiolector: bool = True) -> list[dict]:
    """Devuelve las carpetas rastreadas, distinguiendo automáticas y añadidas."""
    extras = [str(x) for x in (cfg.get("biblioteca") or []) if x]
    extras_norm = {os.path.normcase(x) for x in extras}
    base: list[tuple[str, str]] = []
    dest = str(cfg.get("destino", "")).strip()
    if dest:
        base.append((dest, "Carpeta de destino"))
    if incluir_audiolector:
        audio_conv = AQUI.parent / "Audiolector" / "convertidos"
        if audio_conv.is_dir():
            base.append((str(audio_conv), "Audiolector (convertidos)"))
    for e in historial:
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
                "corto": corto(ruta),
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
                "corto": corto(ruta),
                "origen": "Añadida",
                "extra": True,
                "existe": Path(ruta).is_dir(),
            })
    return salida


def buscar_conversiones_anteriores(destino, existentes: list[dict]) -> list[dict]:
    """Encuentra subcarpetas en destino con rastro de conversión (encabezado del
    motor, _content_list.json o _layout.pdf) que aún no están en el historial."""
    destino = Path(destino or ".")
    ya = {os.path.normcase(x.get("carpeta", "")) for x in existentes}
    nuevos = []
    try:
        carpetas = [c for c in destino.iterdir() if c.is_dir()]
    except OSError:
        carpetas = []
    for c in carpetas:
        if os.path.normcase(str(c)) in ya:
            continue
        md = c / f"{c.name}.md"
        if not md.exists():
            mds = sorted(c.glob("*.md"))
            if not mds:
                continue
            md = mds[0]
        try:
            with open(md, encoding="utf-8", errors="replace") as f:
                datos = encabezado_md(f.read(8000))
            fecha = datetime.fromtimestamp(md.stat().st_mtime)
        except OSError:
            continue
        es_conversion = (
            str(datos.get("motor", "")).startswith(("MinerU", "Destilario"))
            or (c / f"{md.stem}_content_list.json").exists()
            or (c / f"{md.stem}_layout.pdf").exists()
        )
        if not es_conversion:
            continue
        calidad = ""
        m = re.search(
            r"\((advanced|standard|basic|hybrid-auto-engine|vlm-auto-engine|pipeline)\)",
            str(datos.get("calidad", "")),
        )
        if m:
            calidad = m.group(1)
        nuevos.append(
            {
                "titulo": titulo_de(md, c.name),
                "origen": datos.get("origen") or c.name,
                "ruta_origen": "",
                "md": str(md),
                "carpeta": str(c),
                "calidad": calidad,
                "fecha": fecha.isoformat(timespec="seconds"),
            }
        )
    return nuevos


def leer_rango(desde: str, hasta: str, n_paginas: int):
    """Convierte las cadenas (desde, hasta) en tramo válido (a, b) desde 1, o None."""
    n = n_paginas or 0
    try:
        a, b = int(str(desde).strip()), int(str(hasta).strip())
    except ValueError:
        return None
    if n and b > n:
        b = n
    return (a, b) if 1 <= a <= b and (not n or a <= n) else None


def entorno_del_motor() -> Path | None:
    """Localiza el entorno virtual del motor MinerU."""
    env_override = os.environ.get("DESTILARIO_ENTORNO") or os.environ.get("MINERU_ENTORNO")
    if env_override:
        p = Path(env_override)
        if p.exists():
            return p
    try:
        py = Path((AQUI / "motor.txt").read_text(encoding="utf-8").strip())
        if py.exists():
            return py.parent.parent
    except OSError:
        pass
    cand = Path(r"C:\Herramientas\mineru4\.venv")
    return cand if cand.exists() else None
