# -*- coding: utf-8 -*-
"""
Destilario · Lector: lee varios documentos a la vez para la Biblioteca.

Cotejar cada párrafo con su PDF es lo lento de rehacer el índice, y ni PDFium ni
Python aprovechan varios hilos. Aquí se reparten los documentos entre unos pocos
procesos ayudantes, que no tocan la base: devuelven lo leído y la Biblioteca lo guarda.

Este mismo archivo es el ayudante: recibe por la entrada [json, md] en cada renglón y
contesta otro renglón. Se acaba solo cuando se le cierra la entrada, así que no queda
nada corriendo si la app se cierra a mitad.
"""
from concurrent.futures import Future
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading

AYUDANTES = 4


def _peso(tarea):
    try:
        return os.path.getsize(tarea[0])
    except OSError:
        return 0


def leer_varios(tareas):
    """{tarea: Future} de cada (json, md). El resultado es lo que da biblioteca.leer, o
    None si el ayudante no pudo: entonces lo lee la propia Biblioteca."""
    salida = {t: Future() for t in tareas}
    cola = queue.SimpleQueue()
    for t in sorted(tareas, key=_peso, reverse=True):       # los más largos primero: se reparte mejor
        cola.put(t)
    for _ in range(min(AYUDANTES, max(1, (os.cpu_count() or 2) // 2), len(tareas))):
        threading.Thread(target=_atender, args=(cola, salida), daemon=True).start()
    return salida


def _atender(cola, salida):
    p = None
    try:
        p = subprocess.Popen([sys.executable, "-I", "-X", "utf8", os.path.abspath(__file__)],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             encoding="utf-8", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError:
        pass
    while True:
        try:
            tarea = cola.get_nowait()
        except queue.Empty:
            break
        if not salida[tarea].set_running_or_notify_cancel():
            continue
        try:
            p.stdin.write(json.dumps([str(x or "") for x in tarea]) + "\n")
            p.stdin.flush()
            leido = json.loads(p.stdout.readline())
        except Exception:
            leido = None
        salida[tarea].set_result(leido)
    if p is not None:
        try:
            p.stdin.close()
            p.wait(10)
        except Exception:
            p.kill()
        p.stdout.close()


def _ayudar():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from destilario import biblioteca
    for renglon in sys.stdin:
        ruta, md = json.loads(renglon)
        try:
            r = biblioteca.leer(Path(ruta), Path(md) if md else None)
        except Exception:
            r = None
        sys.stdout.write(json.dumps(r) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    _ayudar()
