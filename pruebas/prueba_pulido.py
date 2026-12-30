# -*- coding: utf-8 -*-
"""Pruebas de mineru_pulido.py sobre una conversion inventada, pequena.

No convierte nada ni usa la tarjeta grafica: arma en una carpeta temporal lo
que deja MinerU (el .md, el _content_list.json y la carpeta images) y revisa
que el pulido haga lo que promete y nada mas.

Uso, con cualquier Python 3:

    python prueba_pulido.py
"""
import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from destilario import pulido as M  # noqa: E402

ICONO = "a" * 64 + ".jpg"
FIGURA = "b" * 64 + ".jpg"
TABLA = "c" * 64 + ".jpg"
SUELTA = "d" * 64 + ".jpg"     # una imagen que ningun bloque nombra
CUERPO = "<table><tr><td>Grupo</td><td>Media</td></tr><tr><td>A</td><td>3,2</td></tr></table>"
RELLENO = "Relleno sin relación con lo demás. " * 120      # unas 4 000 letras

MD = f"""# Un estudio de prueba

![](images/{ICONO})

Primer párrafo, en la página uno.

## Método

Segundo párrafo, ya en la página dos.

Figure 2. Resultados por grupo.{'  '}
![](images/{FIGURA})

Table 1. Medias por grupo.

{CUERPO}

{RELLENO}

Tercer párrafo, en la página tres.

Los participantes firmaron el consentimiento informado antes de empezar.
"""

BLOQUES = [
    {"type": "text", "text": "Un estudio de prueba", "text_level": 1, "page_idx": 0},
    {"type": "image", "img_path": f"images/{ICONO}", "image_caption": [], "image_footnote": [],
     "bbox": [50, 50, 90, 80], "page_idx": 0},
    {"type": "text", "text": "Primer párrafo, en la página uno.", "page_idx": 0},
    {"type": "header", "text": "Revista de Prueba", "page_idx": 1},
    {"type": "page_number", "text": "1 0 1", "page_idx": 1},
    {"type": "text", "text": "Método", "text_level": 2, "page_idx": 1},
    {"type": "text", "text": "Segundo párrafo, ya en la página dos.", "page_idx": 1},
    {"type": "image", "img_path": f"images/{FIGURA}", "image_caption": ["Figure 2. Resultados por grupo."],
     "image_footnote": [], "bbox": [100, 300, 700, 600], "page_idx": 1},
    {"type": "table", "img_path": f"images/{TABLA}", "table_caption": ["Table 1. Medias por grupo."],
     "table_footnote": [], "table_body": CUERPO, "bbox": [100, 620, 900, 800], "page_idx": 1},
    {"type": "text", "text": RELLENO.strip(), "page_idx": 1},
    # Una nota al pie: el motor la detecta y no la escribe en el Markdown.
    {"type": "page_footnote", "text": "<sup>1</sup> Solo se contaron los grupos completos.", "page_idx": 1},
    # Un bloque que el motor detecto y no escribio en el Markdown, y que empieza
    # igual que un parrafo de mas abajo: no debe arrastrar la marca hasta alli.
    {"type": "text", "text": "Los participantes firmaron el consentimiento informado y se fueron.",
     "page_idx": 2},
    {"type": "page_number", "text": "<sup>1</sup>0<sub>2</sub>", "page_idx": 2},
    {"type": "text", "text": "Tercer párrafo, en la página tres.", "page_idx": 2},
    {"type": "text", "text": "Los participantes firmaron el consentimiento informado antes de empezar.",
     "page_idx": 2},
]


def armar(base, con_json=True):
    carpeta = Path(base) / "Estudio de prueba"
    (carpeta / "images").mkdir(parents=True)
    for nombre in (ICONO, FIGURA, TABLA, SUELTA):
        (carpeta / "images" / nombre).write_bytes(b"jpg")
    (carpeta / "Estudio de prueba.md").write_text(MD, encoding="utf-8", newline="")
    if con_json:
        (carpeta / "Estudio de prueba_content_list.json").write_text(
            json.dumps(BLOQUES, ensure_ascii=False, indent=4), encoding="utf-8")
    return carpeta


def leer(carpeta):
    return (carpeta / "Estudio de prueba.md").read_bytes().decode("utf-8")


def prueba_completa():
    with tempfile.TemporaryDirectory() as tmp:
        carpeta = armar(tmp)
        # Sin renombrar, para seguir leyendo la carpeta por su nombre.
        r = M.pulir(carpeta, origen="Estudio de prueba.pdf", calidad="máxima calidad (hybrid-auto-engine)",
                    version="3.4.4", fecha="2026-10-12", renombrar=False)
        assert r["hecho"], r
        assert (r["paginas"], r["marcadas"], r["figuras"], r["tablas"], r["iconos"], r["enlaces"],
                r["notas"]) == (3, 3, 1, 1, 1, 1, 1), r
        # Sin el PDF a mano, el titulo sale del primer titulo del texto (2026-10-16)
        assert r["carpeta"] == carpeta and r["titulo"] == "Un estudio de prueba", r["titulo"]
        md = leer(carpeta)

        # Encabezado
        cabeza = md[:md.index("\n---", 3)]
        for renglon in ('origen: "Estudio de prueba.pdf"', "paginas: 3", 'paginas_impresas: "101-102"',
                        "convertido: 2026-10-12", 'motor: "MinerU 3.4.4"', "figuras: 1", "tablas: 1",
                        "iconos_omitidos: 1", "notas_al_pie: 1", "preparado_para_ia: true"):
            assert renglon in cabeza, renglon

        # Marcas de pagina, cada una delante del primer bloque de su pagina
        assert "<!-- p. 1 del PDF -->\n\n# Un estudio de prueba" in md
        assert "<!-- p. 2 del PDF; p. 101 impresa -->\n\n## Método" in md
        assert "<!-- p. 3 del PDF; p. 102 impresa -->\n\nTercer párrafo" in md
        assert len(re.findall(r"<!-- p\. \d+ del PDF", md)) == 3

        # La nota al pie de la pagina dos, al final de esa pagina
        assert ("> Nota al pie: <sup>1</sup> Solo se contaron los grupos completos.\n\n"
                "<!-- p. 3 del PDF; p. 102 impresa -->") in md

        # Figura con nombre y descripcion; icono fuera del texto; tabla enlazada
        # (los dos espacios del final del pie son un salto de renglon de Markdown: se conservan)
        assert ("Figure 2. Resultados por grupo.  \n"
                "![Figure 2. Resultados por grupo.](images/p02_figura2_bbbbbb.jpg)") in md
        assert ICONO not in md and "icono" not in md.split("\n---", 1)[1]
        assert CUERPO + "\n\n[Recorte original de la tabla 1, p. 2](images/p02_tabla1_cccccc.jpg)" in md

        # Los archivos estan donde el texto y el JSON dicen
        img = carpeta / "images"
        assert sorted(p.relative_to(img).as_posix() for p in img.rglob("*") if p.is_file()) == [
            SUELTA, "iconos/p01_icono_a_aaaaaa.jpg", "p02_figura2_bbbbbb.jpg", "p02_tabla1_cccccc.jpg"]
        bloques = json.loads((carpeta / "Estudio de prueba_content_list.json").read_text(encoding="utf-8"))
        rutas = [b["img_path"] for b in bloques if b.get("img_path")]
        assert rutas == ["images/iconos/p01_icono_a_aaaaaa.jpg", "images/p02_figura2_bbbbbb.jpg",
                         "images/p02_tabla1_cccccc.jpg"]
        assert all((carpeta / x).is_file() for x in rutas)

        # No se pierde ni se cambia una letra del texto original
        resto = re.sub(r"\A---\n.*?\n---\n", "", md, flags=re.S)
        resto = re.sub(r"<!--.*?-->", "", resto, flags=re.S)
        resto = re.sub(r"(?m)^> Nota al pie: .*$", "", resto)
        resto = re.sub(r"\[Recorte original de [^\]]*\]\([^)]*\)", "", resto)
        resto = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", resto)
        original = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", MD)
        assert re.sub(r"\s+", "", resto) == re.sub(r"\s+", "", original)

        # La segunda pasada no toca nada
        r2 = M.pulir(carpeta)
        assert not r2["hecho"] and r2["motivo"] == "ya estaba preparado", r2
        assert leer(carpeta) == md


def prueba_sin_json():
    with tempfile.TemporaryDirectory() as tmp:
        carpeta = armar(tmp, con_json=False)
        r = M.pulir(carpeta)
        assert not r["hecho"] and "bloques" in r["motivo"], r
        assert leer(carpeta) == MD
        assert (carpeta / "images" / FIGURA).is_file()


def prueba_fines_de_linea():
    """Si el Markdown venia con fines de linea de Windows, sale igual."""
    with tempfile.TemporaryDirectory() as tmp:
        carpeta = armar(tmp)
        ruta = carpeta / "Estudio de prueba.md"
        ruta.write_bytes(MD.replace("\n", "\r\n").encode("utf-8"))
        assert M.pulir(carpeta, renombrar=False)["hecho"]
        crudo = ruta.read_bytes().decode("utf-8")
        assert "\r\n" in crudo and "\n" not in crudo.replace("\r\n", "")


def prueba_paginas_impresas():
    def pn(pag, texto):
        return {"type": "page_number", "text": texto, "page_idx": pag - 1}

    # Dos lecturas que coinciden rellenan las paginas de en medio, y no mas
    assert M.paginas_impresas([pn(2, "378"), pn(5, "3 8 1")]) == {2: "378", 3: "379", 4: "380", 5: "381"}
    # Una lectura que no cuadra con las demas se corrige con la mayoria
    assert M.paginas_impresas([pn(2, "30"), pn(3, "81"), pn(4, "32")]) == {2: "30", 3: "31", 4: "32"}
    # Una sola lectura se respeta, sin extenderla
    assert M.paginas_impresas([pn(4, "Page 7 of 20")]) == {4: "7"}
    # Los romanos de las paginas preliminares se conservan
    assert M.paginas_impresas([pn(1, "ii"), pn(3, "1"), pn(4, "2")]) == {1: "ii", 3: "1", 4: "2"}
    assert M.paginas_impresas([]) == {}


def prueba_nombres():
    def fig(pag, pie, tipo="image", n=0):
        return {"type": tipo, "img_path": f"images/{n:064x}.jpg", f"{tipo}_caption": [pie] if pie else [],
                "bbox": [0, 0, 500, 500], "page_idx": pag - 1}

    with tempfile.TemporaryDirectory() as tmp:
        carpeta = Path(tmp)
        (carpeta / "images").mkdir()
        bloques = [fig(3, "Fig. 1. Diagrama", n=1), fig(3, "FIGURE 1 (continued)", n=2),
                   fig(4, "", n=3), fig(4, "", n=4), fig(12, "Tabla 3. Resumen", "table", n=5),
                   fig(12, "Cuadro II: comparación", "table", n=6), fig(12, "Table of contents", n=7)]
        for b in bloques:
            (carpeta / b["img_path"]).write_bytes(b"jpg")
        nombres = [f["nuevo"].name for f in M.planear_imagenes(bloques, carpeta)]
        # La cola de seis letras sale del codigo original: es lo que impide que
        # dos articulos del mismo vault tengan cada uno su "p03_figura1.jpg".
        assert nombres == ["p03_figura1_000000.jpg", "p03_figura1_b_000000.jpg", "p04_imagen_a_000000.jpg",
                           "p04_imagen_b_000000.jpg", "p12_tabla3_000000.jpg", "p12_tablaII_000000.jpg",
                           "p12_imagen_a_000000.jpg"], nombres


def prueba_notas_al_pie():
    n1 = "Esta es la nota de la página uno."
    n2 = "Esta es la nota de\nla página dos."
    n4 = "<sup>3</sup> Esta es la nota de la página cuatro."
    bloques = [{"type": "page_footnote", "text": n1, "page_idx": 0},
               {"type": "page_footnote", "text": n2, "page_idx": 1},
               {"type": "page_footnote", "text": n4, "page_idx": 3},
               {"type": "page_footnote", "text": "  ", "page_idx": 3}]
    notas = M.notas_al_pie(bloques)
    assert notas == {1: [n1], 2: [n2.replace("\n", " ")], 4: [n4]}
    # La pagina 2 no tiene marca: su nota va antes de la siguiente que si tenga.
    md = M.poner_marcas("uno\n\ntres\n\ncuatro\n", [(0, 1), (5, 3), (11, 4)], {}, notas)
    assert md == ("<!-- p. 1 del PDF -->\n\nuno\n\n"
                  f"> Nota al pie: {n1}\n\n> Nota al pie: {n2.replace(chr(10), ' ')}\n\n"
                  "<!-- p. 3 del PDF -->\n\ntres\n\n"
                  "<!-- p. 4 del PDF -->\n\ncuatro\n\n"
                  f"> Nota al pie: {n4}\n"), md

    # Los pedazos que el motor toma por notas se quedan fuera. Son los de un
    # articulo real de Samuel (Sitzmann, 2011), junto a sus notas de verdad.
    pedazos = ["N  4,920). N = 4,920).", "d  .55 (k  42,", "<sup>Q</sup>B =",
               "<sup>χ 2(3)</sup> = <sup>3.63,</sup> <sup>p</sup> <sup>></sup> <sup>.05.</sup> χ2(3) = 3.63, p > .05."]
    # Los avisos de copyright o de licencia de la revista tampoco (pedido de Samuel, 2026-10-29)
    avisos = ["-C 2011 Wiley Periodicals, Inc.",
              "1747-938X/" + chr(0xA9) + " 2023 The Authors. Published by Elsevier Ltd. This is an open access "
              "article under the CC BY license (http://creativecommons.org/licenses/by/4.0/).",
              "Copyright (c) 2015 Taylor & Francis Group, LLC. All rights reserved."]
    reales = ["<sup>2</sup>One outlier was identified in this study.",
              "E-mail address: Ann.DeSmet@ugent.be (A. DeSmet).",
              "<sup>1</sup> Universidad de los Andes, Bogotá, Colombia",
              "<sup>2</sup> Concordia University, Montreal, Canada",      # filiacion corta: se queda
              "Received 5 March 2022; Received in revised form 11 November 2022; Accepted 25 January 2023",
              "1 Son aquellas editoriales o revistas que se caracterizan por no tener un rigor académico."]
    assert [x for x in pedazos + avisos + reales if M.es_nota(x)] == reales
    assert all(M.es_copyright(x) for x in avisos) and not any(M.es_copyright(x) for x in reales)
    # Una nota larga que menciona derechos sigue siendo nota
    larga = ("<sup>3</sup> El cuestionario usado tiene copyright de sus autores, que autorizaron su uso para "
             "este estudio con estudiantes de tres colegios públicos de Medellín durante el segundo semestre "
             "de 2019, siempre que no se publicaran los ítems completos ni se usaran con fines comerciales, "
             "y que los resultados se compartieran con las instituciones participantes al terminar el "
             "análisis de los datos y la redacción del informe final para la secretaría.")
    assert M.es_nota(larga)
    assert not M.es_nota(None) and not M.es_nota("")
    # El motor 4.4 las deja tambien en el Markdown, con HTML: no deben salir dos veces
    cruda = '<small><span class="docvortex-page-footnote" data-block-type="page_footnote" style="color:#6b7280">' \
            'Una nota de <em>prueba</em></span></small>'
    con_notas = f"uno\n\n{cruda}\n\n{cruda}\n\ndos <small>chico</small>\n\n{cruda}\n"
    assert M.sin_notas_del_motor(con_notas, bloques) == "uno\n\ndos <small>chico</small>\n\n"
    assert M.sin_notas_del_motor(con_notas, [{"type": "text", "text": "uno"}]) == con_notas
    # Sin marcas (documento de una pagina), las notas van al final
    assert M.poner_marcas("texto\n", [], {}, {1: ["suelta"]}) == "texto\n\n> Nota al pie: suelta\n"


def prueba_jerarquia():
    def niveles(md, titulo=""):
        return [l for l in M.jerarquia(md, titulo)[0].split("\n") if l.startswith("#")]

    # Numerados y todos al mismo nivel, como los deja la calidad equilibrada
    plano = "\n\n".join(["# Un título largo", "# a b s t r a c t", "# 1. Introducción", "# 2. Método",
                         "# 2.1. Participantes", "# Nota sobre la muestra", "# 2.1.1. Edad", "# 3. Resultados",
                         "# Agradecimientos", "# Referencias"])
    assert niveles(plano) == ["# Un título largo", "## a b s t r a c t", "## 1. Introducción", "## 2. Método",
                              "### 2.1. Participantes", "#### Nota sobre la muestra", "#### 2.1.1. Edad",
                              "## 3. Resultados", "## Agradecimientos", "## Referencias"]
    # Si el PDF dice cual es el titulo, manda sobre "el primero"
    autor = "# Pérez y Gómez\n\n# Un título largo\n\n# 1. Uno\n\n# 2. Dos\n\n# 3. Tres"
    assert niveles(autor, "Un título largo")[:2] == ["## Pérez y Gómez", "# Un título largo"]

    # Sin numeros: secciones en mayusculas y subsecciones no
    mayus = "\n\n".join(["# Título", "## INTRODUCCIÓN", "## MÉTODO", "## Participantes", "## Medidas",
                         "## RESULTADOS", "## REFERENCIAS"])
    assert niveles(mayus) == ["# Título", "## INTRODUCCIÓN", "## MÉTODO", "### Participantes", "### Medidas",
                              "## RESULTADOS", "## REFERENCIAS"]

    # Sin ninguna pista se dejan como estan
    nada = "# Título\n\n## Method\n\n## Participants\n\n## Results\n\n## APPENDIX\n\n## References"
    assert M.jerarquia(nada) == (nada, 0)
    # Una lista numerada que el motor tomo por titulos (vuelve a empezar en 1) no cuenta
    lista = "# Título\n\n## 1. Primera pregunta\n\n## 2. Segunda\n\n## 1. Otra vez\n\n## 2. Y otra"
    assert M.jerarquia(lista) == (lista, 0)
    # Lo que hay dentro de un bloque de codigo no es un titulo
    codigo = "# Título\n\n```\n# comentario\n```\n\n# 1. Uno\n\n# 2. Dos\n\n# 3. Tres"
    assert "\n# comentario\n" in M.jerarquia(codigo)[0]


def prueba_titulo_y_nombre():
    texto = "# Civic Play and Civic Gaps: Can Life Simulation Games Advance Educational Equity?\n\nTexto."
    # Se devuelve el titulo como esta escrito en el texto: completo y con sus guiones,
    # aunque el PDF lo traiga cortado o sin ellos.
    completo = "Civic Play and Civic Gaps: Can Life Simulation Games Advance Educational Equity?"
    assert M.titulo_confirmado("Civic Play and Civic Gaps: Can Life Simulation Games", texto) == completo
    assert M.titulo_confirmado("A METAANALYTIC EXAMINATION OF COMPUTERBASED GAMES",
                               "# A META-ANALYTIC EXAMINATION OF COMPUTER-BASED GAMES\n\nTexto.") \
        == "A META-ANALYTIC EXAMINATION OF COMPUTER-BASED GAMES"
    # Si aparece en el texto pero no como renglon propio, se queda la version del PDF
    assert M.titulo_confirmado("Un título que va en medio", "Nota: Un título que va en medio de otra cosa.") \
        == "Un título que va en medio"
    # Lo que muchos PDF traen en ese campo y no es un titulo
    for falso in ("Microsoft PowerPoint - Clase 3", "front-1-4438.rtf (Greek Science)", "CamScanner 9-10-26",
                  "about:blank", "Corto", "Un título que no aparece en el texto"):
        assert M.titulo_confirmado(falso, texto) == "", falso

    n = M.nombre_de_archivo
    assert n("Año: ¿qué pasó? <1/2>") == "Ano ¿que paso 1 2"
    assert n("School-based teaching for democracy: A systematic review of teaching methods in quantitative "
             "intervention studies") == "School-based teaching for democracy"
    assert n("The efficacy of the Friendly Attac serious digital game to promote prosocial bystander behavior") \
        == "The efficacy of the Friendly Attac serious digital game"
    assert n("Civic Play and Civic Gaps: Can Life Simulation Games Advance Educational Equity?") \
        == "Civic Play and Civic Gaps"
    # Lo de antes de los dos puntos no dice nada por si solo: se usa el titulo
    # entero, cortado, y sin el parentesis que quedaria abierto (guia de Samuel, 2026-10-16)
    assert n("ANÁLISIS DE CASO 2: CONCEPTUALIZACIÓN COGNITIVA DE BECK (CASO DE DANIELA)") \
        == "ANALISIS DE CASO 2 CONCEPTUALIZACION COGNITIVA DE BECK"
    # La raya larga tambien separa el subtitulo (va como chr para no escribirla en el codigo),
    # y un numero suelto entre espacios no lo separa
    raya = chr(0x2014)
    assert n(f"Un título bastante largo con muchas palabras {raya} y un subtítulo que no cabe en el nombre") \
        == "Un titulo bastante largo con muchas palabras"
    assert n("Learning outcomes in 2 groups of students across 4 schools: a long subtitle that does not fit") \
        == "Learning outcomes in 2 groups of students across 4 schools"
    assert all(len(n("palabra " * 40, largo)) <= largo for largo in (30, 45, 60))

    assert M._limpiar_doi("doi: 10.1080/19331681.2015.1101038.") == "10.1080/19331681.2015.1101038"
    assert M._limpiar_doi("https://doi.org/10.1007/s11121\\_017-0754-8)") == "10.1007/s11121_017-0754-8"
    assert M._limpiar_doi("sin nada") == ""


def prueba_membrete_y_titulo_del_texto():
    """Sin titulo en los datos del PDF, el primer titulo que no sea membrete
    (visto el 2026-10-16 con una guia de clase hecha en Word)."""
    membretes = [
        "CORPORACIÓN UNIVERSITARIA MINUTO DE DIOS (UNIMINUTO) Programa de Psicología · "
        "Teoría, Ética y Clínica Cognitiva · Docente: Mg. Samuel Zapata Jurado",
        "UNIVERSIDAD EAFIT", "Escuela de Humanidades | Universidad EAFIT",
        "International Journal of Gaming and Computer-Mediated Simulations",
        "Vol. 3, No. 2, 2011", "Correo: alguien@eafit.edu.co",
    ]
    for t in membretes:
        assert M.es_membrete(t), t
    for t in ["La universidad colombiana y la paz", "PRESIDENT FOR A DAY",
              "Civic Play and Civic Gaps: Can Life Simulation Games Advance Educational Equity?"]:
        assert not M.es_membrete(t), t
    bloques = [
        {"type": "text", "text": membretes[0], "text_level": 1, "page_idx": 0},
        {"type": "text", "text": "ANÁLISIS DE CASO 2: CONCEPTUALIZACIÓN COGNITIVA DE BECK",
         "text_level": 1, "page_idx": 0},
        {"type": "text", "text": "1. Qué tienen que hacer", "text_level": 2, "page_idx": 0},
    ]
    assert M.titulo_del_texto(bloques) == "ANÁLISIS DE CASO 2: CONCEPTUALIZACIÓN COGNITIVA DE BECK"
    # Si despues del membrete ya empiezan las secciones, no hay titulo que inventar.
    assert M.titulo_del_texto([bloques[0], bloques[2]]) == ""
    assert M.titulo_del_texto([{"type": "text", "text": "Abstract", "text_level": 1, "page_idx": 0},
                               {"type": "text", "text": "Algo mas abajo", "text_level": 1,
                                "page_idx": 0}]) == ""


def prueba_encabezados_de_pagina():
    """El encabezado de la revista que el motor tomo por parrafo sale, con su
    numero de pagina delante o detras; un parrafo corto repetido en mitad de la
    pagina se queda (visto en Chee, Gwee y Tan 2011, 2026-10-16)."""
    rev = "International Journal of Gaming and Computer-Mediated Simulations, 3(2), 1-20, April-June 2011"
    bloques, partes = [], []
    for p in range(4):
        cabeza = f"{p + 2} {rev}" if p % 2 else f"{rev} {p + 2}"
        bloques += [
            {"type": "text", "text": cabeza, "bbox": [80, 50, 900, 60], "page_idx": p},
            {"type": "text", "text": "Sí.", "bbox": [80, 500, 200, 510], "page_idx": p},
            {"type": "text", "text": f"Párrafo de la página {p + 1}.", "bbox": [80, 520, 900, 560],
             "page_idx": p},
        ]
        partes += [f"<!-- p. {p + 1} del PDF -->", cabeza, "Sí.", f"Párrafo de la página {p + 1}."]
    md = "\n\n".join(partes) + "\n"
    nuevo, n = M.quitar_encabezados(md, bloques)
    assert n == 4, n
    assert "International Journal" not in nuevo
    assert nuevo.count("Sí.") == 4 and nuevo.count("<!-- p.") == 4
    assert "<!-- p. 2 del PDF -->\n\nSí." in nuevo
    # En solo dos paginas no es encabezado de nada.
    assert M.quitar_encabezados(md, bloques[:6])[1] == 0


def prueba_portada_de_editorial():
    """La portada que pega Taylor & Francis sale del texto y su cita va al
    encabezado; la primera pagina de Springer, con "Published online" y el
    resumen, se queda (visto en Bachen 2015 y Chaux 2017, 2026-10-31)."""
    cita = ("Ana Pérez (2015) Juegos y ciudadanía, Revista de Prueba, 12:4, 378-395, "
            "DOI: 10.1080/19331681.2015.1101038")
    portada = [
        ("Juegos y ciudadanía", 1), ("Ana Pérez", None), (f"To cite this article: {cita}", None),
        ("To link to this article: https://doi.org/10.1080/19331681.2015.1101038", None),
        ("Published online: 08 Jan 2016.", None), ("Submit your article to this journal", None),
        ("Article views: 636", None), ("View Crossmark data", None),
    ]
    articulo = [("Juegos y ciudadanía", 1), ("Ana Pérez", None), ("Abstract", 2),
                ("Los juegos de simulación enseñan ciudadanía.", None), ("Introducción", 2),
                ("Primer párrafo de la introducción.", None)]
    bloques = [{"type": "text", "text": t, "text_level": n, "page_idx": 0} for t, n in portada]
    bloques += [{"type": "footer", "text": "Full Terms & Conditions of access and use can be found at x",
                 "page_idx": 0}]
    bloques += [{"type": "text", "text": t, "text_level": n, "page_idx": 1 if i < 4 else 2}
                for i, (t, n) in enumerate(articulo)]
    for b in bloques:
        if b.get("text_level") is None:
            b.pop("text_level", None)
    md = "\n\n".join(("#" * n + " " if n else "") + t for t, n in portada + articulo) + "\n"
    assert M.es_portada(bloques)
    assert M.cita_de_la_portada(bloques) == cita

    with tempfile.TemporaryDirectory() as tmp:
        carpeta = Path(tmp) / "main"
        carpeta.mkdir()
        (carpeta / "main.md").write_text(md, encoding="utf-8", newline="")
        (carpeta / "main_content_list.json").write_text(json.dumps(bloques, ensure_ascii=False),
                                                       encoding="utf-8")
        r = M.pulir(carpeta, fecha="2026-10-31", renombrar=False)
        assert r["hecho"] and r["portada"], r
        hecho = (carpeta / "main.md").read_text(encoding="utf-8")
        cabeza, cuerpo = hecho[:hecho.index("\n---", 3)], hecho[hecho.index("\n---", 3):]
        assert f"cita_editorial: {json.dumps(cita, ensure_ascii=False)}" in cabeza, cabeza
        assert "portada_omitida: true" in cabeza and 'doi: "10.1080/19331681.2015.1101038"' in cabeza
        for fuera in ("Article views", "Submit your article", "To cite this article", "Crossmark"):
            assert fuera not in cuerpo, fuera
        assert "<!-- p. 1 del PDF: portada de la editorial" in cuerpo
        assert "<!-- p. 2 del PDF -->" in cuerpo and "<!-- p. 3 del PDF -->" in cuerpo
        assert cuerpo.count("Juegos y ciudadanía") == 1 and "Primer párrafo" in cuerpo
        assert "portada de la editorial fuera" in M.resumen(r)
        assert "3 de 3 páginas marcadas" in M.resumen(r), M.resumen(r)
        # El .json no se toca: lo quitado sigue ahi.
        assert "Article views" in (carpeta / "main_content_list.json").read_text(encoding="utf-8")

    # Springer: "Published online" y CrossMark en la primera pagina del articulo.
    springer = [{"type": "text", "text": "Classrooms in Peace", "text_level": 1, "page_idx": 0},
                {"type": "text", "text": "Published online: 11 February 2017", "page_idx": 0},
                {"type": "header", "text": "CrossMark", "page_idx": 0},
                {"type": "text", "text": "Abstract Classrooms in Peace is a program.", "page_idx": 0}]
    assert not M.es_portada(springer)
    # Dos senales pero con el resumen en la misma pagina: es el articulo.
    mezcla = bloques[:4] + [{"type": "text", "text": "Abstract", "text_level": 2, "page_idx": 0}]
    assert not M.es_portada(mezcla)


def prueba_renombrar_con_el_pdf():
    """Con el PDF a mano: lee su titulo y su DOI y le pone el titulo a la carpeta."""
    try:
        from pypdf import PdfWriter
    except ImportError:
        print("      (sin pypdf: esta no se corre)")
        return
    with tempfile.TemporaryDirectory() as tmp:
        carpeta = armar(tmp)
        pdf = Path(tmp) / "main (1).pdf"
        w = PdfWriter()
        w.add_blank_page(width=200, height=200)
        w.add_metadata({"/Title": "Un estudio de prueba", "/Subject": "Revista, doi:10.1234/abc.2026.001"})
        with open(pdf, "wb") as f:
            w.write(f)

        r = M.pulir(carpeta, origen=pdf.name, pdf=pdf, fecha="2026-10-12")
        assert r["hecho"] and r["titulo"] == "Un estudio de prueba" and r["doi"] == "10.1234/abc.2026.001", r
        nueva = Path(tmp) / "Un estudio de prueba"
        assert r["carpeta"] == nueva and r["md"] == nueva / "Un estudio de prueba.md"
        assert not carpeta.exists()
        assert sorted(p.name for p in nueva.iterdir()) == [
            "Un estudio de prueba.md", "Un estudio de prueba_content_list.json", "images"]
        md = r["md"].read_text(encoding="utf-8")
        assert md.startswith('---\ntitulo: "Un estudio de prueba"\ndoi: "10.1234/abc.2026.001"\n'
                             'origen: "main (1).pdf"\n')
        assert (nueva / "images" / "p02_figura2_bbbbbb.jpg").is_file()

        # Si ya hay una carpeta con ese nombre, no se pisa: se queda como estaba
        otra = armar(Path(tmp) / "x")
        (otra.parent / "Un estudio de prueba").mkdir()
        r = M.pulir(otra, pdf=pdf)
        assert r["hecho"] and r["carpeta"] == otra and (otra / "Estudio de prueba.md").is_file()


def prueba_renombrar_muy_adentro():
    """Una carpeta tan adentro que casi nada cabe, como la de la entrega de la beca
    (2026-10-29): se renombra igual si el nombre nuevo no alarga la ruta de hoy."""
    def carpeta_con(base, nombre):
        c = base / nombre
        c.mkdir(parents=True)
        for cola in (".md", "_content_list.json"):
            (c / (nombre + cola)).write_text("x", encoding="utf-8")
        return c

    with tempfile.TemporaryDirectory() as tmp:
        # Que al padre le queden menos de 30 letras de sitio, como en la beca
        hondo = Path(tmp) / ("p" * max(1, 175 - len(tmp)))
        assert (238 - len(str(hondo)) - len("_content_list.json")) // 2 < 30

        largo = carpeta_con(hondo, "Civic Play and Civic Gaps  Can Life Simulation Games Advance Educational")
        c, md = M._renombrar(largo, largo / (largo.name + ".md"), "x", "Bachen_2015_Civic_Play_Civic")
        assert c.name == "Bachen_2015_Civic_Play_Civic" and md.is_file(), c

        # Con un nombre de hoy cortisimo ("main") no se alarga mas alla de lo que cabe,
        # y el nombre de cita se corta entre palabras
        corto = carpeta_con(hondo, "main")
        c, md = M._renombrar(corto, corto / "main.md", "x", "Teegelbeckers_2023_School_based_teaching")
        cabe = (238 - len(str(hondo)) - len("_content_list.json")) // 2
        assert len(c.name) <= max(cabe, 20) and not c.name.endswith("_"), c.name
        assert "Teegelbeckers_2023".startswith(c.name[:18]) or c.name == "main", c.name


def prueba_iconos():
    def img(caja, pie=""):
        return {"type": "image", "image_caption": [pie] if pie else [], "bbox": caja}

    nada = Path("no-existe.jpg")
    assert M._es_icono(img([50, 50, 120, 89]), nada)            # boton de portada
    assert M._es_icono(img([800, 40, 903, 71]), nada)           # logo alargado (CrossMark)
    assert not M._es_icono(img([100, 300, 411, 438]), nada)     # la figura mas pequena vista
    assert not M._es_icono(img([50, 50, 120, 89], "Fig. 1. Un icono con pie"), nada)
    assert not M._es_icono({"type": "chart", "bbox": [0, 0, 50, 50]}, nada)


if __name__ == "__main__":
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    for p in pruebas:
        p()
        print("bien ", p.__name__)
    print(f"{len(pruebas)} pruebas bien")
