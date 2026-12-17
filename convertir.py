#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Convierte PDF (o DOCX/PPTX/XLSX/imágenes) a Markdown desde consola (Destilario + motor MinerU 4).

Uso:
    python convertir.py                          -> modo interactivo (pregunta todo)
    python convertir.py "C:\\ruta\\doc.pdf" -o "D:\\destino"
    python convertir.py "C:\\carpeta_pdfs" -o "D:\\destino"   -> convierte la carpeta entera

Opciones:
    -o, --salida    Carpeta donde quedan los .md. Si se omite, la pregunta.
    -b, --backend   Usar una calidad concreta (advanced, standard o basic); si
                    falla, cae a basic. Si se omite, prueba varias en orden.
        --todo      Guardar los nueve archivos de MinerU. Por defecto solo se
                    guardan los cuatro utiles: .md, images/, content_list.json
                    (texto con numero de pagina) y layout.pdf (diagnostico).
        --sin-pulir No preparar el .md para IA y para Obsidian. Por defecto,
                    despues de cada conversion se le ponen encabezado, marcas
                    de pagina, notas al pie y figuras con nombre (mineru_pulido.py),
                    y la carpeta toma el titulo del articulo. Si el documento esta
                    en el Zotero de este computador, anota autores, ano y revista.
        --sin-figuras  No transcribir lo que dicen las figuras y los graficos
                    (por defecto si, salvo en basic, que no puede).
        --doi-en-internet  Si Zotero no lo tiene, buscarlos por el DOI en
                    Crossref. Apagado por defecto: envia el DOI fuera del equipo.

Por que este script existe y no se llama a "mineru" directo:

  1. Windows corta las rutas a 260 caracteres (MAX_PATH). MinerU trabaja en
     una carpeta temporal muy anidada, asi que un PDF con nombre largo revienta
     a mitad de proceso con FileNotFoundError. Aqui el archivo se copia primero
     a un nombre corto y al final se le devuelve su nombre real.

  2. Con 8 GB de VRAM el backend de mas calidad a veces se queda sin memoria.
     El script prueba de mayor a menor exigencia y se queda con el primero
     que funcione, en vez de fallar.

  3. La carpeta de salida la eliges tu en cada ejecucion.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

_AQUI = Path(__file__).resolve().parent
if str(_AQUI) not in sys.path:
    sys.path.insert(0, str(_AQUI))

# Backend con el que salio la ultima conversion; main() se lo pasa al pulido.
# convertir_uno devuelve solo el .md, y lo usa tambien Audiolector.
ultimo_backend = None

# Leer lo que dicen las figuras en maxima calidad ("--effort high"). Lo
# enciende main(); quien importe este archivo (Audiolector) lo tiene apagado,
# porque la descripcion de una figura no es texto para leer en voz alta.
FIGURAS = False

NOMBRE_BACKEND = {"advanced": "máxima calidad",
                  "standard": "calidad equilibrada",
                  "basic": "calidad liviana"}

# Backends de mas a menos exigente. El script baja un escalon si uno falla.
#   advanced : la mejor. Pide ~8 GB VRAM.
#   standard : pide ~7 GB; a veces parte palabras o pierde celdas de las tablas.
#   basic    : funciona hasta en CPU.
BACKENDS = ["advanced", "standard", "basic"]

EXTENSIONES = {".pdf", ".png", ".jpg", ".jpeg", ".docx", ".pptx", ".xlsx"}

# Que se guarda de la salida de MinerU. De los nueve archivos que emite, para
# leer, preparar clase y citar fuentes bastan el .md, las figuras, el
# content_list.json (texto por bloques con numero de pagina) y el layout.pdf
# (el PDF con el orden de lectura numerado, para ver por que algo salio mal).
# El resto es material para desarrollar software encima. Con --todo se guardan
# todos. Los sufijos van sin nombre: durante el proceso el archivo se llama "d".
SUFIJOS_UTILES = {"", "_content_list", "_layout"}


def vale_la_pena(rel: Path) -> bool:
    """Decide si un archivo de la salida de MinerU se guarda o se descarta."""
    if rel.parts[0] == "images":
        return True
    stem = rel.stem
    if not stem.startswith("d"):
        # Nombre inesperado: mejor conservarlo que perderlo
        return True
    return stem[1:] in SUFIJOS_UTILES


def nombre_de_salida(stem: str) -> str:
    """Nombre de la carpeta y de los archivos de salida de un documento.

    Windows no admite carpetas cuyo nombre termine en espacio o en punto: al
    crearlas se los quita sin avisar. "Articulo .pdf" creaba la carpeta
    "Articulo" y luego intentaba escribir dentro de "Articulo ", que no existe:
    el documento se convertia bien y se perdia al guardar. Mismo arreglo que en
    la app (2026-10-11).
    """
    return stem.rstrip(" .") or "documento"


def carpeta_vacia(ruta: Path) -> bool:
    """Una carpeta sin nada dentro se puede reutilizar: no hay nada que pisar."""
    try:
        return ruta.is_dir() and not any(ruta.iterdir())
    except OSError:
        return False


def log(msg=""):
    print(msg, flush=True)


def puede_importar_mineru(py: Path) -> bool:
    """Comprueba que ese interprete tenga MinerU 4 instalado de verdad."""
    try:
        r = subprocess.run([str(py), "-c", "import importlib.metadata as m, sys; "
                            "sys.exit(not m.version('mineru').startswith('4.'))"], capture_output=True, timeout=60)
        return r.returncode == 0
    except Exception:
        return False


def comando_mineru():
    """Devuelve el comando para invocar MinerU, como lista de argumentos.

    Es el python del entorno con mineru_v4.py, igual que en la app. No se usa
    mineru.exe: pip lo genera sin firma digital y Windows lo bloquea a ratos.
    """
    pythons = []

    aqui = Path(__file__).resolve().parent
    env_venv = os.environ.get("DESTILARIO_ENTORNO") or os.environ.get("MINERU_ENTORNO")
    if env_venv:
        pythons.append(Path(env_venv) / "Scripts" / "python.exe")
    for carpeta in (aqui, aqui.parent, aqui.parent / "Destilario", aqui.parent / "_MinerU"):
        motor = carpeta / "motor.txt"
        if motor.exists():
            try:
                pythons.append(Path(motor.read_text(encoding="utf-8").strip()))
            except Exception:
                pass

    pythons.append(Path(r"C:\Herramientas\mineru4\.venv\Scripts\python.exe"))

    # El python que corre este script va AL FINAL, igual que en la app: existe
    # siempre, y estando primero tapaba a los demas aunque no tuviera mineru.
    pythons.append(Path(sys.executable))

    v4 = aqui / "destilario" / "mineru_v4.py"
    if not v4.exists():
        v4 = aqui / "mineru_v4.py"

    for py in pythons:
        try:
            if py and py.exists() and puede_importar_mineru(py):
                return [str(py), str(v4)]
        except Exception:
            continue

    log("ERROR: no encuentro el motor de MinerU.")
    log("Ejecuta primero instalar_motor.bat")
    sys.exit(1)


def entorno_motor(py: str) -> dict:
    """Variables de entorno con las que se lanza el motor.

    En Windows, las calidades advanced y standard usan lmdeploy con turbomind, que no
    arranca sin CUDA_PATH: solo la usa para localizar las DLL de CUDA, y el torch
    del entorno ya las trae en torch\\lib. Se le apunta ahi solo para el motor y
    solo si el equipo no tiene un CUDA_PATH propio. Mismo arreglo que en la app.
    """
    env = dict(os.environ)
    if sys.platform == "win32" and not env.get("CUDA_PATH"):
        torch_dir = Path(py).parent.parent / "Lib" / "site-packages" / "torch"
        if any((torch_dir / "lib").glob("cudart64_*.dll")):
            env["CUDA_PATH"] = str(torch_dir)
    return env


def hay_cuda(base) -> bool:
    """Dice si el motor puede usar la GPU. Sin CUDA, cada backend de GPU tarda
    ~30 s en rendirse antes de llegar a la liviana, asi que se pregunta una vez."""
    if len(base) < 2:
        return False
    try:
        r = subprocess.run([base[0], "-c", "import torch; print(torch.cuda.is_available())"],
                           capture_output=True, text=True, timeout=180)
        return r.stdout.strip().endswith("True")
    except Exception:
        return False


def limpiar_ruta(texto):
    """Quita comillas y espacios que deja Windows al arrastrar un archivo."""
    return texto.strip().strip('"').strip("'").strip()


def pedir(mensaje, obligatorio=True):
    while True:
        valor = limpiar_ruta(input(mensaje))
        if valor or not obligatorio:
            return valor
        log("  (no puede quedar vacio)")


def recolectar(entrada: Path):
    """Devuelve la lista de documentos a convertir."""
    if entrada.is_file():
        return [entrada]
    if entrada.is_dir():
        docs = sorted(
            p for p in entrada.iterdir()
            if p.is_file() and p.suffix.lower() in EXTENSIONES
        )
        return docs
    return []


def ejecutar_mineru(base, origen: Path, destino_tmp: Path, backend: str, idioma: str):
    """Lanza mineru con un backend concreto. Devuelve True si genero algo."""
    cmd = base + ["-p", str(origen), "-o", str(destino_tmp), "-b", backend]
    if not FIGURAS:
        cmd.append("--sin-figuras")

    log(f"    probando backend: {backend}")
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          env=entorno_motor(base[0]))

    if proc.returncode != 0:
        detalle = (proc.stderr or proc.stdout or "").strip().splitlines()
        cola = " | ".join(detalle[-3:]) if detalle else "sin detalle"
        # La causa de verdad viene en un JSON larguisimo ("error": "..."), a veces
        # por la otra salida: sin ella, un fallo de memoria parecia un archivo danado.
        causa = re.findall(r'"error":\s*"([^"]+)"', (proc.stdout or "") + (proc.stderr or ""))
        if causa:
            cola = causa[-1] + " | " + cola
        log(f"    -> fallo ({cola[:400]})")
        return False

    # Comprobamos que realmente haya salido un .md
    if not any(destino_tmp.rglob("*.md")):
        log("    -> termino sin generar Markdown")
        return False

    log(f"    -> OK con {backend}")
    return True


def convertir_uno(base, doc: Path, carpeta_salida: Path, backend_forzado, idioma,
                  solo_utiles=True, cuda=True):
    log(f"\n  {doc.name}")

    # Como en la app: si la calidad elegida falla, se prueba la liviana antes que
    # dejar el documento sin convertir.
    if backend_forzado:
        backends = [backend_forzado] if backend_forzado == "basic" else [backend_forzado, "basic"]
    else:
        backends = BACKENDS

    if not cuda and len(backends) > 1:
        log("    (sin CUDA disponible: se omiten los backends de GPU)")
        backends = ["basic"]

    with tempfile.TemporaryDirectory(prefix="mnru_") as tmp:
        tmp = Path(tmp)

        # --- Truco MAX_PATH: nombre corto durante el proceso ---
        corto = tmp / ("d" + doc.suffix.lower())
        shutil.copy2(doc, corto)
        salida_tmp = tmp / "out"
        salida_tmp.mkdir()

        exito = False
        for backend in backends:
            # Limpiamos restos de un intento anterior
            if any(salida_tmp.iterdir()):
                shutil.rmtree(salida_tmp)
                salida_tmp.mkdir()
            if ejecutar_mineru(base, corto, salida_tmp, backend, idioma):
                exito = True
                break

        if not exito:
            log("    NO se pudo convertir este documento con ningun backend.")
            return None
        global ultimo_backend
        ultimo_backend = backend

        # --- Mover el resultado a la carpeta que eligio el usuario ---
        # NUNCA se borra una carpeta del usuario. Antes habia un rmtree aqui:
        # "Informe.pdf" se llevaba por delante una carpeta "Informe" que podia
        # ser suya. Si el nombre esta ocupado, se escribe al lado con sufijo.
        nombre = nombre_de_salida(doc.stem)
        destino = carpeta_salida / nombre
        if destino.exists() and not carpeta_vacia(destino):
            n = 2
            while (carpeta_salida / f"{nombre}_{n}").exists():
                n += 1
            destino = carpeta_salida / f"{nombre}_{n}"
            log(f"    (ya existia {nombre}: se guarda en {destino.name})")
        destino.mkdir(parents=True, exist_ok=True)

        # mineru_v4.py deja out/<nombre>/<calidad>/... ; aplanamos
        raices = [p for p in salida_tmp.iterdir() if p.is_dir()]
        origen_real = raices[0] if len(raices) == 1 else salida_tmp

        hijos = list(origen_real.iterdir())
        if len(hijos) == 1 and hijos[0].is_dir() and hijos[0].name != "images":
            origen_real = hijos[0]

        descartados = 0
        for item in origen_real.rglob("*"):
            if item.is_file():
                relativo = item.relative_to(origen_real)
                if solo_utiles and not vale_la_pena(relativo):
                    descartados += 1
                    continue
                final = destino / relativo
                final.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, final)

        if descartados:
            log(f"    ({descartados} archivos auxiliares descartados)")

        # Devolvemos su nombre real a los archivos (venian como "d.md", "d_middle.json"...)
        md_principal = None
        for item in sorted(destino.rglob("*")):
            if not item.is_file():
                continue
            if item.stem == "d" or item.stem.startswith("d_"):
                nuevo = item.with_name(nombre + item.stem[1:] + item.suffix)
                if not nuevo.exists():
                    item.rename(nuevo)
                    item = nuevo
            if item.suffix.lower() == ".md" and md_principal is None:
                md_principal = item

        log(f"    guardado en: {destino}")
        return md_principal


def preparar_para_ia(md: Path, doc: Path, internet=False) -> Path:
    """Deja el .md listo para una IA (destilario.pulido). Si falla, el documento
    queda como lo dejo el motor: nunca tumba una conversion que salio bien.
    Devuelve el .md, que puede haber cambiado de nombre."""
    try:
        from destilario import pulido
        backend = ultimo_backend or ""
        r = pulido.pulir(md.parent, origen=doc.name, pdf=doc,
                         calidad=f"{NOMBRE_BACKEND.get(backend, '')} ({backend})".strip() if backend else None,
                         fecha=time.strftime("%Y-%m-%d"), zotero=True, internet=internet)
        if r["hecho"]:
            log(f"    preparado para IA: {pulido.resumen(r)}")
            if Path(r["carpeta"]) != md.parent:
                log(f"    guardado como: {Path(r['carpeta']).name}")
            return Path(r["md"]) if r["md"] else md
        log(f"    sin preparar para IA: {r['motivo']}")
    except Exception as e:
        log(f"    sin preparar para IA: {e}")
    return md


def main():
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("entrada", nargs="?", help="Archivo o carpeta a convertir")
    parser.add_argument("-o", "--salida", help="Carpeta de destino")
    parser.add_argument("-b", "--backend", choices=BACKENDS, help="Forzar un backend")
    parser.add_argument("--todo", action="store_true",
                        help="Guardar los nueve archivos que emite MinerU, no solo "
                             "los utiles (texto, figuras, paginas y diagnostico)")
    parser.add_argument("--sin-pulir", action="store_true",
                        help="No preparar el .md para IA y para Obsidian; dejarlo "
                             "tal como lo entrega el motor")
    parser.add_argument("--sin-figuras", action="store_true",
                        help="En maxima calidad, no transcribir lo que dicen las figuras "
                             "(es un 10 %% mas rapido)")
    parser.add_argument("--doi-en-internet", action="store_true",
                        help="Si Zotero no tiene el documento, buscar autores y ano por su "
                             "DOI en Crossref (solo se envia el DOI)")
    args = parser.parse_args()
    global FIGURAS
    FIGURAS = not args.sin_figuras

    log("=" * 58)
    log("  Destilario  -  Documentos a Markdown (motor MinerU)")
    log("=" * 58)

    entrada_txt = args.entrada or pedir("\nArrastra el PDF (o la carpeta) y pulsa Enter:\n> ")
    entrada = Path(limpiar_ruta(entrada_txt)).expanduser()

    if not entrada.exists():
        log(f"\nERROR: no existe la ruta:\n  {entrada}")
        input("\nEnter para cerrar...")
        sys.exit(1)

    salida_txt = args.salida or pedir("\nCarpeta donde quieres guardar el Markdown:\n> ")
    carpeta_salida = Path(limpiar_ruta(salida_txt)).expanduser()
    carpeta_salida.mkdir(parents=True, exist_ok=True)

    documentos = recolectar(entrada)
    if not documentos:
        log("\nNo hay documentos convertibles en esa ruta.")
        log("Formatos aceptados: " + ", ".join(sorted(EXTENSIONES)))
        input("\nEnter para cerrar...")
        sys.exit(1)

    base = comando_mineru()
    cuda = hay_cuda(base)

    log(f"\nDocumentos a convertir : {len(documentos)}")
    log(f"Carpeta de salida      : {carpeta_salida}")
    log(f"Aceleracion GPU        : {'si' if cuda else 'NO (solo pipeline, por CPU; ver reparar_gpu.bat)'}")
    log("\nLa primera vez se descargan los modelos (~2 GB). Paciencia.")
    log("-" * 58)

    generados = []
    for doc in documentos:
        try:
            resultado = convertir_uno(base, doc, carpeta_salida, args.backend,
                                      None, solo_utiles=not args.todo, cuda=cuda)
            if resultado:
                if not args.sin_pulir:
                    resultado = preparar_para_ia(resultado, doc, internet=args.doi_en_internet)
                generados.append(resultado)
        except KeyboardInterrupt:
            log("\nCancelado.")
            sys.exit(130)
        except Exception as e:
            log(f"    ERROR inesperado: {e}")

    log("\n" + "=" * 58)
    log(f"  Listo: {len(generados)} de {len(documentos)} convertidos")
    log(f"  Estan en: {carpeta_salida}")
    log("=" * 58)

    if not args.entrada:
        input("\nEnter para cerrar...")


if __name__ == "__main__":
    main()
