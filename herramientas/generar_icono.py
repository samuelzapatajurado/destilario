# -*- coding: utf-8 -*-
"""Generador del icono de Destilario: un alambique/matraz geométrico destilando
conocimiento estructurado en una gota luminosa azul cobalto.

Cada tamaño se dibuja a 4x con nivel de detalle adaptado y reducción en RGBa
premultiplicado (sin halo oscuro en los bordes):
    16, 20 y 24 px   matraz limpio y gota luminosa central
    32 y 40 px       matraz con líquido mineral y brillo
    48 px en adelante composición completa: hoja de origen + matraz + gota destilada

Uso:
    C:\\Herramientas\\mineru4\\.venv\\Scripts\\python.exe herramientas\\generar_icono.py
"""
from pathlib import Path

from PIL import Image, ImageDraw

N = 512
SS = 4

FONDO = (24, 34, 48, 255)         # tinta pizarra profunda (#182230)
BORDE_PLACA = (42, 58, 80, 255)
HOJA = (246, 243, 236, 255)       # papel cálido (#F6F3EC)
HOJA_LINEA = (182, 175, 164, 255)
HOJA_TITULO = (48, 60, 78, 255)
VIDRIO = (219, 234, 254, 255)     # borde del matraz (#DBEAFE)
VIDRIO_FONDO = (30, 44, 66, 255)
AZUL_CLARO = (110, 162, 255, 255) # #6EA2FF
AZUL_MEDIO = (59, 130, 246, 255)  # #3B82F6
AZUL_PROFUNDO = (36, 82, 166, 255)# #2452A6
GOTA_BRILLO = (232, 243, 255, 255)


def pts(lista):
    return [(x * SS, y * SS) for x, y in lista]


def trazo(d, puntos, color, ancho):
    p = pts(puntos)
    w = int(ancho * SS)
    d.line(p, fill=color, width=w, joint="curve")
    r = w / 2
    for x, y in (p[0], p[-1]):
        d.ellipse((x - r, y - r, x + r, y + r), fill=color)


def dibujar_hoja(d, con_lineas):
    """Documento de origen detrás del matraz."""
    x0, y0, x1, y1 = 84, 78, 286, 360
    d.rounded_rectangle((x0 * SS, y0 * SS, x1 * SS, y1 * SS), radius=22 * SS, fill=HOJA)
    if con_lineas:
        trazo(d, [(120, 134), (218, 134)], HOJA_TITULO, 18)
        for y, x2 in ((182, 250), (220, 244), (258, 212)):
            trazo(d, [(120, y), (x2, y)], HOJA_LINEA, 12)


def dibujar_matraz(d, cx, cy, k, simple=False):
    """Matraz cónico estilizado con líquido mineral azul y gota destilada."""
    def p(x, y):
        return (cx + x * k, cy + y * k)

    # Silueta de recorte para separar el matraz de la hoja
    if not simple:
        recorte = [
            p(-62, -152), p(62, -152), p(62, -124), p(46, -124), p(44, -62),
            p(136, 86), p(114, 146), p(-114, 146), p(-136, 86), p(-44, -62), p(-46, -124), p(-62, -124),
        ]
        d.polygon(pts(recorte), fill=FONDO)

    # Interior del matraz
    cuerpo = [
        p(-28, -138), p(28, -138), p(28, -56),
        p(116, 86), p(96, 128), p(-96, 128), p(-116, 86), p(-28, -56),
    ]
    d.polygon(pts(cuerpo), fill=VIDRIO_FONDO)

    # Líquido mineral en la base del matraz
    liq_fondo = [p(-74, 24), p(74, 24), p(110, 84), p(92, 122), p(-92, 122), p(-110, 84)]
    d.polygon(pts(liq_fondo), fill=AZUL_PROFUNDO)

    liq_frente = [p(-72, 24), p(72, 24), p(96, 66), p(-96, 66)]
    d.polygon(pts(liq_frente), fill=AZUL_MEDIO)

    # Contorno del matraz (cuello y cuerpo)
    grosor = max(14, int(18 * k))
    contorno = [
        p(-34, -138), p(-28, -56), p(-114, 86),
        p(-94, 126), p(94, 126), p(114, 86), p(28, -56), p(34, -138),
    ]
    trazo(d, contorno, VIDRIO, grosor)
    trazo(d, [p(-48, -138), p(48, -138)], VIDRIO, grosor)

    # Gota luminosa destilada (esencia del conocimiento)
    gx, gy = p(0, 74)
    gr = 24 * k
    gota = [
        (gx, gy - gr * 1.45),
        (gx + gr * 0.92, gy + gr * 0.1),
        (gx + gr * 0.65, gy + gr * 0.85),
        (gx, gy + gr * 1.05),
        (gx - gr * 0.65, gy + gr * 0.85),
        (gx - gr * 0.92, gy + gr * 0.1),
    ]
    d.polygon(pts(gota), fill=GOTA_BRILLO)

    # Pequeña chispa ascendente dentro del cuello en tamaños grandes
    if not simple:
        bx, by = p(0, -14)
        br = 13 * k
        d.ellipse(((bx - br) * SS, (by - br) * SS, (bx + br) * SS, (by + br) * SS), fill=AZUL_CLARO)


def dibujar(tam):
    im = Image.new("RGBA", (N * SS, N * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle(
        (20 * SS, 20 * SS, 492 * SS, 492 * SS),
        radius=108 * SS,
        fill=FONDO,
        outline=BORDE_PLACA,
        width=6 * SS,
    )
    if tam <= 24:
        dibujar_matraz(d, 256, 262, 1.18, simple=True)
    elif tam <= 40:
        dibujar_hoja(d, con_lineas=False)
        dibujar_matraz(d, 304, 306, 0.88, simple=True)
    else:
        dibujar_hoja(d, con_lineas=True)
        dibujar_matraz(d, 306, 304, 0.86, simple=False)
    return im.convert("RGBa").resize((tam, tam), Image.LANCZOS).convert("RGBA")


def main():
    raiz = Path(__file__).resolve().parent.parent
    tamanos = [16, 20, 24, 32, 40, 48, 64, 128, 256]
    imagenes = [dibujar(t) for t in tamanos]
    dibujar(512).save(raiz / "destilario_512.png")
    imagenes[-1].save(
        raiz / "destilario.ico",
        format="ICO",
        sizes=[(t, t) for t in tamanos],
        append_images=imagenes[:-1],
    )
    print(f"Iconos generados en {raiz}: destilario.ico y destilario_512.png")


if __name__ == "__main__":
    main()
