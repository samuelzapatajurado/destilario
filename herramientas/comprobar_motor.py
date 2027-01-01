# -*- coding: utf-8 -*-
"""Comprueba que el motor esté completo y arranque. Lo usa instalar.bat.

Uso: python comprobar_motor.py [--anotar motor.txt] mineru[full]==4.4.6 torch==2.11.0 ...

Importa de verdad las piezas que dependen de Windows: que estén instaladas no
basta, porque sin Visual C++ PyTorch está en el disco pero no carga.

Sale con 0 si puede usar la tarjeta NVIDIA, con 3 si todo está bien pero irá por
el procesador, y con 1 si algo falla.
"""
import importlib
import importlib.metadata
from pathlib import Path
import sys

MODULOS = ["torch", "torchvision", "onnxruntime", "mineru", "webview"]


def fallos(piezas: list[str]) -> list[str]:
    malas = []
    for pieza in piezas:
        nombre, _, pedida = pieza.partition("==")
        nombre = nombre.partition("[")[0]
        try:
            # "2.11.0+cu128" es la 2.11.0 para tarjeta NVIDIA
            tiene = importlib.metadata.version(nombre).partition("+")[0]
        except importlib.metadata.PackageNotFoundError:
            tiene = "ninguna"
        if tiene != pedida:
            malas.append(f"{nombre}: se necesita la versión {pedida} y hay {tiene}")
    if malas:
        return malas
    for modulo in MODULOS:
        try:
            importlib.import_module(modulo)
        except Exception as e:
            malas.append(f"{modulo} no carga: {type(e).__name__}: {e}")
    return malas


def main(args: list[str]) -> int:
    anotar = None
    if args[:1] == ["--anotar"]:
        anotar, args = Path(args[1]), args[2:]

    malas = fallos(args)
    if malas:
        for mala in malas:
            print("      FALLA " + mala)
        return 1

    import torch

    gpu = torch.cuda.is_available()
    print("      Motor y ventana: bien")
    if gpu:
        print("      Tarjeta gráfica: " + torch.cuda.get_device_name(0))
    else:
        print("      Tarjeta gráfica: no se usará (irá por el procesador, más lento)")
        if torch.version.cuda:
            print("      Si tienes una tarjeta NVIDIA, actualiza su controlador en nvidia.com")
    if anotar:
        anotar.write_text(sys.executable + "\n", encoding="utf-8")
    return 0 if gpu else 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
