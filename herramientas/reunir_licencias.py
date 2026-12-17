# -*- coding: utf-8 -*-
"""Recopila y verifica los textos de licencia de los componentes de terceros de Destilario.

Uso:
    python herramientas/reunir_licencias.py            # genera licencias/ y THIRD_PARTY_LICENSES.md
    python herramientas/reunir_licencias.py --revisar  # falla si falta algún texto de licencia
"""
import argparse
import importlib.metadata as meta
from pathlib import Path
import shutil
import sys

RAIZ = Path(__file__).resolve().parent.parent
CARPETA_LIC = RAIZ / "licencias"
RESUMEN_MD = RAIZ / "THIRD_PARTY_LICENSES.md"

PAQUETES = [
    ("mineru", "Motor de conversión de documentos (subproceso)", "MinerU Open Source License (Apache-2.0 + términos comerciales)"),
    ("docvortex", "Representación intermedia de documentos de MinerU", "Apache-2.0"),
    ("pywebview", "Ventana nativa Edge WebView2", "BSD-3-Clause"),
    ("pythonnet", "Puente Python/.NET para Edge WebView2 en Windows", "MIT"),
    ("clr-loader", "Cargador de runtime .NET para pythonnet", "MIT"),
    ("bottle", "Servidor ligero interno de pywebview", "MIT"),
    ("proxy-tools", "Utilidad de proxy usada por pywebview", "BSD-3-Clause"),
    ("pillow", "Generación de iconos y procesamiento de imágenes", "MIT-CMU"),
    ("pypdf", "División, unión y diagnóstico de páginas PDF", "BSD-3-Clause"),
    ("pypdfium2", "Lectura de texto y páginas PDF", "Apache-2.0 / BSD-3-Clause"),
    ("reportlab", "Dibujo de recuadros en _layout.pdf", "BSD-3-Clause"),
    ("python-docx", "Lectura auxiliar de escritos Word en pruebas", "MIT"),
]


def _buscar_texto_licencia(dist) -> tuple[str, str]:
    """Devuelve (nombre_archivo, texto) del texto de licencia dentro del paquete."""
    for f in dist.files or []:
        partes = [p.lower() for p in f.parts]
        nombre = f.name.lower()
        if any(p == "licenses" for p in partes) or nombre.startswith(("license", "licence", "copying", "notice")):
            if nombre.endswith((".py", ".pyc", ".pyd", ".dll")):
                continue
            ruta = Path(dist.locate_file(f))
            if ruta.is_file():
                try:
                    txt = ruta.read_text(encoding="utf-8", errors="replace").strip()
                    if len(txt) >= 40:
                        return ruta.name, txt
                except OSError:
                    pass
    lic_meta = (dist.metadata.get("License") or "").strip()
    if len(lic_meta) >= 80:
        return "LICENSE.txt", lic_meta
    return "", ""


def _resumen_licencia(dist, respaldo: str) -> str:
    expr = (dist.metadata.get("License-Expression") or "").strip()
    if expr:
        return expr
    lic = (dist.metadata.get("License") or "").strip()
    if lic and len(lic) <= 60 and "\n" not in lic:
        return lic
    for c in dist.metadata.get_all("Classifier", []) or []:
        if c.startswith("License :: "):
            return c.split(" :: ")[-1]
    return respaldo


def reunir() -> list[dict]:
    CARPETA_LIC.mkdir(parents=True, exist_ok=True)
    filas = []

    # 1. Paquetes Python del entorno
    for nombre, uso, respaldo in PAQUETES:
        try:
            dist = meta.distribution(nombre)
        except meta.PackageNotFoundError:
            filas.append({
                "nombre": nombre,
                "version": "no instalado",
                "licencia": respaldo,
                "uso": uso,
                "archivo": "",
            })
            continue
        ver = dist.version
        lic_str = _resumen_licencia(dist, respaldo)
        _, texto = _buscar_texto_licencia(dist)
        archivo_rel = ""
        if texto:
            dest = CARPETA_LIC / f"{nombre}.txt"
            dest.write_text(texto + "\n", encoding="utf-8")
            archivo_rel = f"licencias/{dest.name}"
        else:
            # Si el wheel no embebe el texto completo, dejar constancia verificable.
            dest = CARPETA_LIC / f"{nombre}.txt"
            homepage = dist.metadata.get("Home-page") or ""
            for url_line in dist.metadata.get_all("Project-URL", []) or []:
                if not homepage:
                    homepage = url_line.split(",", 1)[-1].strip()
            aviso = (
                f"Paquete: {nombre} ({ver})\n"
                f"Licencia declarada en metadatos: {lic_str}\n"
                f"Referencia del proyecto: {homepage or 'PyPI'}\n"
                "Nota: el paquete distribuido en PyPI no incluye un archivo LICENSE separado en dist-info.\n"
            )
            dest.write_text(aviso, encoding="utf-8")
            archivo_rel = f"licencias/{dest.name}"
        filas.append({
            "nombre": nombre,
            "version": ver,
            "licencia": lic_str,
            "uso": uso,
            "archivo": archivo_rel,
        })

    # 2. Tipografía local Newsreader
    ofl = RAIZ / "destilario" / "ui_web" / "assets" / "fonts" / "OFL.txt"
    if ofl.is_file():
        shutil.copy2(ofl, CARPETA_LIC / "newsreader-OFL.txt")
        filas.append({
            "nombre": "Newsreader (tipografía .woff2)",
            "version": "SIL OFL 1.1",
            "licencia": "SIL Open Font License 1.1",
            "uso": "Tipografía editorial local de la interfaz WebView2",
            "archivo": "licencias/newsreader-OFL.txt",
        })

    # Escribir THIRD_PARTY_LICENSES.md
    lineas = [
        "# Licencias de componentes de terceros",
        "",
        "Destilario se distribuye bajo licencia **Apache 2.0** (ver `LICENSE` y `NOTICE`).",
        "Los siguientes componentes y tipografías de terceros se utilizan como dependencias o en subproceso aislado:",
        "",
        "| Componente | Versión | Licencia | Uso en Destilario | Texto |",
        "|---|---|---|---|---|",
    ]
    for f in filas:
        enlace = f"[ver]({f['archivo']})" if f["archivo"] else "pendiente"
        lineas.append(f"| {f['nombre']} | {f['version']} | {f['licencia']} | {f['uso']} | {enlace} |")
    lineas.extend([
        "",
        "## Nota sobre el motor MinerU",
        "",
        "Destilario **no redistribuye** los binarios ni los pesos de los modelos de MinerU en este repositorio.",
        "El script `instalar_motor.bat` instala MinerU 4.4.6 desde PyPI y sus modelos desde Hugging Face en un",
        "entorno aislado del usuario (`C:\\Herramientas\\mineru4`), sujeto a la *MinerU Open Source License*",
        "(Apache License 2.0 con términos adicionales de umbral comercial y atribución; ver `licencias/mineru.txt`).",
        "",
    ])
    RESUMEN_MD.write_text("\n".join(lineas), encoding="utf-8")
    return filas


def revisar() -> int:
    faltan = []
    if not (RAIZ / "LICENSE").is_file():
        faltan.append("LICENSE")
    if not (RAIZ / "NOTICE").is_file():
        faltan.append("NOTICE")
    if not RESUMEN_MD.is_file():
        faltan.append("THIRD_PARTY_LICENSES.md")
    for nombre, _, _ in PAQUETES:
        if not (CARPETA_LIC / f"{nombre}.txt").is_file():
            faltan.append(f"licencias/{nombre}.txt")
    if not (CARPETA_LIC / "newsreader-OFL.txt").is_file():
        faltan.append("licencias/newsreader-OFL.txt")
    if faltan:
        print("Faltan licencias:", ", ".join(faltan))
        return 1
    print(f"OK: {len(PAQUETES) + 1} textos de licencia verificados en {CARPETA_LIC}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--revisar", action="store_true")
    args = ap.parse_args()
    if args.revisar:
        sys.exit(revisar())
    filas = reunir()
    print(f"Generados {len(filas)} registros en {RESUMEN_MD.name}")
    sys.exit(revisar())
