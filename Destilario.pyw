#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Destilario · Lanzador de escritorio sin consola (Edge WebView2)."""
import os
from pathlib import Path
import site
import sys

AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))


def _entorno_del_motor():
    env_override = os.environ.get("DESTILARIO_ENTORNO") or os.environ.get("MINERU_ENTORNO")
    if env_override and Path(env_override).exists():
        return Path(env_override)
    try:
        py = Path((AQUI / "motor.txt").read_text(encoding="utf-8").strip())
        if py.exists():
            return py.parent.parent
    except OSError:
        pass
    cand = Path(r"C:\Herramientas\mineru4\.venv")
    return cand if cand.exists() else None


# El acceso directo abre con el pythonw.exe del Python base (sin consola)
# y aquí se le suman las bibliotecas del entorno aislado (pywebview, pypdf, etc.).
ENTORNO = _entorno_del_motor()
if ENTORNO and Path(sys.prefix).resolve() != ENTORNO.resolve():
    site.addsitedir(str(ENTORNO / "Lib" / "site-packages"))


def main():
    from destilario.ui_web.app import main as lanzar_app

    lanzar_app(sys.argv[1:])


if __name__ == "__main__":
    main()
