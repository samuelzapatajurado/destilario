# -*- coding: utf-8 -*-
"""Pruebas de destilario/mcp_servidor.py: el servidor de verdad por stdio, con
documentos inventados y APPDATA temporal. No toca datos reales.

    C:\\Herramientas\\mcp-apps\\.venv\\Scripts\\python.exe -X utf8 pruebas\\prueba_mcp.py
"""
import asyncio
import json
import msvcrt
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from mcp import Client, StdioServerParameters

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI.parent), str(AQUI)]
from destilario import biblioteca as B  # noqa: E402
from prueba_biblioteca import doc, num, t  # noqa: E402

SERVIDOR = AQUI.parent / "destilario" / "mcp_servidor.py"
HAN = '---\ntitulo: "La sociedad paliativa"\nautores: "Han, B."\nanio: 2022\n---\n'
GROSS = '---\ntitulo: "La sociedad y la regulación"\nautores: "Gross, J.; John, O."\nanio: 2003\n---\n'
INTIMA = "tiene una relación muy íntima con el dolor"


def mundo(tmp, **extra):
    """El entorno del servidor: todo lo suyo cae dentro de tmp."""
    env = dict(os.environ, APPDATA=str(tmp / "appdata"), LOCALAPPDATA=str(tmp / "local"),
               USERPROFILE=str(tmp / "casa"),       # ahí buscaría Zotero
               MCP_APPS_DATOS=str(tmp / "datos"), MCP_APPS_SIN_AUDIOLECTOR="1", **extra)
    app = tmp / "appdata" / "Destilario"
    app.mkdir(parents=True, exist_ok=True)
    (app / "config.json").write_text(
        json.dumps({"destino": str(tmp / "docs"), "zotero": False}), encoding="utf-8")
    return env


def libros(tmp):
    doc(tmp / "docs", "han", [
        num(18, 0), t("Nada que ver con lo demás en esta página.", 0), num(19, 1),
        t("La sociedad premoderna de los mártires tiene una relación muy íntima con el dolor.", 1),
        num(20, 2), t("Otra página con otro asunto distinto del anterior.", 2)], HAN)
    doc(tmp / "docs", "gross", [t("La reevaluación cognitiva cambia el significado del dolor.", 4)], GROSS)
    doc(tmp / "docs", "Guion_Clase", [t("Apuntes sueltos sobre el dolor crónico.", 0),
                                      {"type": "table", "page_idx": 2}])


def cliente(env, cwd):
    return Client(StdioServerParameters(command=sys.executable, args=["-X", "utf8", str(SERVIDOR)],
                                        env=env, cwd=str(cwd)))


async def pedir(c, herramienta, **datos):
    r = await c.call_tool(herramienta, datos)
    assert not r.is_error, r.content[0].text
    assert len(r.content[0].text) <= 18_000, (herramienta, len(r.content[0].text))
    return r.structured_content


async def error(c, herramienta, contiene, **datos):
    r = await c.call_tool(herramienta, datos)
    texto = r.content[0].text
    assert r.is_error and contiene in texto, (herramienta, datos, texto)
    return texto


async def prueba_lista_de_herramientas(tmp):
    async with cliente(mundo(tmp), tmp) as c:
        lista = (await c.list_tools()).tools
    assert sorted(x.name for x in lista) == [
        "buscar_en_biblioteca", "leer_paginas", "listar_documentos", "verificar_citas"]
    for x in lista:
        assert x.annotations.read_only_hint is True and x.annotations.open_world_hint is False, x.name
        assert x.output_schema and x.description and x.title, x.name
    largo = len(json.dumps([x.model_dump(mode="json", by_alias=True, exclude_none=True) for x in lista],
                           ensure_ascii=False))
    print(f"      lista de herramientas: {largo} caracteres")
    assert largo <= 4500, largo


async def prueba_busqueda_cita_y_avisos(tmp):
    libros(tmp)
    (tmp / "datos").mkdir()
    (tmp / "datos" / "biblioteca.db").write_bytes(b"indice de una version anterior")
    async with cliente(mundo(tmp), tmp) as c:
        r = await pedir(c, "buscar_en_biblioteca", consulta="martires")
        assert [x.name for x in (tmp / "datos").glob("*.db")] == [f"biblioteca_v{B.VERSION_INDICE}.db"]
        assert (r["total_pasajes"], r["total_documentos"], r["aviso"]) == (1, 1, ""), r
        x = r["resultados"][0]
        assert x["cita"] == "(Han, 2022, p. 19)" and (x["pagina_pdf"], x["pagina_impresa"]) == (2, "19"), x
        assert x["hasta_pdf"] == 2, x
        assert x["listo_para_pegar"].endswith("con el dolor” (Han, 2022, p. 19).") and x["avisos"] == [
            "El párrafo puede seguir en la página siguiente: comprueba la página."], x      # sin PDF que lo aclare
        x = (await pedir(c, "buscar_en_biblioteca", consulta="apuntes"))["resultados"][0]
        assert x["avisos"] == ["Falta el autor.", "Falta el año.",
                               "No hay página impresa: la cita usa la del PDF."], x
        assert x["pagina_impresa"] == "" and "p. 1 del PDF" in x["cita"], x
        await error(c, "buscar_en_biblioteca", "no tiene qué buscar", consulta="¿?  !")
        await error(c, "buscar_en_biblioteca", "tope va de 1 a 30", consulta="dolor", tope=31)


async def prueba_filtro_por_documento(tmp):
    libros(tmp)
    async with cliente(mundo(tmp), tmp) as c:
        todo = await pedir(c, "buscar_en_biblioteca", consulta="dolor")
        assert todo["total_documentos"] == 3, todo
        r = await pedir(c, "buscar_en_biblioteca", consulta="dolor", documento="Han 2022")
        assert (r["total_pasajes"], r["total_documentos"]) == (1, 1), r
        ident = r["resultados"][0]["documento"]
        assert len(ident) == 8
        r = await pedir(c, "buscar_en_biblioteca", consulta="dolor", documento=ident)
        assert r["resultados"][0]["titulo"] == "La sociedad paliativa", r
        m = await error(c, "buscar_en_biblioteca", "coincide con 2", consulta="dolor", documento="sociedad")
        assert ident in m and "Han, B., 2022" in m, m
        await error(c, "buscar_en_biblioteca", "No hay ningún documento", consulta="dolor", documento="Skinner")


async def prueba_leer_paginas(tmp):
    libros(tmp)
    async with cliente(mundo(tmp), tmp) as c:
        r = await pedir(c, "leer_paginas", documento="paliativa", desde=1, hasta=3)
        assert [(p["pagina_pdf"], p["pagina_impresa"]) for p in r["paginas"]] == [(1, "18"), (2, "19"), (3, "20")]
        assert INTIMA in r["paginas"][1]["texto"] and r["aviso"] == "", r
        r = await pedir(c, "leer_paginas", documento="Guion", desde=2, hasta=3)
        assert [p["texto"] for p in r["paginas"]] == ["", ""] and "Sin texto indexado" in r["aviso"], r
        for desde, hasta in ((0, None), (4, None), (3, 2), (1, 9)):
            await error(c, "leer_paginas", "tiene 3 páginas", documento="paliativa", desde=desde, hasta=hasta)
        await error(c, "leer_paginas", "tiene 5 páginas", documento="Gross", desde=1, hasta=6)


async def prueba_parrafo_que_cruza_de_pagina(tmp):
    antes, despues = "El sueño se interrumpe cuando la persona", "despierta con miedo."
    doc(tmp / "docs", "cruce", [num(7, 0), num(8, 1),
                                t(f"{antes} {despues}", 0, saltos=[[0, len(antes) + 1, 1]]),
                                t("Otro asunto.", 1, saltos=[])], HAN)
    async with cliente(mundo(tmp), tmp) as c:
        x = (await pedir(c, "buscar_en_biblioteca", consulta="miedo"))["resultados"][0]
        assert (x["cita"], x["pagina_impresa"], x["pagina_pdf"], x["hasta_pdf"]) == \
            ("(Han, 2022, pp. 7-8)", "7-8", 1, 2) and x["avisos"] == [], x
        r = await pedir(c, "leer_paginas", documento="paliativa", desde=1, hasta=2)
        assert [p["texto"] for p in r["paginas"]] == [antes, f"{despues}\n\nOtro asunto."], r


async def prueba_catalogo(tmp):
    libros(tmp)
    async with cliente(mundo(tmp), tmp) as c:
        r = await pedir(c, "listar_documentos")
        assert (r["total"], r["sin_autor_o_anio"], len(r["documentos"])) == (3, 1, 3), r
        r = await pedir(c, "listar_documentos", solo_faltantes=True)
        d = r["documentos"][0]
        assert r["total"] == 1 and d["titulo"] == "Guion_Clase" and not d["completo"], r
        assert (await pedir(c, "listar_documentos", filtro="Han"))["total"] == 1
        r = await pedir(c, "listar_documentos", desde=2)
        assert r["total"] == 3 and len(r["documentos"]) == 1, r


async def prueba_autor_a_mano_sin_tocar_la_app(tmp):
    libros(tmp)
    env = mundo(tmp, MCP_APPS_REVISAR_CADA="0")
    carpeta = tmp / "appdata" / "Destilario"
    base = carpeta / "biblioteca.db"
    clave = str(tmp / "docs" / "Guion_Clase" / "Guion_Clase_content_list.json")
    app = B.Biblioteca(base)
    app.completar(clave, "Zapata, S.", "2026")
    app.cerrar()

    def foto():
        return sorted(p.name for p in carpeta.iterdir()), base.read_bytes()

    antes = foto()
    async with cliente(env, tmp) as c:
        r = await pedir(c, "buscar_en_biblioteca", consulta="apuntes")
        assert r["resultados"][0]["cita"] == "(Zapata, 2026, p. 1 del PDF)", r
    assert foto() == antes, (antes[0], foto()[0])

    app = B.Biblioteca(base)        # la app abierta: hay un WAL con contenido
    try:
        app.completar(clave, "Jurado, S.", "2025")
        wal = carpeta / "biblioteca.db-wal"
        assert wal.stat().st_size
        antes, antes_wal = foto(), wal.read_bytes()
        async with cliente(env, tmp) as c:
            r = await pedir(c, "buscar_en_biblioteca", consulta="apuntes")
            assert r["resultados"][0]["cita"] == "(Jurado, 2025, p. 1 del PDF)", r
        assert foto() == antes and wal.read_bytes() == antes_wal
    finally:
        app.cerrar()


async def prueba_documento_nuevo_al_vencer_el_plazo(tmp):
    libros(tmp)
    async with cliente(mundo(tmp, MCP_APPS_REVISAR_CADA="3"), tmp) as c:
        antes = await pedir(c, "buscar_en_biblioteca", consulta="dolor", documento="paliativa")
        doc(tmp / "docs", "nuevo", [t("La anhedonia aparece después.", 0)])
        assert (await pedir(c, "buscar_en_biblioteca", consulta="anhedonia"))["total_pasajes"] == 0
        # De paso: rehacer un documento no le cambia el identificador.
        os.utime(tmp / "docs" / "han" / "han_content_list.json", (1, 1))
        await asyncio.sleep(3.2)
        assert (await pedir(c, "buscar_en_biblioteca", consulta="anhedonia"))["total_pasajes"] == 1
        despues = await pedir(c, "buscar_en_biblioteca", consulta="dolor", documento="paliativa")
        assert despues["resultados"][0]["documento"] == antes["resultados"][0]["documento"]
        # Una carpeta quitada de la Biblioteca deja de verse, aunque sus archivos sigan en disco.
        config = tmp / "roaming" / "Destilario" / "config.json"
        config = config if config.is_file() else next(tmp.rglob("Destilario/config.json"))
        cfg = json.loads(config.read_text(encoding="utf-8"))
        (tmp / "otra").mkdir()
        config.write_text(json.dumps({**cfg, "biblioteca": [str(tmp / "otra")], "destino": ""}), encoding="utf-8")
        await asyncio.sleep(3.2)
        assert (await pedir(c, "listar_documentos"))["total"] == 0


async def prueba_verificar_citas(tmp):
    libros(tmp)
    escrito = tmp / "mi escrito ñ.md"
    escrito.write_text(f"Dice que “{INTIMA}” (Han, 2022, p. 19).\n\nY repite que “{INTIMA}” (Han, 2022, p. 91).\n",
                       encoding="utf-8")
    (tmp / "viejo.doc").write_bytes(b"x")
    (tmp / "malo.docx").write_bytes(b"esto no es un zip")
    async with cliente(mundo(tmp), tmp) as c:
        r = await pedir(c, "verificar_citas", ruta=str(escrito))
        assert (r["citas_textuales"], r["coinciden"], r["por_revisar"], r["por_corregir"]) == (2, 1, 1, 0), r
        assert "## Coinciden" in r["informe"] and "mi escrito ñ.md" in r["informe"], r
        await error(c, "verificar_citas", "absoluta", ruta="mi escrito ñ.md")
        await error(c, "verificar_citas", "No existe", ruta=str(tmp / "no.docx"))
        await error(c, "verificar_citas", "no se puede revisar", ruta=str(tmp / "viejo.doc"))
        await error(c, "verificar_citas", "documento de Word", ruta=str(tmp / "malo.docx"))


async def prueba_respuestas_largas(tmp):
    largo = "El dolor " + "persiste, con insistencia, en la vida cotidiana, y " * 30 + "no cede."
    for i in range(80):
        enc = f'---\ntitulo: "Obra {i:02d} {"sobre el dolor " * 12}"\nautores: "Autor, A."\nanio: 2000\n---\n'
        doc(tmp / "docs", f"obra{i:02d}", [t(largo, p) for p in range(2)], enc)
    pagina = "El hastío se describe aquí con bastante detalle. " * 130          # ~6500 por página
    doc(tmp / "docs", "gordo", [t(pagina, p) for p in range(5)], HAN)
    doc(tmp / "docs", "enorme", [t("palabra, " * 5000, 0)], GROSS)
    escrito = tmp / "largo.md"
    escrito.write_text("".join(f"Dice “esta cita número {i} no existe en ninguna obra” (Han, 2022, p. 1).\n\n"
                               for i in range(150)), encoding="utf-8")
    async with cliente(mundo(tmp), tmp) as c:
        r = await pedir(c, "buscar_en_biblioteca", consulta="dolor", tope=30)
        assert 0 < len(r["resultados"]) < 30 and "Por tamaño" in r["aviso"], r["aviso"]
        r = await pedir(c, "buscar_en_biblioteca", consulta="palabra")
        x = r["resultados"][0]
        assert x["pasaje"].endswith("…") and x["listo_para_pegar"] == "" and "leer_paginas" in r["aviso"], r["aviso"]
        r = await pedir(c, "listar_documentos")
        n = len(r["documentos"])
        assert r["total"] == 82 and 0 < n < 82 and f"desde={n}" in r["aviso"], r["aviso"]
        resto = await pedir(c, "listar_documentos", desde=n)
        assert resto["documentos"][0]["id"] not in {d["id"] for d in r["documentos"]}
        r = await pedir(c, "leer_paginas", documento="paliativa", desde=1, hasta=5)
        n = len(r["paginas"])
        assert 0 < n < 5 and f"desde={n + 1}" in r["aviso"], r["aviso"]
        r = await pedir(c, "leer_paginas", documento="regulación", desde=1)
        assert r["paginas"][0]["texto"].endswith("…") and "cortada" in r["aviso"], r["aviso"]
        r = await pedir(c, "verificar_citas", ruta=str(escrito))
        assert r["citas_textuales"] == 150 and r["informe"].endswith("…") and "cortado" in r["aviso"], r["aviso"]


async def prueba_dos_servidores_y_candado_ajeno(tmp):
    for i in range(40):
        doc(tmp / "docs", f"d{i:02d}", [t(f"El dolor número {i} del corpus.", 0)])
    env = mundo(tmp, MCP_APPS_REVISAR_CADA="0")

    async def uno():
        async with cliente(env, tmp) as c:
            for _ in range(3):
                r = await pedir(c, "buscar_en_biblioteca", consulta="dolor")
                assert (r["total_documentos"], r["aviso"]) == (40, ""), r

    await asyncio.gather(uno(), uno())

    # Otro proceso tiene el candado: la consulta espera a que lo suelte.
    doc(tmp / "docs", "tarde", [t("La anhedonia llega tarde.", 0)])
    with open(tmp / "datos" / "biblioteca.lock", "a+b") as candado:
        candado.seek(0)
        msvcrt.locking(candado.fileno(), msvcrt.LK_NBLCK, 1)
        async with cliente(env, tmp) as c:
            consulta = asyncio.create_task(pedir(c, "buscar_en_biblioteca", consulta="anhedonia"))
            await asyncio.sleep(2)
            assert not consulta.done(), "no esperó el candado"
            candado.seek(0)
            msvcrt.locking(candado.fileno(), msvcrt.LK_UNLCK, 1)
            assert (await consulta)["total_pasajes"] == 1


async def correr(pruebas):
    """De a tres: cada servidor tarda unos segundos en arrancar. Devuelve las fallidas."""
    turnos = asyncio.Semaphore(3)

    async def una(nombre, f):
        async with turnos:
            tmp = Path(tempfile.mkdtemp(prefix="mcp_dst_"))
            try:
                await asyncio.wait_for(f(tmp), 45)
                print("bien ", nombre)
                return 0
            except Exception as e:
                while isinstance(e, ExceptionGroup):
                    e = e.exceptions[0]
                print("FALLA", nombre, repr(e)[:600])
                return 1
            finally:
                shutil.rmtree(tmp, ignore_errors=True)

    return sum(await asyncio.gather(*(una(n, f) for n, f in pruebas)))


def comprobar_aislamiento():
    """Antes de arrancar nada: con ese entorno, las rutas de la app caen en lo temporal."""
    tmp = Path(tempfile.mkdtemp(prefix="mcp_dst_")).resolve()
    try:
        codigo = ("import sys, runpy; from pathlib import Path; m = runpy.run_path(sys.argv[1]); "
                  "N = m['N']; print(N.CONFIG, N.INDICE, N.HISTORIAL, m['INDICE'], Path.home(), sep='\\n')")
        salida = subprocess.run([sys.executable, "-X", "utf8", "-c", codigo, str(SERVIDOR)], env=mundo(tmp),
                                capture_output=True, encoding="utf-8", check=True).stdout.splitlines()
        assert len(salida) == 5 and all(Path(x).resolve().is_relative_to(tmp) for x in salida), salida
        # Con los datos en la carpeta de la app no arranca: ahí borraría el índice de la app.
        env = mundo(tmp)
        env["MCP_APPS_DATOS"] = str(tmp / "appdata" / "Destilario")
        r = subprocess.run([sys.executable, "-X", "utf8", str(SERVIDOR)], env=env, stdin=subprocess.DEVNULL,
                           capture_output=True, encoding="utf-8", timeout=30)
        assert r.returncode == 1 and "elige otra carpeta" in r.stderr, r
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    t0 = time.time()
    comprobar_aislamiento()
    print("bien  aislamiento: CONFIG, INDICE e historial caen en la carpeta temporal")
    pruebas = [(n, f) for n, f in list(globals().items()) if n.startswith("prueba_")]
    mal = asyncio.run(correr(pruebas))
    print(f"{len(pruebas) - mal}/{len(pruebas)} en {time.time() - t0:.0f} s")
    sys.exit(bool(mal))
