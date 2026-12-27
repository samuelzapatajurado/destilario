# -*- coding: utf-8 -*-
"""Pruebas de «Usar con un programa de IA» (mcp_conexion.py). El mismo archivo en Destilario y Audiolector.

    python -X utf8 pruebas/prueba_mcp_conexion.py               configuraciones inventadas
    python -X utf8 pruebas/prueba_mcp_conexion.py --instalar    además instala desde cero (necesita internet)

Todo va en una carpeta temporal: no lee ni cambia las configuraciones de verdad.
"""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
DESTILARIO = (RAIZ / "destilario").is_dir()
sys.path.insert(0, str(RAIZ / "destilario" if DESTILARIO else RAIZ))
import mcp_conexion as M  # noqa: E402

NOMBRE = "destilario" if DESTILARIO else "audiolector"
SERVIDOR = RAIZ / "destilario" / "mcp_servidor.py" if DESTILARIO else RAIZ / "mcp_servidor.py"
HERRAMIENTAS = 4 if DESTILARIO else 7
OTRO = {"command": "npx", "args": ["-y", "otro"], "env": {"CLAVE": "secreta ñ"}}


def crear(tmp, listo=True, **mas):
    casa = tmp / "Casa de Ñoño"
    casa.mkdir(exist_ok=True)
    c = M.Conexion(NOMBRE, SERVIDOR, RAIZ / "requisitos_mcp.txt", tmp / "datos", raiz=tmp / "comp ñ", casa=casa, **mas)
    if listo:
        (c.entorno / "Scripts").mkdir(parents=True, exist_ok=True)
        (c.entorno / "Scripts" / "python.exe").touch()
        (c.entorno / "instalado.txt").write_text(c._huella(), encoding="ascii")
    return c


def escribir(ruta, texto):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")


def como(c, programa):
    return next(p for p in c.estado()["programas"] if p["clave"] == programa)["estado"]


def bien(r):
    assert r["ok"], r["mensaje"]
    return r


def prueba_jsonc(tmp):
    d, com = M.leer_jsonc('{ // uno\n "a": "http://x//y /* no */ ,}", /* dos */ "b": [1, 2,], "c": "\\"//",\n}')
    assert com and d == {"a": "http://x//y /* no */ ,}", "b": [1, 2], "c": '"//'}, d
    assert M.leer_jsonc('{"a": "b,]"}') == ({"a": "b,]"}, False)
    assert M.leer_jsonc("") == ({}, False)


def prueba_antigravity(tmp):
    c = crear(tmp)
    ruta = c.casa / ".gemini" / "config" / "mcp_config.json"
    escribir(ruta, json.dumps({"mcpServers": {"zotero": OTRO}, "algo": 1}, ensure_ascii=False, indent=4))
    antes = ruta.read_text(encoding="utf-8")
    assert como(c, "antigravity") == "no"
    bien(c.hacer("conectar", "antigravity"))
    d = json.loads(ruta.read_text(encoding="utf-8"))
    assert d["mcpServers"]["zotero"] == OTRO and d["algo"] == 1
    assert d["mcpServers"][NOMBRE] == {"command": c.orden()[0], "args": c.orden()[1:]}
    assert como(c, "antigravity") == "si"
    copias = list((c.raiz / "respaldo_config").iterdir())
    assert len(copias) == 1 and copias[0].read_text(encoding="utf-8") == antes
    # Otra copia de la app: se actualiza y respeta lo que la persona haya añadido.
    d["mcpServers"][NOMBRE].update(command="C:\\vieja\\python.exe", disabled=True)
    escribir(ruta, json.dumps(d))
    assert como(c, "antigravity") == "otra"
    bien(c.hacer("conectar", "antigravity"))
    e = json.loads(ruta.read_text(encoding="utf-8"))["mcpServers"][NOMBRE]
    assert e["command"] == c.orden()[0] and e["disabled"] is True
    bien(c.hacer("desconectar", "antigravity"))
    assert json.loads(ruta.read_text(encoding="utf-8")) == {"mcpServers": {"zotero": OTRO}, "algo": 1}
    for _ in range(4):
        bien(c.hacer("conectar", "antigravity"))
        bien(c.hacer("desconectar", "antigravity"))
    assert len(list((c.raiz / "respaldo_config").iterdir())) == M.SE_GUARDAN
    assert not list(ruta.parent.glob("*.tmp"))


def prueba_configuracion_danada(tmp):
    c = crear(tmp)
    ruta = c.casa / ".gemini" / "config" / "mcp_config.json"
    for malo in ('{"mcpServers": {', '{"mcpServers": []}', "[]"):
        escribir(ruta, malo)
        assert como(c, "antigravity") == "error"
        r = c.hacer("conectar", "antigravity")
        assert not r["ok"] and ruta.read_text(encoding="utf-8") == malo, malo


def prueba_opencode(tmp):
    c = crear(tmp)
    carpeta = c.casa / ".config" / "opencode"
    bien(c.hacer("conectar", "opencode"))               # sin archivo: lo crea
    d = json.loads((carpeta / "opencode.json").read_text(encoding="utf-8"))
    assert d["$schema"] and d["mcp"][NOMBRE]["command"] == c.orden() and d["mcp"][NOMBRE]["type"] == "local"
    con = '{\n  // mi nota\n  "mcp": {}\n}'
    escribir(carpeta / "opencode.jsonc", con)           # con comentarios: no lo toca
    r = c.hacer("conectar", "opencode")
    assert not r["ok"] and "comentarios" in r["mensaje"]
    assert (carpeta / "opencode.jsonc").read_text(encoding="utf-8") == con
    assert not list(carpeta.glob("*.tmp"))
    assert [p["a_mano"] for p in c.estado()["programas"]] == [False, False, True]
    assert json.loads(c.bloque("opencode"))["mcp"][NOMBRE]["type"] == "local"
    assert "args" in json.loads(c.bloque())["mcpServers"][NOMBRE]


def prueba_cambio_a_mitad(tmp):
    c = crear(tmp)
    ruta = c.casa / ".gemini" / "config" / "mcp_config.json"
    escribir(ruta, "{}")
    real, veces = c._leer, []

    def leer(p):
        r = real(p)
        if not veces:
            veces.append(1)
            escribir(ruta, '{"nuevo": 1}')
        return r

    with mock.patch.object(c, "_leer", leer):
        assert not c.hacer("conectar", "antigravity")["ok"]
    assert ruta.read_text(encoding="utf-8") == '{"nuevo": 1}'


def prueba_claude(tmp):
    """Con la orden de verdad de Claude Code, si está, y su configuración en la carpeta temporal."""
    c = crear(tmp)
    ruta = Path(os.environ["CLAUDE_CONFIG_DIR"]) / ".claude.json"
    escribir(ruta, json.dumps({"mcpServers": {"otro": {"type": "stdio", **OTRO}}}))
    cli = shutil.which("claude")
    for con in ([cli, None] if cli else [None]):
        with mock.patch.object(c, "_claude", lambda con=con: con):
            bien(c.hacer("conectar", "claude"))
            d = json.loads(ruta.read_text(encoding="utf-8"))["mcpServers"]
            assert d["otro"]["env"] == OTRO["env"] and c._orden_de(d[NOMBRE]) == c.orden(), d
            d[NOMBRE]["command"] = "C:\\vieja\\python.exe"
            t = json.loads(ruta.read_text(encoding="utf-8"))
            t["mcpServers"] = d
            escribir(ruta, json.dumps(t))
            assert como(c, "claude") == "otra"
            bien(c.hacer("conectar", "claude"))
            assert como(c, "claude") == "si"
            bien(c.hacer("desconectar", "claude"))
            d = json.loads(ruta.read_text(encoding="utf-8"))["mcpServers"]
            assert NOMBRE not in d and d["otro"]["env"] == OTRO["env"]
    print("   (con la orden real de Claude Code)" if cli else "   (sin Claude Code en este equipo)")


def prueba_sin_componente(tmp):
    c = crear(tmp, listo=False)
    assert not c.estado()["listo"]
    r = c.hacer("conectar", "antigravity")
    assert not r["ok"] and "instala" in r["mensaje"]
    assert not c.hacer("borrar", "antigravity")["ok"] and not c.hacer("conectar", "nada")["ok"]
    e = crear(tmp, listo=False, exe=r"C:\App ñ\App.exe")
    assert e.orden() == [r"C:\App ñ\App.exe", "--mcp"]
    assert json.loads(e.bloque())["mcpServers"][NOMBRE]["args"] == ["--mcp"]


def prueba_instalar(tmp):
    lineas = []
    c = crear(tmp, listo=False, anotar=lineas.append)
    r = c.hacer("instalar")
    assert r["ok"] and r["estado"]["listo"], (r["mensaje"], lineas)
    assert len(c.probar()) == HERRAMIENTAS
    # Una instalación cortada no cuenta como lista, y un servidor roto se dice.
    (c.entorno / "instalado.txt").write_text("otra", encoding="ascii")
    assert not c.listo()
    roto = tmp / "roto.py"
    roto.write_text("raise SystemExit('se rompió')", encoding="utf-8")
    c.servidor = roto
    assert not c.hacer("probar")["ok"] and "se rompió" in lineas[-1]


def main():
    pruebas = [prueba_jsonc, prueba_antigravity, prueba_configuracion_danada, prueba_opencode, prueba_cambio_a_mitad,
               prueba_claude, prueba_sin_componente]
    if "--instalar" in sys.argv:
        pruebas = [prueba_instalar] if "--solo" in sys.argv else [*pruebas, prueba_instalar]
    malas = 0
    for f in pruebas:
        tmp = Path(tempfile.mkdtemp(prefix="mcp_conexion_"))
        entorno = {"CLAUDE_CONFIG_DIR": str(tmp / "claude"), "MCP_APPS_DATOS": str(tmp / "servidor"),
                   "LOCALAPPDATA": str(tmp / "local"), "APPDATA": str(tmp / "roaming")}
        (tmp / "claude").mkdir()
        try:
            with mock.patch.dict(os.environ, entorno):
                os.environ.pop("XDG_CONFIG_HOME", None)
                f(tmp)
            print("bien ", f.__name__)
        except Exception as e:
            malas += 1
            print("MAL  ", f.__name__, repr(e))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    print(f"{len(pruebas) - malas} de {len(pruebas)}")
    return 1 if malas else 0


if __name__ == "__main__":
    sys.exit(main())
