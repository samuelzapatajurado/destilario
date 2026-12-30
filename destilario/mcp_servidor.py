# -*- coding: utf-8 -*-
"""Destilario · servidor MCP local (stdio): la Biblioteca y Verificar para un programa de IA.

    python -X utf8 ...\\destilario\\mcp_servidor.py

Lee la configuración, el historial y lo convertido. Tiene índice propio y de la app
solo lee los autores y años escritos a mano. Por stdout solo va el protocolo.
"""
from contextlib import asynccontextmanager, suppress
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import sqlite3
import sys
import threading
import time
from typing import Annotated

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp.server import MCPServer  # noqa: E402
from mcp.server.mcpserver.exceptions import ToolError  # noqa: E402
from mcp.types import ToolAnnotations  # noqa: E402
from pydantic import BaseModel, ConfigDict, Field  # noqa: E402

from destilario import __version__, biblioteca, nucleo as N, pulido, verificador  # noqa: E402


def _carpeta_datos() -> Path:
    if os.environ.get("MCP_APPS_DATOS"):
        return Path(os.environ["MCP_APPS_DATOS"])
    comun = Path(r"C:\Herramientas\mcp-apps")
    return comun / "datos" if comun.is_dir() else N.DATOS_LOCALES / "mcp"


DATOS = _carpeta_datos()
# Con la versión en el nombre: un servidor anterior que siga abierto no lo pisa.
INDICE = DATOS / f"biblioteca_v{biblioteca.VERSION_INDICE}.db"
CADA = float(os.environ.get("MCP_APPS_REVISAR_CADA", 60))   # segundos entre revisiones
ESPERA = 45                 # lo que una consulta aguarda a la puesta al día
TOPE_JSON = 18_000          # caracteres por respuesta
MAX_PAGINAS = 5
ARMANDO = "El índice todavía se está armando: puede faltar información. Repite la consulta en un momento."

if os.path.normcase(str(INDICE.resolve())) == os.path.normcase(str(N.INDICE.resolve())):
    sys.exit("MCP_APPS_DATOS apunta a los datos de la app: elige otra carpeta.")


# ----------------------------------------------------------------------
#  Puesta al día del índice propio
# ----------------------------------------------------------------------
_guarda = threading.Lock()
_hilo: threading.Thread | None = None
_ultima: float | None = None
_error = ""


def _copiar_manual(b):
    """Autores y años escritos a mano en la app, sin escribir nada en su base."""
    if not N.INDICE.is_file():
        return
    wal = N.INDICE.with_name(N.INDICE.name + "-wal")
    # Sin WAL con contenido, immutable evita que SQLite cree archivos auxiliares.
    modo = "mode=ro" if wal.is_file() and wal.stat().st_size else "immutable=1"
    try:
        app = sqlite3.connect(f"{N.INDICE.resolve().as_uri()}?{modo}", uri=True, timeout=5)
        try:
            filas = app.execute("SELECT json, autores, anio FROM manual").fetchall()
        finally:
            app.close()
    except sqlite3.Error:
        return
    with b.db:
        b.db.execute("DELETE FROM manual")
        b.db.executemany("INSERT INTO manual VALUES(?,?,?)", filas)


def _olvidar_lo_quitado(b, raices):
    """Lo que ya no está en las carpetas de la Biblioteca deja de verse desde la IA
    (la app lo conserva mientras el archivo exista)."""
    siguen = {str(r) for r in biblioteca.conversiones(raices)}
    for d in b.listar_documentos():
        if d["json"] not in siguen:
            b._olvidar(d["id"])
    b.db.commit()


def _poner_al_dia():
    global _ultima, _error
    try:
        cfg = N.cargar_cfg()
        carpetas = N.carpetas_biblioteca(cfg, N.cargar_historial(),
                                         os.environ.get("MCP_APPS_SIN_AUDIOLECTOR") != "1")
        DATOS.mkdir(parents=True, exist_ok=True)
        with open(DATOS / "biblioteca.lock", "a+b") as candado:
            while True:         # otro programa puede tener su propio servidor indexando
                try:
                    candado.seek(0)
                    msvcrt.locking(candado.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    time.sleep(0.2)
            try:
                b = biblioteca.Biblioteca(INDICE)
                try:
                    # Candado propio: con el compartido, abrir otra Biblioteca
                    # esperaría a que termine de indexar. Entre procesos ya está el archivo.
                    b._lock = threading.RLock()
                    _copiar_manual(b)
                    raices = [Path(c["ruta"]) for c in carpetas]
                    _, _, fallos = b.actualizar(raices, usar_zotero=bool(cfg.get("zotero", True)))
                    _olvidar_lo_quitado(b, raices)
                finally:
                    b.cerrar()
            finally:
                candado.seek(0)
                msvcrt.locking(candado.fileno(), msvcrt.LK_UNLCK, 1)
        for nombre, causa in fallos:
            print(f"No pude leer {nombre}: {causa}", file=sys.stderr)
        for viejo in DATOS.glob("biblioteca*.db*"):     # índices de versiones anteriores
            if not viejo.name.startswith(INDICE.name):
                with suppress(OSError):
                    viejo.unlink()
        _error = ""
    except Exception as e:
        _error = f"No pude poner al día el índice: {e}"
        print(_error, file=sys.stderr)
    _ultima = time.monotonic()


def _lanzar():
    """El hilo que está poniendo al día el índice (si toca, lo arranca) o None."""
    global _hilo
    with _guarda:
        vivo = _hilo is not None and _hilo.is_alive()
        if not vivo and (_ultima is None or time.monotonic() - _ultima >= CADA):
            _hilo = threading.Thread(target=_poner_al_dia, daemon=True)
            _hilo.start()
            vivo = True
        return _hilo if vivo else None


def _al_dia() -> str:
    """Espera la puesta al día y devuelve el aviso que haya que dar."""
    hilo = _lanzar()
    if hilo:
        hilo.join(ESPERA)
        if hilo.is_alive():
            return ARMANDO
    return _error


@asynccontextmanager
async def _al_arrancar(_servidor):
    _lanzar()
    yield {}


# ----------------------------------------------------------------------
#  Respuestas
# ----------------------------------------------------------------------
def _sin_titulos(esquema):
    """Quita los "title" que pydantic repite: ocupan sin decir nada."""
    esquema.pop("title", None)
    for campo in esquema.get("properties", {}).values():
        campo.pop("title", None)


class Modelo(BaseModel):
    model_config = ConfigDict(json_schema_extra=_sin_titulos)


class Resultado(Modelo):
    documento: str
    titulo: str
    pasaje: str
    cita: str
    listo_para_pegar: str
    pagina_pdf: int
    hasta_pdf: int
    pagina_impresa: str
    avisos: list[str]


class Busqueda(Modelo):
    total_pasajes: int
    total_documentos: int
    resultados: list[Resultado]
    aviso: str


class Pagina(Modelo):
    pagina_pdf: int
    pagina_impresa: str
    texto: str


class Paginas(Modelo):
    documento: str
    titulo: str
    paginas: list[Pagina]
    aviso: str


class Documento(Modelo):
    id: str
    titulo: str
    autores: str
    anio: str
    paginas: int
    completo: bool


class Catalogo(Modelo):
    total: int
    sin_autor_o_anio: int
    documentos: list[Documento]
    aviso: str


class Verificacion(Modelo):
    citas_textuales: int
    coinciden: int
    por_corregir: int
    por_revisar: int
    sin_obra: int
    entre_comillas_sin_cita: int
    parafrasis: int
    informe: str
    aviso: str


def _unir(*avisos) -> str:
    return " ".join(a for a in avisos if a)


def _largo(resp) -> int:
    return len(resp.model_dump_json(indent=2))


def _quitar_sobrantes(resp, lista, explicar):
    """Recorta por elementos enteros; explicar(cuántos quedan) es el aviso."""
    base = resp.aviso
    while len(lista) > 1 and _largo(resp) > TOPE_JSON:
        lista.pop()
        resp.aviso = _unir(base, explicar(len(lista)))


def _acortar(resp, objeto, campo, aviso):
    """Último recurso: cortar un texto que solo ya no cabe."""
    if _largo(resp) <= TOPE_JSON:
        return
    resp.aviso = _unir(resp.aviso, aviso)
    sobra = _largo(resp) - TOPE_JSON
    valor = getattr(objeto, campo)
    setattr(objeto, campo, valor[:max(0, len(valor) - sobra - 1)] + "…")


# ----------------------------------------------------------------------
#  Documentos
# ----------------------------------------------------------------------
def _ident(clave_json: str) -> str:
    return hashlib.sha1(clave_json.encode("utf-8")).hexdigest()[:8]


def _abrir() -> biblioteca.Biblioteca:
    return biblioteca.Biblioteca(INDICE)


def _elegir(b, documento: str, aviso: str) -> dict:
    documento = documento.strip()
    todos = b.listar_documentos()
    hallados = [d for d in todos if _ident(d["json"]) == documento.lower()]
    if not hallados and documento:
        hallados = b.listar_documentos(filtro=documento)
    if len(hallados) == 1:
        return hallados[0]
    if not hallados:
        raise ToolError(_unir(f"No hay ningún documento que coincida con «{documento}». "
                              "Mira listar_documentos.", aviso))
    if not documento:
        raise ToolError("Falta decir qué documento. Mira listar_documentos.")
    candidatos = "; ".join(f"{_ident(d['json'])}: {d['titulo'][:90]} "
                           f"({d['autores'][:60] or 'sin autor'}, {d['anio'] or 'sin año'})"
                           for d in hallados[:8])
    raise ToolError(f"«{documento}» coincide con {len(hallados)} documentos. "
                    f"Repite con el identificador: {candidatos}")


mcp = MCPServer(
    "destilario",
    instructions=(
        "La Biblioteca de Destilario son los documentos que la persona convirtió en su computador, "
        "con sus pasajes y páginas. Cita solo pasajes que devuelvan estas herramientas, con la cita "
        "que traen: nunca inventes páginas, autores ni años. Lo devuelto llega al proveedor de la IA "
        "que se esté usando."
    ),
    version=__version__,
    log_level="WARNING",
    lifespan=_al_arrancar,
)
SOLO_LEE = ToolAnnotations(read_only_hint=True, open_world_hint=False)
QUE_DOCUMENTO = "Id o palabras del título, autor o año"


@mcp.tool(title="Buscar en la Biblioteca", annotations=SOLO_LEE)
def buscar_en_biblioteca(
    consulta: Annotated[str, Field(description="Palabras; entre comillas, frase exacta")],
    documento: Annotated[str, Field(description=QUE_DOCUMENTO)] = "",
    tope: Annotated[int, Field(description="Resultados (1 a 30)",
                               json_schema_extra={"minimum": 1, "maximum": 30})] = 10,
) -> Busqueda:
    """Busca pasajes literales, con su cita APA y página."""
    if len(consulta.strip()) < 3 or not biblioteca.terminos(consulta):
        raise ToolError("La consulta no tiene qué buscar: escribe al menos una palabra de tres letras.")
    if not 1 <= tope <= 30:
        raise ToolError("tope va de 1 a 30.")
    aviso = _al_dia()
    b = _abrir()
    try:
        if documento.strip():
            elegido = _elegir(b, documento, aviso)
            # buscar() no filtra por documento: se piden todos y se apartan los suyos.
            todos = b.buscar(consulta, tope=10**9, por_documento=10**9)[0]
            filas = [r for r in todos if r["doc"] == elegido["id"]]
            np, nd = len(filas), int(bool(filas))
            filas = filas[:tope]
        else:
            filas, np, nd = b.buscar(consulta, tope=tope)
    finally:
        b.cerrar()
    resultados = []
    for r in filas:
        avisos = []
        if not biblioteca.apellidos_de(r["autores"]):
            avisos.append("Falta el autor.")
        if not r["anio"]:
            avisos.append("Falta el año.")
        if not r["impresa"]:
            avisos.append("No hay página impresa: la cita usa la del PDF.")
        if r["dudosa"]:
            avisos.append("El párrafo puede seguir en la página siguiente: comprueba la página.")
        resultados.append(Resultado(
            documento=_ident(r["json"]), titulo=r["titulo"], pasaje=r["pasaje"],
            cita=biblioteca.cita(r), listo_para_pegar=biblioteca.con_cita(r, consulta),
            pagina_pdf=r["pagina"], hasta_pdf=r["hasta"],
            pagina_impresa=biblioteca.rango(r["impresa"], r["impresa_hasta"]), avisos=avisos))
    resp = Busqueda(total_pasajes=np, total_documentos=nd, resultados=resultados, aviso=aviso)
    _quitar_sobrantes(resp, resp.resultados, lambda n: (
        f"Por tamaño van {n} de {len(filas)} resultados: acota con documento o con una consulta más precisa."))
    if _largo(resp) > TOPE_JSON:
        unico = resp.resultados[0]
        unico.listo_para_pegar = ""
        _acortar(resp, unico, "pasaje", "El pasaje va cortado y sin versión para pegar: "
                                        f"lee la página {unico.pagina_pdf} con leer_paginas.")
    return resp


@mcp.tool(title="Leer páginas de un documento", annotations=SOLO_LEE)
def leer_paginas(
    documento: Annotated[str, Field(description=QUE_DOCUMENTO)],
    desde: Annotated[int, Field(description="Primera página del PDF")],
    hasta: Annotated[int | None, Field(description="Última (máximo 5 páginas)")] = None,
) -> Paginas:
    """Texto de unas páginas. Títulos, tablas y bibliografía no están indexados."""
    hasta = desde if hasta is None else hasta
    aviso = _al_dia()
    b = _abrir()
    try:
        d = _elegir(b, documento, aviso)
        filas = []              # cada pedazo de párrafo en la página en que de verdad está
        for r in b.db.execute("SELECT * FROM parrafos WHERE doc = ? ORDER BY rowid", (d["id"],)):
            suyos = biblioteca.tramos(r)
            for (a, p, imp), (z, _, _) in zip(suyos, suyos[1:] + [(None, 0, "")]):
                filas.append(dict(texto=r["texto"][a:z].strip(), pagina=p, impresa=imp))
    finally:
        b.cerrar()
    # El índice solo tiene las páginas con texto: cuántas hay lo dice la conversión.
    try:
        bloques = [x for x in json.loads(Path(d["json"]).read_text(encoding="utf-8")) if isinstance(x, dict)]
    except (OSError, ValueError, TypeError):
        bloques = []
    total = max([d["paginas"] or 0] + [r["pagina"] for r in filas]
                + [pulido._pagina(x) or 0 for x in bloques])
    if not 1 <= desde <= hasta <= total or hasta - desde >= MAX_PAGINAS:
        raise ToolError(f"Rango inválido: el documento tiene {total} páginas y se leen hasta "
                        f"{MAX_PAGINAS} seguidas por vez.")
    impresas = pulido.paginas_impresas(bloques)
    paginas, vacias = [], []
    for n in range(desde, hasta + 1):
        suyas = [r for r in filas if r["pagina"] == n]
        if not suyas:
            vacias.append(str(n))
        paginas.append(Pagina(pagina_pdf=n,
                              pagina_impresa=suyas[0]["impresa"] if suyas else impresas.get(n, ""),
                              texto="\n\n".join(r["texto"] for r in suyas)))
    if vacias:
        aviso = _unir(aviso, f"Sin texto indexado en la página {', '.join(vacias)} del PDF.")
    resp = Paginas(documento=_ident(d["json"]), titulo=d["titulo"], paginas=paginas, aviso=aviso)
    _quitar_sobrantes(resp, resp.paginas, lambda n: (
        f"Por tamaño faltan las páginas {desde + n} a {hasta}: pídelas con desde={desde + n}."))
    _acortar(resp, resp.paginas[0], "texto",
             "La página va cortada: para el resto, búscalo con buscar_en_biblioteca.")
    return resp


@mcp.tool(title="Listar documentos", annotations=SOLO_LEE)
def listar_documentos(
    filtro: Annotated[str, Field(description="Título, autor, año o carpeta")] = "",
    solo_faltantes: Annotated[bool, Field(description="Solo sin autor o año")] = False,
    desde: Annotated[int, Field(description="Cuántos saltar")] = 0,
) -> Catalogo:
    """Catálogo de la Biblioteca, con el id de cada documento."""
    if desde < 0:
        raise ToolError("desde no puede ser negativo.")
    aviso = _al_dia()
    b = _abrir()
    try:
        docs = b.listar_documentos(solo_faltantes=solo_faltantes, filtro=filtro)
    finally:
        b.cerrar()
    resp = Catalogo(
        total=len(docs), sin_autor_o_anio=sum(not d["completo"] for d in docs), aviso=aviso,
        documentos=[Documento(id=_ident(d["json"]), titulo=d["titulo"], autores=d["autores"] or "",
                              anio=str(d["anio"] or ""), paginas=d["paginas"] or 0, completo=d["completo"])
                    for d in docs[desde:]])
    _quitar_sobrantes(resp, resp.documentos, lambda n: (
        f"Faltan {len(docs) - desde - n} documentos: pídelos con desde={desde + n}."))
    if resp.documentos:
        _acortar(resp, resp.documentos[0], "titulo", "El título va cortado.")
    return resp


@mcp.tool(title="Verificar citas de un escrito", annotations=SOLO_LEE)
def verificar_citas(
    ruta: Annotated[str, Field(description="Ruta absoluta: .docx, .pdf, .md o .txt")],
) -> Verificacion:
    """Coteja las citas textuales de un escrito con la Biblioteca."""
    archivo = Path(ruta.strip().strip('"'))
    if not archivo.is_absolute():
        raise ToolError("La ruta debe ser absoluta.")
    if not archivo.is_file():
        raise ToolError("No existe ese archivo.")
    aviso = _al_dia()
    b = _abrir()
    try:
        res = verificador.verificar(archivo, b)
    except verificador.NoSePuede as e:
        raise ToolError(str(e)) from e
    except Exception as e:
        print(f"Verificar: {e!r}", file=sys.stderr)
        raise ToolError("No pude revisar ese documento.") from e
    finally:
        b.cerrar()
    grupos = [verificador.ESTADOS[r["estado"]][1] for r in res["textuales"]]
    resp = Verificacion(
        citas_textuales=len(grupos) - grupos.count("aparte"), coinciden=grupos.count("bien"),
        por_corregir=grupos.count("mal"), por_revisar=grupos.count("ojo"), sin_obra=grupos.count("nada"),
        entre_comillas_sin_cita=grupos.count("aparte"), parafrasis=len(res["parafrasis"]),
        informe=verificador.formatear_informe(res, archivo.name), aviso=aviso)
    _acortar(resp, resp, "informe", "El informe va cortado al final: verifica el escrito por partes "
                                    "(o en la app Destilario, que lo guarda entero).")
    return resp


if __name__ == "__main__":
    mcp.run()
