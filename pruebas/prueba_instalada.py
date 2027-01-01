# -*- coding: utf-8 -*-
"""Prueba de punta a punta de una instalación: convierte un PDF inventado y lo cita.

Usa el motor de verdad, así que tarda unos minutos sin tarjeta NVIDIA. No toca
los ajustes ni la Biblioteca de la app.

    python pruebas\\prueba_instalada.py CARPETA_NUEVA
"""
from pathlib import Path
import subprocess
import sys

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from destilario import biblioteca as B  # noqa: E402

TITULO = "El aprendizaje de los tejedores de canastos"
PAGINAS = {
    41: "Los tejedores de esta aldea inventada aprenden mirando durante meses antes de tocar la "
        "primera fibra. Nadie les explica la regla: la descubren cuando el canasto se deforma y "
        "tienen que volver a empezar.",
    42: "La paciencia del aprendiz crece con cada canasto deshecho. Por eso los maestros guardan "
        "los errores en una repisa a la vista de todos, junto a las piezas terminadas del mercado.",
}


def crear_pdf(ruta: Path) -> None:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

    estilos = getSampleStyleSheet()
    partes = [Paragraph(TITULO, estilos["Title"]), Spacer(1, 20)]
    for i, texto in enumerate(PAGINAS.values()):
        if i:
            partes.append(PageBreak())
        partes += [Paragraph(texto, estilos["BodyText"]), Spacer(1, 12)]

    def numero(lienzo, doc):
        lienzo.drawCentredString(letter[0] / 2, 40, str(min(PAGINAS) + doc.page - 1))

    SimpleDocTemplate(str(ruta), pagesize=letter).build(partes, onFirstPage=numero, onLaterPages=numero)


def main() -> None:
    carpeta = Path(sys.argv[1]).resolve()
    salida = carpeta / "Convertidos"
    salida.mkdir(parents=True)
    pdf = carpeta / "Pérez (2020) - Los tejedores.pdf"
    crear_pdf(pdf)

    r = subprocess.run([sys.executable, "-X", "utf8", str(RAIZ / "convertir.py"), str(pdf), "-o", str(salida)],
                       stdin=subprocess.DEVNULL)
    assert r.returncode == 0, f"convertir.py salió con {r.returncode}"
    md = list(salida.rglob("*.md"))
    assert len(md) == 1, f"se esperaba un .md y hay {md}"
    texto = " ".join(md[0].read_text(encoding="utf-8").split())
    for esperado in PAGINAS.values():
        assert esperado in texto, f"falta en el .md: {esperado}\n\n{texto}"

    b = B.Biblioteca(carpeta / "indice.db")
    b.actualizar([salida], usar_zotero=False)
    hallados = b.buscar("canasto deshecho")[0]
    assert hallados, "la Biblioteca no encuentra el pasaje"
    cita = B.con_cita(hallados[0], "canasto deshecho")
    b.cerrar()
    print("Cita:", cita)
    assert cita == f"“{PAGINAS[42].rstrip('.')}” (Pérez, 2020, p. 42).", cita
    print("bien: se convirtió, se encontró y se citó")


if __name__ == "__main__":
    main()
