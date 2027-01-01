# -*- coding: utf-8 -*-
"""Pruebas de mineru_verificador.py con obras y escritos inventados, sin ventana y
sin tocar la Biblioteca de verdad.

    C:\\Herramientas\\mineru4\\.venv\\Scripts\\python.exe prueba_verificador.py
"""
import shutil
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI.parent), str(AQUI)]
from destilario import biblioteca as B, verificador as V  # noqa: E402
from prueba_biblioteca import doc, num, t  # noqa: E402

HAN = '---\ntitulo: "La sociedad paliativa"\nautores: "Han, B."\nanio: 2022\n---\n'
GROSS = '---\ntitulo: "Regulación"\nautores: "Gross, J.; John, O."\nanio: 2003\n---\n'


def biblioteca(tmp):
    doc(tmp, "han", [num(18, 0), t("Nada que ver con lo demás en esta página.", 0), num(19, 1),
                     t("La sociedad premoderna de los mártires tiene una relación muy íntima con el dolor. "
                       "Sus espacios de poder rebosan de gritos de dolor.1 El dolor sirve como medio de poder.", 1),
                     t("El último párrafo de la página cruza a la siguiente sin avisar nunca.", 1),
                     num(20, 2), t("Otra página con otro asunto distinto del anterior.", 2)], HAN)
    doc(tmp, "gross", [t("La reevaluación cognitiva cambia el significado de la situación emocional.", 4)], GROSS)
    doc(tmp, "Young Terapia de esquemas", [t("Los esquemas precoces son estables y duraderos en la vida.", 0)])
    b = B.Biblioteca(":memory:")
    b.actualizar([tmp], usar_zotero=False)
    return b


def ver(tmp, texto):
    f = tmp / "escrito.md"
    f.write_text(texto, encoding="utf-8")
    return V.verificar(f, biblioteca(tmp))


def uno(tmp, texto):
    r = ver(tmp, texto)["textuales"]
    assert len(r) == 1, [(x["estado"], x["texto"]) for x in r]
    return r[0]


def es(tmp, estado, texto):
    r = uno(tmp, texto)
    assert r["estado"] == estado, (r["estado"], r["nota"], texto)
    return r


INTIMA = "tiene una relación muy íntima con el dolor"


def prueba_coincide(tmp):
    es(tmp, "ok", f"Dice que “{INTIMA}” (Han, 2022, p. 19).")
    es(tmp, "ok", f"Según Han (2022), la sociedad “{INTIMA}” (p. 19).")
    es(tmp, "ok", f"Han (2022, p. 19) afirma que «{INTIMA}».")
    es(tmp, "ok", f"Dice \"{INTIMA.upper()}\" (Han, 2022, pp. 18-19).")


def prueba_llamada_de_nota_y_omision(tmp):
    es(tmp, "ok", "“rebosan de gritos de dolor. El dolor sirve como medio” (Han, 2022, p. 19)")
    es(tmp, "ok", "“La sociedad premoderna de los mártires […] rebosan de gritos de dolor” (Han, 2022, p. 19)")


def prueba_otra_pagina(tmp):
    r = es(tmp, "pagina", f"“{INTIMA}” (Han, 2022, p. 91)")
    assert "p. 19" in r["nota"] and V.corregida(r).endswith("(Han, 2022, p. 19)."), V.corregida(r)


def prueba_cruce_de_pagina(tmp):
    assert es(tmp, "ok", "“El último párrafo de la página cruza a la siguiente” (Han, 2022, p. 20)")["nota"]
    es(tmp, "pagina", f"“{INTIMA}” (Han, 2022, p. 20)")


def prueba_falta_pagina(tmp):
    es(tmp, "falta_pagina", f"“{INTIMA}” (Han, 2022).")


def prueba_sin_numero_impreso(tmp):
    x = "La reevaluación cognitiva cambia el significado"
    es(tmp, "sin_impresa", f"“{x}” (Gross y John, 2003, p. 350)")
    es(tmp, "ok", f"“{x}” (Gross y John, 2003, p. 5 del PDF)")


def prueba_texto_distinto(tmp):
    r = es(tmp, "texto", "“de los mártires tiene una relación ambigua con el dolor” (Han, 2022, p. 19)")
    assert [r["texto"][a:b] for a, b in r["distinto"]] == ["ambigua"], r["distinto"]
    assert [r["libro"][a:b] for a, b in r["distinto_obra"]] == ["muy íntima"], r["libro"]
    assert "muy íntima" in V.corregida(r)


def prueba_un_no_de_mas(tmp):
    """Una sola palabra puede invertir el sentido: nunca debe pasar por buena."""
    r = es(tmp, "texto", "“El dolor no sirve como medio de poder” (Han, 2022, p. 19)")
    assert [r["texto"][a:b] for a, b in r["distinto"]] == ["no"]


def prueba_no_esta_en_la_obra(tmp):
    es(tmp, "ausente", "“la felicidad consiste en aprender a vivir despacio” (Han, 2022, p. 19)")


def prueba_otra_obra_y_otro_anio(tmp):
    es(tmp, "obra", f"“{INTIMA}” (Foucault, 1975, p. 19)")
    es(tmp, "anio", f"“{INTIMA}” (Han, 2012, p. 19)")


def prueba_segunda_mano(tmp):
    es(tmp, "ok", f"“{INTIMA}” (Foucault, 1975, como se citó en Han, 2022, p. 19)")


def prueba_obra_que_no_tengo(tmp):
    es(tmp, "sin_obra", "“el poder produce realidad antes que reprimirla” (Foucault, 1975, p. 198)")


def prueba_documento_sin_autor(tmp):
    x = "Los esquemas precoces son estables y duraderos"
    r = es(tmp, "sin_impresa", f"“{x}” (Young et al., 2013, p. 30)")
    assert "sin autor o año" in r["nota"]
    r = es(tmp, "sin_obra", f"“{x}” (Beck, 2011, p. 30)")
    assert "complétale" in r["nota"] and not V.corregida(r)


def prueba_sin_cita(tmp):
    r = es(tmp, "sin_cita", f"Se sabe que “de los mártires {INTIMA}”. Y ya.")
    assert "p. 19" in r["nota"]
    assert not ver(tmp, "El llamado “giro afectivo” llegó tarde.")["textuales"]


def prueba_ejemplos_aparte(tmp):
    es(tmp, "comillas", "El paciente dijo “llevo como tres semanas sin ganas de nada” y calló.")


def prueba_codigo_de_archivo(tmp):
    es(tmp, "sin_obra", "El episodio dice “los estándares de reproche se flexibilizaron” (M3-COR-005, pp. 306–307).")
    es(tmp, "ok", f"“{INTIMA}” (Han, p. 19)")


def prueba_no_se_compara_consigo_mismo(tmp):
    """Un capitulo ya convertido y luego revisado: sus citas no valen como prueba."""
    ps = [f"Este es el párrafo número {n} de mi capítulo, con bastantes palabras propias y seguidas."
          for n in ("uno", "dos", "tres", "cuatro", "cinco")]
    cita = "Dice que “el poder produce realidad antes que reprimirla” (Foucault, 1975, p. 198)."
    doc(tmp, "mio", [t(x, 0) for x in ps + [cita]])
    es(tmp, "sin_obra", "\n\n".join(ps + [cita]))
    assert "no está en tu Biblioteca" in uno(tmp, "\n\n".join(ps + [cita]))["nota"]


def prueba_bloque(tmp):
    bloque = ("La sociedad premoderna de los mártires tiene una relación muy íntima con el dolor. Sus espacios "
              "de poder rebosan de gritos de dolor. El dolor sirve como medio de poder. El último párrafo de "
              "la página cruza a la siguiente sin avisar nunca.")
    es(tmp, "ok", f"> {bloque} (Han, 2022, p. 19)")


def prueba_cada_texto_con_su_cita(tmp):
    r = ver(tmp, f"Han (2022) dice que “{INTIMA}” (p. 19), idea cercana a “La reevaluación cognitiva cambia el "
                 "significado” (Gross y John, 2003, p. 5 del PDF).")["textuales"]
    assert [x["estado"] for x in r] == ["ok", "ok"], r


def prueba_parafrasis_y_referencias(tmp):
    r = ver(tmp, "El dolor es social (Han, 2022; Foucault, 1975). La Ley 1090 (2006) y lo ocurrido (entre 2010 y "
                 "2020).\n\n# Referencias\n\nHan, B. (2022). “Un título largo que va entre comillas aquí”. Herder.")
    assert not r["textuales"]
    d = {p["quien"]: p["esta"] for p in r["parafrasis"]}
    assert d["Han"] is True and d["Foucault"] is False and len(d) <= 3, d


def prueba_word(tmp):
    import docx
    d = docx.Document()
    p = d.add_paragraph("Dice que “tiene una relación ")
    p.add_run("muy íntima").italic = True
    p.add_run(" con el dolor” (Han, 2022, p. 19).")
    d.add_table(1, 1).cell(0, 0).text = f"En tabla: “{INTIMA}” (Han, 2022, p. 91)"
    d.add_heading("Referencias", 1)
    d.add_paragraph("Han, B. (2022). “Un título que tiene más de ocho palabras entre comillas”.")
    d.save(tmp / "e.docx")
    r = V.verificar(tmp / "e.docx", biblioteca(tmp))["textuales"]
    assert [x["estado"] for x in r] == ["ok", "pagina"], r


def prueba_archivos_que_no_sirven(tmp):
    (tmp / "malo.docx").write_bytes(b"esto no es un zip")
    (tmp / "viejo.doc").write_bytes(b"x")
    for n in ("malo.docx", "viejo.doc", "no_existe.docx"):
        try:
            V.leer(tmp / n)
        except V.NoSePuede:
            continue
        raise AssertionError(n)


def prueba_informe_exportable(tmp):
    res = ver(tmp, f"Dice que “{INTIMA}” (Han, 2022, p. 91). Y también “{INTIMA}” (Han, 2022, p. 19).")
    md = V.formatear_informe(res, "capitulo.docx")
    assert "# Informe de verificación de citas: capitulo.docx" in md
    assert "## No coinciden" in md and "1 no coinciden" in md and "## Coinciden" in md
    assert "Cita sugerida:" in md and "(Han, 2022, p. 19)" in md
    assert "—" not in md and "–" not in md


if __name__ == "__main__":
    mal = 0
    pruebas = [(n, f) for n, f in list(globals().items()) if n.startswith("prueba_")]
    for nombre, f in pruebas:
        tmp = Path(tempfile.mkdtemp(prefix="mnru_ver_"))
        try:
            f(tmp)
            print("bien ", nombre)
        except Exception as e:
            mal += 1
            print("FALLA", nombre, repr(e)[:600])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    print(f"{len(pruebas) - mal}/{len(pruebas)}")
    sys.exit(bool(mal))
