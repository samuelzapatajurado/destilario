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


def _abrir():
    # Con el mismo sys.path que la app: el acceso directo la abre con el Python base y le
    # suma las bibliotecas del motor; sin ellas el ayudante no podría leer los PDF.
    return subprocess.Popen([sys.executable, "-I", "-X", "utf8", os.path.abspath(__file__), json.dumps(sys.path)],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            encoding="utf-8", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _cerrar(p):
    if p is not None:
        p.kill()
        try:
            p.communicate()
        except (OSError, ValueError):
            pass


def _atender(cola, salida):
    p = None
    while True:
        try:
            tarea = cola.get_nowait()
        except queue.Empty:
            break
        if not salida[tarea].set_running_or_notify_cancel():
            continue
        try:
            p = p or _abrir()
            p.stdin.write(json.dumps([str(x or "") for x in tarea]) + "\n")
            p.stdin.flush()
            de_quien, leido = json.loads(p.stdout.readline())
            if de_quien != str(tarea[0]):
                raise ValueError("contestó por otro documento")
        except Exception:           # ese ayudante ya no es de fiar: el siguiente lo lee uno nuevo
            _cerrar(p)
            p = leido = None
        salida[tarea].set_result(leido)
    _cerrar(p)


def _ayudar():
    respuestas, sys.stdout = sys.stdout, sys.stderr     # que nada más escriba en las respuestas
    sys.path[:] = json.loads(sys.argv[1])
    from destilario import biblioteca
    for renglon in sys.stdin:
        ruta, md = json.loads(renglon)
        try:
            r = biblioteca.leer(Path(ruta), Path(md) if md else None)
        except Exception:
            r = None
        respuestas.write(json.dumps([ruta, r]) + "\n")
        respuestas.flush()


if __name__ == "__main__":
    _ayudar()
