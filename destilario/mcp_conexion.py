# -*- coding: utf-8 -*-
"""Instala el servidor MCP de la app y lo conecta a los programas de IA, desde Ajustes.

Este archivo es el mismo en Destilario y en Audiolector: si cambia en una, copiarlo
a la otra. Solo usa la biblioteca estándar, porque corre dentro de la ventana.

    Componente    un entorno de Python aparte (RAIZ/.venv) con las versiones exactas
                  de requisitos_mcp.txt. En el .exe no hace falta: ya va adentro.
    Programas     Claude Code, Antigravity y OpenCode. De cada configuración se guarda
                  una copia antes de cambiarla, y solo se toca la entrada de esta app.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import queue
import re
import shutil
import subprocess
import sys
import threading
import time

SIN_CONSOLA = 0x08000000
SE_GUARDAN = 5              # copias de cada configuración
_COMUN = Path(r"C:\Herramientas\mcp-apps")      # entorno compartido por las dos apps, si existe


class NoSePudo(Exception):
    """El mensaje es para la persona."""


# ----------------------------------------------------------------------
#  JSON con comentarios (OpenCode lo permite)
# ----------------------------------------------------------------------
def leer_jsonc(texto):
    """(datos, tiene_comentarios). ValueError si no se entiende."""
    trozos, comentarios = [], False
    for m in re.finditer(r'"(?:\\.|[^"\\])*"|//[^\r\n]*|/\*.*?\*/|[^"/]+|.', texto, re.S):
        t = m.group()
        if t.startswith(("//", "/*")):
            comentarios = True
        else:
            trozos.append(t)
    limpio = "".join(trozos)
    # Comas sobrantes antes de cerrar, sin mirar dentro de los textos.
    limpio = re.sub(r'("(?:\\.|[^"\\])*")|,(?=\s*[}\]])', lambda m: m.group(1) or "", limpio)
    return (json.loads(limpio) if limpio.strip() else {}), comentarios


def _misma_orden(a, b):
    return [os.path.normcase(str(x)) for x in a] == [os.path.normcase(str(x)) for x in b]


class Conexion:
    def __init__(self, nombre, servidor, requisitos, datos, raiz=None, casa=None, exe=None, anotar=None):
        """nombre: el del servidor en cada programa. datos: carpeta local de la app.
        exe: ruta del ejecutable empaquetado, que atiende con --mcp."""
        self.nombre = nombre
        self.servidor = Path(servidor)
        self.requisitos = Path(requisitos)
        self.casa = Path(casa) if casa else Path.home()
        self.exe = str(exe) if exe else ""
        self._anotar = anotar or (lambda texto: None)
        if raiz is None:
            raiz = os.environ.get("MCP_APPS_RAIZ")
        if raiz is None:
            raiz = _COMUN if (_COMUN / ".venv" / "Scripts" / "python.exe").is_file() else Path(datos) / "mcp"
        self.raiz = Path(raiz)
        self.entorno = self.raiz / ".venv"
        self._uno = threading.Lock()        # instalar, conectar y desconectar van de a uno
        self._proceso = None
        self._detenida = False

    # ------------------------------------------------------------------
    #  Componente
    # ------------------------------------------------------------------
    @property
    def python(self):
        # La ruta real: el Python de la tienda de Windows guarda AppData en otro sitio.
        return Path(os.path.realpath(self.entorno / "Scripts" / "python.exe"))

    def orden(self):
        if self.exe:
            return [self.exe, "--mcp"]
        return [str(self.python), "-X", "utf8", str(self.servidor)]

    def _huella(self):
        return hashlib.sha256(self.requisitos.read_bytes().replace(b"\r\n", b"\n")).hexdigest()

    def listo(self):
        if self.exe:
            return importlib.util.find_spec("mcp") is not None
        if not self.python.is_file():
            return False
        if self.raiz == _COMUN:
            return True
        try:
            return (self.entorno / "instalado.txt").read_text(encoding="ascii").strip() == self._huella()
        except OSError:
            return False

    def _correr(self, orden, plazo, **extra):
        """(codigo, salida). El proceso se puede cortar con detener()."""
        p = subprocess.Popen([str(x) for x in orden], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                             creationflags=SIN_CONSOLA, **extra)
        self._proceso = p
        try:
            salida, _ = p.communicate(timeout=plazo)
        except subprocess.TimeoutExpired:
            self._matar(p)
            raise NoSePudo("Tardó demasiado y lo detuve. Intenta de nuevo.") from None
        finally:
            self._proceso = None
        if self._detenida:
            raise NoSePudo("Se canceló.")
        return p.returncode, salida

    @staticmethod
    def _matar(p):
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, creationflags=SIN_CONSOLA)
        p.wait(10)

    def detener(self):
        """Al cerrar la ventana: corta lo que esté instalando (queda sin marca, se repite completo)."""
        self._detenida = True
        p = self._proceso
        if p is not None and p.poll() is None:
            self._matar(p)

    def instalar(self):
        if self.exe:
            raise NoSePudo("En esta versión el componente ya viene incluido.")
        if self.raiz == _COMUN and self.python.is_file():
            return self.probar()
        if sys.version_info < (3, 11):
            raise NoSePudo("Hace falta Python 3.11 o más nuevo.")
        base = Path(getattr(sys, "_base_executable", "") or sys.executable)
        if base.name.lower() == "pythonw.exe":
            base = base.with_name("python.exe")
        self.raiz.mkdir(parents=True, exist_ok=True)
        marca = self.entorno / "instalado.txt"
        try:
            marca.unlink(missing_ok=True)
        except OSError as e:
            raise NoSePudo(f"No pude escribir en {self.entorno}: {e}") from e
        pip = [self.python, "-m", "pip", "install", "--disable-pip-version-check", "--no-input",
               "--only-binary", ":all:", "-r", self.requisitos]
        for que, orden, plazo in (("crear el entorno", [base, "-m", "venv", "--clear", self.entorno], 300),
                                  ("descargar los paquetes", pip, 900)):
            codigo, salida = self._correr(orden, plazo)
            self._anotar(f"MCP, {que}: código {codigo}\n{salida[-3000:]}")
            if codigo:
                if "WinError 5" in salida or "WinError 32" in salida or "Permission denied" in salida:
                    raise NoSePudo("Hay archivos en uso. Cierra los programas de IA conectados y repite.")
                raise NoSePudo(f"No pude {que}. Revisa la conexión a internet y repite; el detalle queda en el "
                               "registro.")
        herramientas = self.probar()
        marca.write_text(self._huella(), encoding="ascii")
        return herramientas

    def probar(self, plazo=60):
        """Arranca el servidor como lo haría un programa de IA y devuelve los nombres de sus herramientas."""
        p = subprocess.Popen(self.orden(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             cwd=str(self.casa), creationflags=SIN_CONSOLA)
        self._proceso = p
        lineas, errores = queue.Queue(), []

        def leer():
            for linea in p.stdout:
                lineas.put(linea)
            lineas.put(None)

        threading.Thread(target=leer, daemon=True).start()
        threading.Thread(target=lambda: errores.append(p.stderr.read()), daemon=True).start()

        def enviar(mensaje):
            p.stdin.write(json.dumps({"jsonrpc": "2.0", **mensaje}).encode() + b"\n")
            p.stdin.flush()

        limite = time.monotonic() + plazo

        def respuesta(ident):
            while True:
                linea = lineas.get(timeout=max(0.1, limite - time.monotonic()))
                if linea is None:
                    raise EOFError
                d = json.loads(linea)
                if d.get("id") == ident:
                    return d["result"]

        try:
            enviar({"id": 1, "method": "initialize", "params": {
                "protocolVersion": "2025-06-18", "capabilities": {},
                "clientInfo": {"name": "ajustes", "version": "1"}}})
            respuesta(1)
            enviar({"method": "notifications/initialized"})
            enviar({"id": 2, "method": "tools/list", "params": {}})
            return [h["name"] for h in respuesta(2)["tools"]]
        except (OSError, EOFError, ValueError, KeyError, queue.Empty) as e:
            time.sleep(0.2)
            detalle = b"".join(errores).decode("utf-8", "replace")[-3000:]
            self._anotar(f"MCP, la prueba falló: {e!r}\n{detalle}")
            raise NoSePudo("El servidor no respondió. El detalle queda en el registro.") from e
        finally:
            self._proceso = None
            try:
                p.stdin.close()         # así se despide un programa de IA
                p.wait(8)
            except (OSError, subprocess.TimeoutExpired):
                self._matar(p)

    # ------------------------------------------------------------------
    #  Programas
    # ------------------------------------------------------------------
    def _programas(self):
        casa = self.casa
        claude = os.environ.get("CLAUDE_CONFIG_DIR")
        xdg = Path(os.environ.get("XDG_CONFIG_HOME") or casa / ".config") / "opencode"
        abierto = next((xdg / n for n in ("opencode.jsonc", "opencode.json") if (xdg / n).is_file()),
                       xdg / "opencode.json")
        locales = Path(os.environ.get("LOCALAPPDATA") or casa / "AppData" / "Local")
        return {
            "claude": {
                "nombre": "Claude Code", "ruta": (Path(claude) if claude else casa) / ".claude.json",
                "clave": "mcpServers", "programa": lambda: bool(self._claude()),
                "despues": "Abre una sesión nueva de Claude Code."},
            "antigravity": {
                "nombre": "Antigravity", "ruta": casa / ".gemini" / "config" / "mcp_config.json",
                "clave": "mcpServers",
                "programa": lambda: (casa / ".gemini" / "config").is_dir()
                or (locales / "Programs" / "Antigravity").is_dir(),
                "despues": "En Antigravity: Settings, Customizations, Installed MCP Servers, Refresh."},
            "opencode": {
                "nombre": "OpenCode", "ruta": abierto, "clave": "mcp",
                "programa": lambda: xdg.is_dir() or bool(shutil.which("opencode")),
                "despues": "Cierra OpenCode y vuelve a abrirlo."},
        }

    def _claude(self):
        propio = self.casa / ".local" / "bin" / "claude.exe"
        return str(propio) if propio.is_file() else shutil.which("claude")

    def _entrada(self, programa):
        orden = self.orden()
        if programa == "opencode":
            return {"type": "local", "command": orden, "enabled": True, "timeout": 60000}
        return {"command": orden[0], "args": orden[1:]}

    @staticmethod
    def _orden_de(entrada):
        if not isinstance(entrada, dict):
            return []
        c = entrada.get("command")
        args = entrada.get("args")
        return list(c) if isinstance(c, list) else [c or "", *(args if isinstance(args, list) else [])]

    def _leer(self, p):
        """(texto, datos, tiene_comentarios) de la configuración de un programa."""
        try:
            texto = p["ruta"].read_text(encoding="utf-8-sig")
        except FileNotFoundError:
            return None, {}, False
        except (OSError, UnicodeError) as e:
            raise NoSePudo(f"No pude leer la configuración de {p['nombre']}: {p['ruta']}") from e
        try:
            datos, comentarios = leer_jsonc(texto)
        except ValueError:
            datos, comentarios = None, False
        if not isinstance(datos, dict) or not isinstance(datos.get(p["clave"], {}), dict):
            raise NoSePudo(f"La configuración de {p['nombre']} tiene un error y no la toqué: {p['ruta']}")
        return texto, datos, comentarios

    def estado(self):
        programas = []
        for clave, p in self._programas().items():
            try:
                _, datos, comentarios = self._leer(p)
                entrada = datos.get(p["clave"], {}).get(self.nombre)
                como = ("no" if entrada is None
                        else "si" if _misma_orden(self._orden_de(entrada), self.orden()) else "otra")
                a_mano = comentarios and not (clave == "claude" and self._claude())
            except NoSePudo:
                como, a_mano = "error", False
            programas.append({"clave": clave, "nombre": p["nombre"], "estado": como, "a_mano": a_mano,
                              "detectado": como != "no" or p["programa"]()})
        return {"listo": self.listo(), "incluido": bool(self.exe), "programas": programas}

    def bloque(self, programa=""):
        """Lo que se pega a mano: en la forma de ese programa, o en la que usa casi cualquier otro."""
        clave = self._programas().get(programa, {}).get("clave", "mcpServers")
        return json.dumps({clave: {self.nombre: self._entrada(programa)}}, ensure_ascii=False, indent=2)

    def _respaldar(self, clave, ruta):
        carpeta = self.raiz / "respaldo_config"
        carpeta.mkdir(parents=True, exist_ok=True)
        inicio = f"{self.nombre}_{clave}_"
        shutil.copy2(ruta, carpeta / f"{inicio}{time.strftime('%Y%m%d-%H%M%S')}-{time.time_ns() % 1000000:06}"
                                     f"{ruta.suffix}")
        for viejo in sorted(carpeta.glob(inicio + "*"))[:-SE_GUARDAN]:
            viejo.unlink(missing_ok=True)

    def _cambiar(self, clave, entrada):
        """Pone la entrada de esta app en un programa (None la quita), sin tocar lo demás."""
        p = self._programas()[clave]
        ruta = Path(os.path.realpath(p["ruta"]))        # si es un enlace, se conserva
        texto, datos, comentarios = self._leer(p)
        if entrada is None and self.nombre not in datos.get(p["clave"], {}):
            return
        if texto is not None:
            self._respaldar(clave, ruta)
        if clave == "claude" and self._claude():
            self._cambiar_claude(entrada, self.nombre in datos.get(p["clave"], {}))
            quedo = self._leer(p)[1].get(p["clave"], {}).get(self.nombre)
            if (quedo is None) != (entrada is None):
                raise NoSePudo("Claude Code no guardó el cambio. El detalle queda en el registro.")
            return
        if comentarios:
            raise NoSePudo(f"La configuración de {p['nombre']} tiene comentarios que se perderían, así que no la "
                           f"toqué. Copia la entrada y edítala a mano: {p['ruta']}")
        if texto is None and clave == "opencode":
            datos["$schema"] = "https://opencode.ai/config.json"
        servidores = datos.setdefault(p["clave"], {})
        if entrada is None:
            del servidores[self.nombre]
        else:
            vieja = servidores.get(self.nombre)
            servidores[self.nombre] = {**(vieja if isinstance(vieja, dict) else {}), **entrada}
        sangria = re.search(r'\n([ \t]+)"', texto or "")
        nuevo = json.dumps(datos, ensure_ascii=False, indent=sangria.group(1) if sangria else 2) + "\n"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        tmp = ruta.with_name(f"{ruta.name}.{self.nombre}.tmp")
        try:
            tmp.write_text(nuevo, encoding="utf-8")
            if self._leer(p)[0] != texto:
                raise NoSePudo(f"{p['nombre']} cambió su configuración en este momento. Intenta de nuevo.")
            os.replace(tmp, ruta)
        except OSError as e:
            raise NoSePudo(f"No pude guardar la configuración de {p['nombre']}: {e}") from e
        finally:
            tmp.unlink(missing_ok=True)

    def _cambiar_claude(self, entrada, existe):
        """Con su propia orden: Claude Code reescribe ese archivo mientras trabaja."""
        cli = self._claude()
        ordenes = []
        if existe:
            ordenes.append([cli, "mcp", "remove", "--scope", "user", self.nombre])
        if entrada is not None:
            ordenes.append([cli, "mcp", "add", "--scope", "user", self.nombre, "--",
                            entrada["command"], *entrada["args"]])
        for orden in ordenes:
            codigo, salida = self._correr(orden, 90, cwd=str(self.casa))
            self._anotar(f"MCP, claude mcp {orden[2]}: código {codigo}\n{salida[-1500:]}")
            if codigo:
                raise NoSePudo("Claude Code no aceptó el cambio. El detalle queda en el registro.")

    # ------------------------------------------------------------------
    #  Lo que llama la ventana: siempre {ok, mensaje, estado}
    # ------------------------------------------------------------------
    def hacer(self, accion, programa=""):
        if not self._uno.acquire(blocking=False):
            return {"ok": False, "mensaje": "Espera a que termine lo anterior.", "estado": self.estado()}
        try:
            ok, mensaje = True, self._hacer(accion, programa)
        except NoSePudo as e:
            ok, mensaje = False, str(e)
        except Exception as e:
            self._anotar(f"MCP, {accion} {programa}: {e!r}")
            ok, mensaje = False, "No se pudo. El detalle queda en el registro."
        finally:
            self._uno.release()
        return {"ok": ok, "mensaje": mensaje, "estado": self.estado()}

    def _hacer(self, accion, programa):
        if accion == "instalar":
            return f"Instalado y probado: {len(self.instalar())} herramientas."
        if accion == "probar":
            return f"Funciona: {len(self.probar())} herramientas."
        p = self._programas().get(programa)
        if p is None or accion not in ("conectar", "desconectar"):
            raise NoSePudo("No conozco esa opción.")
        if accion == "conectar":
            if not self.listo():
                raise NoSePudo("Primero instala el componente.")
            self._cambiar(programa, self._entrada(programa))
            return f"Conectado. {p['despues']}"
        self._cambiar(programa, None)
        return f"Desconectado. {p['despues']}"
