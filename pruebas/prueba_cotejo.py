# -*- coding: utf-8 -*-
"""Pruebas de cotejo.py y de las páginas que da la Biblioteca, con textos inventados,
sin GPU, sin modelos y sin tocar el índice de verdad.

    C:\\Herramientas\\mineru4\\.venv\\Scripts\\python.exe pruebas/prueba_cotejo.py
"""
import shutil
import sqlite3
import sys
import tempfile
import threading
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI.parent), str(AQUI)]
from destilario import biblioteca as B, cotejo as C, lector as L, pulido, verificador as V  # noqa: E402
from prueba_biblioteca import doc, num, t  # noqa: E402

UNO = "La terapia de grupo ayudó a los pacientes que habían perdido el sueño durante la guerra. "
DOS = "El segundo estudio midió la memoria de trabajo en niños escolares de tres ciudades distintas."
AUTOR = '---\ntitulo: "Sueño"\nautores: "Rojas, M."\nanio: 2019\n---\n'


def pdf(*paginas, desfase=0):
    p = C.Pdf(None, desfase)
    p.crudas = list(paginas)
    return p


def donde(texto, *paginas, **k):
    cortes, seguro = C.ubicar(texto, 1, pdf(*paginas), **k)
    return [(texto[a:a + 12], p) for a, p in cortes], seguro


def pdf_real(ruta, *paginas):
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(str(ruta))
    for texto in paginas:
        for i, renglon in enumerate(texto.split("\n")):
            c.drawString(50, 780 - 15 * i, renglon)
        c.showPage()
    c.save()


def abrir(raiz):
    b = B.Biblioteca(":memory:")
    b.actualizar([raiz], usar_zotero=False)
    return b


# ---- dónde cambia la página
def prueba_corte_en_la_palabra_exacta(_):
    texto = UNO + DOS
    assert donde(texto, "Revista 501\n" + UNO, "Revista 502\n" + DOS) == ([("El segundo e", 2)], True)
    k = texto.index("memoria")
    a, b = texto[:k], texto[k:]                 # a mitad de una frase
    assert donde(texto, "501 " + a, "Revista 502 " + b) == ([(b.lstrip()[:12], 2)], True), (a[-20:], b[:20])
    assert donde(texto, texto + " 501", "otra cosa") == ([], True)


def prueba_palabra_partida_entre_paginas(_):
    k = (UNO + DOS).index("memoria") + 4            # "memo-" en una y "ria" en la otra
    texto = UNO + DOS
    assert donde(texto, texto[:k] + "-", "502 " + texto[k:]) == ([("de trabajo e", 2)], True)


def prueba_final_muy_corto(_):
    texto = UNO.strip()
    assert donde(texto, "501 " + texto[:-10], "502 la guerra. Otro párrafo.") == ([("la guerra.", 2)], True)
    # Si no es el último de la página no puede seguir en otra: no se inventa un corte.
    assert donde(texto, texto[:-7] + "gu3rra.", "502 la guerra.", puede_cruzar=False) == ([], False)


def prueba_tres_paginas_y_una_de_figuras(_):
    a, b, c = UNO, DOS + " ", "El tercero comparó dos formas de entrenar la atención sostenida en adultos mayores."
    assert donde(a + b + c, a, b, c) == ([("El segundo e", 2), ("El tercero c", 3)], True)
    assert donde(a + b, a, "Figura 1", b) == ([("El segundo e", 3)], True)


def prueba_frase_repetida_no_es_corte(_):
    texto = UNO + DOS
    assert donde(texto.replace("trabajo", "trabaj0"), texto, "Resumen. " + DOS[:40]) == ([], True)


def prueba_escaneado_no_adivina(_):
    assert donde(UNO + DOS, "", "") == ([], False)


# ---- palabras
def prueba_solo_une_lo_que_consta(_):
    v = C.vocabulario(["el análisis de las formas concretas; con ella, al menos, no hay perjuicio a nadie",
                       "análisis cualitativo", "así como que se la teoría psicológico psiquiátrico"])

    def u(x):
        return C.unir_partidas(x, v)
    assert u("un aná- lisis de casos con- cretas") == "un análisis de casos concretas"
    assert u("problemas sistemá- ticos") == "problemas sistemáticos"        # por la tilde
    # Incisos, signos y compuestos: se quedan como están.
    for x in ("\u2013al menos- no perjudicar", "el EC- señala", "psicológico- psiquiátrico", "así- como",
              "con- ella", "pre- y postest", "los Ed- utilizados", "Libre- Recuerdo"):
        assert u(x) == x, (x, u(x))


def prueba_iniciales(_):
    p = pdf("Amanda M. Muñoz-Martinez\nMónica Ma. Novoa-Gómez\nTable 1: not able to go")
    assert C.con_iniciales("manda M. Muñoz-Martinez** ónica Ma. Novoa-Gómez", 1, p) == \
        "Amanda M. Muñoz-Martinez** Mónica Ma. Novoa-Gómez"
    for x in ("not able to go", "manda a su hijo", "Amanda M. Muñoz"):
        assert C.con_iniciales(x, 1, p) == x


def prueba_titulo_y_tildes(tmp):
    assert pulido.titulo_limpio(r"Un modelo clínico\*") == "Un modelo clínico"
    assert pulido.titulo_limpio("¿Qué es la conducta?") == "¿Qué es la conducta?"
    b = [t("Amanda Muñoz-Martínez y MÓNICA NOVOA", 0), t("Munoz no va aquí", 5)]
    assert B.con_tildes("Munoz; Novoa", b) == "Muñoz; Novoa"
    doc(tmp, "Munoz y Novoa (2011) - REVISAR", b, '---\ntitulo: "Un modelo clínico\\\\*"\n---\n')
    d = abrir(tmp).listar_documentos()[0]
    assert (d["titulo"], d["autores"], d["anio"]) == ("Un modelo clínico", "Muñoz; Novoa", "2011"), d


# ---- la Biblioteca
def prueba_cita_la_pagina_del_pasaje(tmp):
    """Un documento ya convertido, cotejado con el PDF que quedó a su lado."""
    largo = UNO * 3 + "Como el estudio terminó tarde, los resultados se publicaron después. " + DOS
    k = largo.index("tarde")
    c = doc(tmp, "a", [num(501, 0), t(largo, 0), num(502, 1), t("Otro párrafo distinto.", 1)], AUTOR)
    pdf_real(c / "a_layout.pdf", "\n".join([UNO] * 3) + "\n" + largo[len(UNO) * 3:k],
             "502\n" + largo[k:].replace("después. ", "después.\n") + "\nOtro párrafo distinto.")
    b = abrir(tmp)
    citas = {q: B.cita(b.buscar(q)[0][0]) for q in ("pacientes guerra", "publicaron", "memoria", "distinto")}
    assert citas == {"pacientes guerra": "(Rojas, 2019, p. 501)", "publicaron": "(Rojas, 2019, pp. 501-502)",
                     "memoria": "(Rojas, 2019, p. 502)", "distinto": "(Rojas, 2019, p. 502)"}, citas
    assert not any(r["dudosa"] for r in b.buscar("el")[0])

    def ver(cita):
        (tmp / "e.md").write_text(f"Dice “los resultados se publicaron después” {cita}.\n\nY “Como el estudio terminó "
                                  f"tarde, los resultados se publicaron” {cita}.", encoding="utf-8")
        return [(x["estado"], x["nota"]) for x in V.verificar(tmp / "e.md", b)["textuales"]]
    assert ver("(Rojas, 2019, p. 502)")[0] == ("ok", "")
    assert ver("(Rojas, 2019, p. 501)")[0] == ("pagina", "Las palabras coinciden, pero el texto está en la p. 502, no en la página que citas.")
    assert ver("(Rojas, 2019, pp. 501-502)")[1] == ("ok", "")
    estado, nota = ver("(Rojas, 2019, p. 501)")[1]
    assert estado == "ok" and "las pp. 501-502" in nota, nota


def prueba_un_tramo_del_libro(tmp):
    """De la 41 a la 42 de un libro: el PDF guardado empieza en la 41."""
    largo = UNO * 4 + DOS
    c = doc(tmp, "a", [t(largo, 40), t("Otro párrafo distinto.", 41)],
            '---\ntitulo: "X"\npaginas_convertidas: "41-42"\n---\n')
    pdf_real(c / "a_layout.pdf", "\n".join([UNO] * 4), DOS + "\nOtro párrafo distinto.")
    r = abrir(tmp).buscar("memoria")[0][0]
    assert (r["pagina"], r["hasta"], r["dudosa"]) == (42, 42, 0), r


def prueba_sin_pdf_lo_advierte(tmp):
    doc(tmp, "a", [t(UNO, 0), t(DOS, 0), t("Otro párrafo distinto.", 1)], AUTOR)
    b = abrir(tmp)
    assert [b.buscar(q)[0][0]["dudosa"] for q in ("guerra", "memoria", "distinto")] == [0, 1, 0]


def prueba_motor_rapido_une_la_frase(tmp):
    """El motor rápido deja la frase en dos pedazos, cada uno con su página."""
    trozos = [t("Primero, los niños que durmieron", p) if p % 2 == 0 else
              t(f"poco recordaron menos palabras en el ensayo {p}.", p) for p in range(8)]
    doc(tmp, "a", trozos, AUTOR)
    b = abrir(tmp)
    r = b.buscar('"durmieron poco"')[0]
    assert len(r) == 4 and not any(x["dudosa"] for x in r), r
    assert {B.cita(x) for x in r} >= {"(Rojas, 2019, pp. 1-2 del PDF)"}, [B.cita(x) for x in r]
    assert r[0]["pasaje"].startswith("Primero, los niños que durmieron poco recordaron")


def prueba_saltos_anotados_mandan(tmp):
    """Conversión nueva: la página viene anotada, sin necesidad de PDF (escaneados)."""
    crudo = "Vi 3 \\* 2<sup>1</sup> casos en la primera hoja y otros en la segunda. Fin del informe."
    lista = {"type": "list", "page_idx": 1, "list_items": ["Uno corto.", "Dos que empieza aquí y acaba allá."],
             "saltos": [[2, len("Dos que empieza aquí "), 1]]}
    doc(tmp, "a", [t(crudo, 0, saltos=[[0, crudo.index("otros"), 1]]), lista, t("Cierre.", 2, saltos=[])], AUTOR)
    b = abrir(tmp)
    assert [B.pagina_en_texto(b.buscar(q)[0][0]) for q in ("casos", "acaba", "corto")] == \
        ["pp. 1-2 del PDF", "pp. 2-3 del PDF", "p. 2 del PDF"]
    f = b.db.execute("SELECT * FROM parrafos ORDER BY rowid").fetchall()
    assert B.tramos(f[0])[1][0] == f[0]["texto"].index("otros") and not any(x["dudosa"] for x in f)


def prueba_indice_viejo_se_rehace(tmp):
    base = tmp / "b.db"
    c = sqlite3.connect(base)
    c.executescript("""CREATE TABLE docs(id INTEGER PRIMARY KEY, json TEXT UNIQUE, carpeta TEXT, md TEXT, titulo TEXT,
                           autores TEXT, anio TEXT, sello TEXT, paginas INTEGER);
                       CREATE TABLE manual(json TEXT PRIMARY KEY, autores TEXT, anio TEXT);
                       CREATE VIRTUAL TABLE parrafos USING fts5(texto, doc UNINDEXED, pagina UNINDEXED, impresa UNINDEXED);
                       INSERT INTO manual VALUES('x', 'Han, B.', '2022');
                       INSERT INTO parrafos VALUES('viejo', 1, 1, '');""")
    c.close()
    doc(tmp / "docs", "a", [t(UNO, 0)], AUTOR)
    for _ in range(2):                              # la segunda vez no rehace nada
        b = B.Biblioteca(base)
        b.actualizar([tmp / "docs"], usar_zotero=False)
        assert b.buscar("viejo")[1] == 0 and b.buscar("guerra")[1] == 1
        assert b.db.execute("SELECT autores FROM manual").fetchone()[0] == "Han, B.", "se perdió lo escrito a mano"
        b.cerrar()


# ---- varios documentos a la vez
def prueba_ayudantes_leen_lo_mismo(tmp):
    """Con tres o más documentos nuevos leen los procesos ayudantes: mismo resultado también
    como abre el acceso directo, o si los ayudantes fallan."""
    for i in range(5):
        c = doc(tmp / "docs", f"Rojas_201{i}_Sueño", [t(UNO + DOS, 0), t(f"Otro párrafo distinto {i}.", 1)])
        pdf_real(c / f"Rojas_201{i}_Sueño_layout.pdf", UNO, f"{DOS}\nOtro párrafo distinto {i}.")
    doc(tmp / "docs", "dañado", {"no": "es una lista"})

    def todo():
        b, vistos = B.Biblioteca(":memory:"), []
        r = b.actualizar([tmp / "docs"], usar_zotero=False, avisar=lambda i, n: vistos.append((i, n)))
        assert r[0] == 5 and [x[0] for x in r[2]] == ["dañado_content_list.json"], r
        assert vistos == [(i, 6) for i in range(1, 7)], vistos
        return sorted(tuple(x) for x in b.db.execute(
            "SELECT d.titulo, d.autores, d.anio, texto, pagina, cortes, dudosa FROM parrafos JOIN docs d ON d.id = doc"))
    leidos, original = [], L.leer_varios
    ejecutable, abrir, archivo = sys.executable, L._abrir, L.__file__

    def bien():
        """Cuántos leyeron los ayudantes, si el resultado es el mismo."""
        leidos.clear()
        assert todo() == con
        return sum(f.result() is not None for f in leidos)

    def espia(tareas):
        f = original(tareas)
        leidos.extend(f.values())
        return f
    L.leer_varios = espia
    try:
        con = todo()
        assert sum(f.result() is not None for f in leidos) == 5, "no trabajaron los ayudantes"
        # El acceso directo abre con el Python base, que por sí solo no puede leer un PDF.
        sys.executable = sys._base_executable
        assert bien() == 5
        sys.executable = str(tmp / "no_existe.exe")
        assert bien() == 0
        sys.executable = ejecutable
        # Uno que no arranca a la primera no deja sin trabajo a los demás.
        veces = []

        def a_la_segunda():
            veces.append(1)
            if len(veces) == 1:
                raise OSError("no arrancó")
            return abrir()
        L._abrir = a_la_segunda
        assert bien() >= 4
        L._abrir = abrir
        # Un ayudante que escribe algo de más no corre las respuestas al documento siguiente.
        ruidoso = tmp / "ruidoso.py"
        ruidoso.write_text(f"import runpy\nprint('aviso', flush=True)\nrunpy.run_path({archivo!r}, run_name='__main__')",
                           encoding="utf-8")
        L.__file__ = str(ruidoso)
        assert bien() == 0
    finally:
        L.leer_varios, L._abrir, L.__file__, sys.executable = original, abrir, archivo, ejecutable
    assert len(con) == 10 and con[0][1] == "Rojas" and any(x[5] for x in con), con


def prueba_se_puede_buscar_mientras_lee(tmp):
    base = tmp / "b.db"
    doc(tmp / "docs", "a", [t(UNO, 0)], AUTOR)
    b = B.Biblioteca(base)
    b.actualizar([tmp / "docs"], usar_zotero=False)
    doc(tmp / "docs", "b", [t(DOS, 0)], AUTOR)
    leyendo, seguir, original = threading.Event(), threading.Event(), B.leer

    def lento(*a):
        leyendo.set()
        assert seguir.wait(10)
        return original(*a)

    def indexar():
        c = B.Biblioteca(base)
        c.actualizar([tmp / "docs"], usar_zotero=False)
        c.cerrar()
    B.leer = lento
    hilo = threading.Thread(target=indexar)
    try:
        hilo.start()
        assert leyendo.wait(10)
        hallado = []
        busca = threading.Thread(target=lambda: hallado.append(abre_y_busca(base, "guerra")), daemon=True)
        busca.start()
        busca.join(5)
        assert hallado == [1], "la búsqueda esperó a que terminara de leer"
    finally:
        seguir.set()
        hilo.join(10)
        B.leer = original
    assert b.buscar("memoria")[1] == 1
    b.cerrar()


def prueba_dos_a_la_vez_leen_una_vez(tmp):
    """Biblioteca y Verificar pueden pedir a la vez que se ponga al día."""
    for n in "ab":
        doc(tmp / "docs", n, [t(UNO, 0)], AUTOR)
    leidos, original = [], B.leer

    def lento(*a):
        leidos.append(a)
        time.sleep(0.2)
        return original(*a)

    def indexar():
        b = B.Biblioteca(tmp / "b.db")
        b.actualizar([tmp / "docs"], usar_zotero=False)
        b.cerrar()
    B.leer = lento
    try:
        hilos = [threading.Thread(target=indexar) for _ in range(2)]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join(20)
    finally:
        B.leer = original
    assert len(leidos) == 2, leidos


def prueba_guardar_a_medias_se_deshace(tmp):
    doc(tmp / "docs", "a", [t(UNO, 0)], AUTOR)
    b = B.Biblioteca(tmp / "b.db")
    b.actualizar([tmp / "docs"], usar_zotero=False)
    doc(tmp / "docs", "a", [t(DOS, 0), t(UNO, 1)], AUTOR)
    original = B.leer
    B.leer = lambda *a: dict(original(*a), filas=[("suelto", 1)])      # fila incompleta: falla al insertar
    try:
        assert len(b.actualizar([tmp / "docs"], usar_zotero=False)[2]) == 1
    finally:
        B.leer = original
    assert not b.db.in_transaction and b.buscar("guerra")[1] == 1
    b.cerrar()


def abre_y_busca(base, q):
    b = B.Biblioteca(base)
    try:
        return b.buscar(q)[1]
    finally:
        b.cerrar()


# ---- las marcas del Markdown
def prueba_marca_dentro_del_parrafo(_):
    bloques = [t(UNO + DOS, 0, saltos=[[0, len(UNO), 1]]), t("Otro párrafo distinto.", 1, saltos=[])]
    md = f"{UNO}{DOS}\n\nOtro párrafo distinto.\n"
    cruces = []
    marcas = pulido.inicios_de_pagina(md, bloques, cruces)
    salida = pulido.poner_marcas(md, marcas, {2: "502"}, {1: ["Nota de la primera."]}, cruces)
    assert f"{UNO}<!-- sigue en p. 2 del PDF; p. 502 impresa --> {DOS}\n\n> Nota al pie" in salida, salida
    assert "<!-- p. 2 del PDF; p. 502 impresa -->\n\nOtro" in salida, salida


if __name__ == "__main__":
    mal = 0
    pruebas = [(n, f) for n, f in list(globals().items()) if n.startswith("prueba_")]
    for nombre, f in pruebas:
        tmp = Path(tempfile.mkdtemp(prefix="dst_cot_"))
        try:
            f(tmp)
            print("bien ", nombre)
        except Exception as e:
            mal += 1
            print("FALLA", nombre, repr(e)[:700])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    print(f"{len(pruebas) - mal}/{len(pruebas)}")
    sys.exit(bool(mal))
