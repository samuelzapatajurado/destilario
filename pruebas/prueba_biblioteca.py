# -*- coding: utf-8 -*-
"""Pruebas de mineru_biblioteca.py con documentos inventados, sin ventana, sin
Zotero y sin tocar el indice de verdad.

    C:\\Herramientas\\mineru4\\.venv\\Scripts\\python.exe prueba_biblioteca.py
"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from destilario import biblioteca as B  # noqa: E402


def doc(raiz, nombre, bloques, encabezado=""):
    c = raiz / nombre
    c.mkdir(parents=True, exist_ok=True)
    (c / f"{nombre}_content_list.json").write_text(json.dumps(bloques, ensure_ascii=False), encoding="utf-8")
    (c / f"{nombre}.md").write_text(encabezado + "texto\n", encoding="utf-8")
    return c


def t(texto, pag, **k):
    return {"type": "text", "text": texto, "page_idx": pag, **k}


def num(n, pag):
    return {"type": "page_number", "text": str(n), "page_idx": pag}


ENC = '---\ntitulo: "Emoción y conflicto"\nautores: "Halperin, E.; Porat, R.; Gross, J."\nanio: 2013\n---\n'


def abrir(raiz):
    b = B.Biblioteca(":memory:")
    b.actualizar([raiz], usar_zotero=False)
    return b


def prueba_cita_con_pagina_impresa(tmp):
    doc(tmp, "a", [num(379, 0), num(380, 1), t("La regulación emocional cambia las actitudes.", 1)], ENC)
    r = abrir(tmp).buscar("regulacion")[0][0]
    assert B.con_cita(r, "regulacion") == \
        "“La regulación emocional cambia las actitudes” (Halperin et al., 2013, p. 380).", B.con_cita(r, "regulacion")


def prueba_sin_pagina_impresa_lo_dice(tmp):
    doc(tmp, "a", [t("La regulación emocional.", 4)], ENC)
    r = abrir(tmp).buscar("regulación")[0][0]
    assert B.cita(r) == "(Halperin et al., 2013, p. 5 del PDF)", B.cita(r)


def prueba_no_inventa_autor(tmp):
    doc(tmp, "Guion_Clase_2026", [t("La emoción es adaptativa.", 0)])
    r = abrir(tmp).buscar("emocion")[0][0]
    assert not B.quien_y_cuando(r) and B.cita(r) == \
        "([falta el autor] «Guion_Clase_2026», [falta el año], p. 1 del PDF)", B.cita(r)


def prueba_autor_del_nombre(tmp):
    assert B.del_nombre("Bhaskar, R. (2008) - A Realist Theory") == ("Bhaskar, R.", 2008)
    assert B.del_nombre("Canino y Alegria (2008) - Psychiatric") == ("Canino; Alegria", 2008)
    assert B.del_nombre("Lopez-Mallama et al (2026) - Mental") == ("Lopez-Mallama; et al.", 2026)
    # Nuevos patrones de Biblioteca v2 (carpetas reales de Zotero/descargas académicas)
    assert B.del_nombre("Han_2022_-_La_sociedad_paliativa_-_LECTURA_OBLIGAT") == ("Han", 2022)
    assert B.del_nombre("Canino_y_Alegria_2008_-_Psychiatric_diagnosis_is_i") == ("Canino; Alegria", 2008)
    assert B.del_nombre("Lopez-Mallama_et_al_2026_-_Mental_health_impact_of") == ("Lopez-Mallama; et al.", 2026)
    assert B.del_nombre("Perez_Almonacid_2022_Psicologias_No_Mediacionales") == ("Perez Almonacid", 2022)
    # Falsos positivos que nunca deben inventar autor
    assert B.del_nombre("Percepcion de necesidades en salud mental en 13 departamentos (2020)") == ("", None)
    assert B.del_nombre("informe final (2020)") == ("", None)
    assert B.del_nombre("Guion_Clase_2026") == ("", None)
    assert B.del_nombre("Lenguaje_Beltran_2026") == ("", None)
    assert B.del_nombre("C15_Manual-Deontologico-2019") == ("", None)
    assert B.del_nombre("C15_Ley-1090-2006_complementaria") == ("", None)


def prueba_catalogo_y_resumen(tmp):
    doc(tmp, "Han_2022_-_La_sociedad_paliativa", [t("El dolor se oculta en la sociedad paliativa.", 0)])
    doc(tmp, "Guion_Clase_Emociones", [t("Las emociones cumplen funciones adaptativas.", 0)])
    b = abrir(tmp)
    r = b.resumen()
    assert r == {"docs": 2, "paginas": 2, "sin_datos": 1}, r
    faltantes = b.listar_documentos(solo_faltantes=True)
    assert len(faltantes) == 1 and faltantes[0]["titulo"] == "Guion_Clase_Emociones", faltantes
    filtrados = b.listar_documentos(solo_faltantes=False, filtro="Han 2022")
    assert len(filtrados) == 1 and filtrados[0]["completo"] is True, filtrados
    b.completar(faltantes[0]["json"], "Zapata, S.", "2026")
    assert b.resumen()["sin_datos"] == 0
    assert b.listar_documentos(solo_faltantes=True) == []


def prueba_concurrencia_sqlite(tmp):
    import threading
    db_path = tmp / "bib.db"
    doc(tmp / "docs", "Han_2022_-_Test", [t("Párrafo de concurrencia segura en SQLite.", 0)])
    errores = []

    def hilo_actualizar():
        try:
            b = B.Biblioteca(db_path)
            try:
                for _ in range(4):
                    b.actualizar([tmp / "docs"], usar_zotero=False)
            finally:
                b.cerrar()
        except Exception as e:
            errores.append(e)

    def hilo_completar():
        try:
            b = B.Biblioteca(db_path)
            try:
                for i in range(4):
                    b.completar(str(tmp / "docs" / "Han_2022_-_Test" / "Han_2022_-_Test_content_list.json"),
                                "Han, B.", str(2020 + i))
            finally:
                b.cerrar()
        except Exception as e:
            errores.append(e)

    hilos = [threading.Thread(target=hilo_actualizar), threading.Thread(target=hilo_completar)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    assert not errores, errores


def prueba_dos_autores(tmp):
    base = {"titulo": "x", "pagina": 1, "impresa": "9", "anio": "2008"}
    assert B.cita({**base, "autores": "Canino; Alegria"}) == "(Canino y Alegria, 2008, p. 9)"
    assert B.cita({**base, "autores": "Lopez; et al."}) == "(Lopez et al., 2008, p. 9)"


def prueba_referencias_y_titulos_fuera(tmp):
    doc(tmp, "a", [t("Rojas, F. (2015). Condiciones del consentimiento informado. Bogotá.", 0),
                   t("El consentimiento informado", 0, text_level=2),
                   t("El consentimiento informado es un proceso (Rojas, 2015).", 0)], ENC)
    res = abrir(tmp).buscar("consentimiento informado")[0]
    assert [r["texto"][-13:] for r in res] == ["Rojas, 2015)."], res


def prueba_sumario_fuera(tmp):
    doc(tmp, "a", [t("Terapia de esquemas modelo conceptual Los orígenes de los esquemas precoces " * 6, 0),
                   t("Los esquemas precoces, según el autor, son estables. " * 8, 1)], ENC)
    assert [r["pagina"] for r in abrir(tmp).buscar("esquemas")[0]] == [2]


def prueba_busqueda(tmp):
    doc(tmp, "a", [t("Los migrantes tienen más síntomas de depresión.", 0),
                   t("Depresión aparte; nada de lo otro.", 0)], ENC)
    b = abrir(tmp)
    assert b.buscar("migra depresion")[1] == 1
    assert b.buscar('"síntomas de depresión"')[1] == 1 and b.buscar('"depresión síntomas"')[1] == 0
    # Lo que escriba la persona nunca se lee como una orden de SQLite.
    for raro in ('"', "AND", "a* OR (", "-", "texto:hola", "'; DROP TABLE docs", '"sin cerrar'):
        b.buscar(raro)
    assert b.cuenta() == (1, 1)


def prueba_marcas_con_tildes(tmp):
    x = "La Regulación y la regulacion."
    assert [x[a:b] for a, b in B.marcas(x, "REGULACIÓN")] == ["Regulación", "regulacion"]


def prueba_pasaje_literal(tmp):
    largo = ("Primera frase sin nada que ver con el asunto. Como dicen Gross et al. en su modelo, la "
             "reevaluación cognitiva funciona. " + "Relleno que alarga mucho el párrafo. " * 12).strip()
    p = B.pasaje(largo, "reevaluacion")
    assert p in largo and p.startswith("Como dicen") and p.endswith("funciona."), p


def prueba_cita_larga_en_bloque(tmp):
    r = {"titulo": "x", "autores": "Han", "anio": "2022", "pagina": 3, "impresa": "9",
         "texto": "dolor " * 44 + "fin."}
    assert not B.con_cita(r, "dolor").startswith("“") and B.con_cita(r, "dolor").endswith("fin. (Han, 2022, p. 9)")


def prueba_cambios_borrados_y_manual(tmp):
    c = doc(tmp, "a", [t("La emoción es adaptativa.", 0)])
    otro = doc(tmp, "b", [t("La emoción es social.", 0)])
    b = abrir(tmp)
    b.completar(b.buscar("adaptativa")[0][0]["json"], "Palmero, F.; Mestre, J.", "2004")
    assert B.cita(b.buscar("adaptativa")[0][0]) == "(Palmero y Mestre, 2004, p. 1 del PDF)"
    assert b.actualizar([tmp], usar_zotero=False)[:2] == (0, 0), "no debe releer lo que no cambio"
    doc(tmp, "a", [t("La emoción es adaptativa y breve.", 0)])
    shutil.rmtree(otro)
    assert b.actualizar([tmp], usar_zotero=False)[:2] == (1, 1)
    assert b.buscar("emocion")[1] == 1, "quedaron parrafos viejos"
    assert "Palmero y Mestre" in B.cita(b.buscar("breve")[0][0]), "se perdio lo escrito a mano"
    assert c.exists()


def prueba_json_danado(tmp):
    doc(tmp, "bueno", [t("Texto que sirve.", 0)])
    malo = doc(tmp, "malo", [])
    (malo / "malo_content_list.json").write_text("{roto", encoding="utf-8")
    b = B.Biblioteca(":memory:")
    hechos, _, fallos = b.actualizar([tmp], usar_zotero=False)
    assert hechos == 1 and len(fallos) == 1 and b.buscar("sirve")[1] == 1


if __name__ == "__main__":
    mal = 0
    pruebas = [(n, f) for n, f in list(globals().items()) if n.startswith("prueba_")]
    for nombre, f in pruebas:
        tmp = Path(tempfile.mkdtemp(prefix="mnru_bib_"))
        try:
            f(tmp)
            print("bien ", nombre)
        except Exception as e:
            mal += 1
            print("FALLA", nombre, repr(e))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    print(f"{len(pruebas) - mal}/{len(pruebas)}")
    sys.exit(bool(mal))
