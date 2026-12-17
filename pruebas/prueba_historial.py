# -*- coding: utf-8 -*-
"""Pruebas del Historial y la migración de datos en destilario.nucleo.

    C:\\Herramientas\\mineru4\\.venv\\Scripts\\python.exe pruebas\\prueba_historial.py
"""
from datetime import datetime, timedelta
from pathlib import Path
import shutil
import sys
import tempfile

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from destilario import nucleo as N  # noqa: E402


def escribir(ruta, texto):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")
    return ruta


def prueba_titulo_del_encabezado(tmp):
    md = escribir(
        tmp / "a" / "a.md",
        '---\ntitulo: "Civic Play: \\"juego\\" y equidad"\norigen: "x.pdf"\n---\n\n'
        '<!-- p. 1 del PDF -->\n\n# Otro título\n',
    )
    assert N.titulo_de(md) == 'Civic Play: "juego" y equidad', N.titulo_de(md)


def prueba_titulo_del_primer_encabezado(tmp):
    md = escribir(tmp / "b" / "b.md", "Texto suelto\n\n## Título <sup>1</sup> de \\_prueba\n\n# Otro\n")
    assert N.titulo_de(md) == "Título 1 de _prueba", N.titulo_de(md)
    md = escribir(tmp / "b2" / "b2.md", "# **Examen Parcial: Procesos (Enfoque)**\n")
    assert N.titulo_de(md) == "Examen Parcial: Procesos (Enfoque)", N.titulo_de(md)


def prueba_titulo_de_respaldo(tmp):
    md = escribir(tmp / "c" / "c.md", "Solo texto, sin títulos.\n")
    assert N.titulo_de(md, "c") == "c"
    assert N.titulo_de(tmp / "no.md", "nada") == "nada"


def prueba_grupos_y_horas(tmp):
    hoy = datetime(2026, 10, 15, 16, 0)
    assert N.grupo_de(hoy, hoy.date()) == "Hoy"
    assert N.grupo_de(hoy - timedelta(days=1), hoy.date()) == "Ayer"
    assert N.grupo_de(datetime(2026, 8, 8, 9), hoy.date()) == "8 de agosto"
    assert N.grupo_de(datetime(2025, 12, 1, 9), hoy.date()) == "1 de diciembre de 2025"
    assert N.cuando(hoy - timedelta(seconds=20), hoy) == "Hace un momento"
    assert N.cuando(hoy - timedelta(minutes=7), hoy) == "Hace 7 min"
    assert N.cuando(datetime(2026, 10, 15, 14, 49), hoy) == "2:49 p. m."
    assert N.hora(datetime(2026, 10, 15, 0, 5)) == "12:05 a. m."


def prueba_busqueda(tmp):
    hist = [
        {"titulo": "Regulación emocional y conflicto", "origen": "halperin.pdf", "md": "1"},
        {"titulo": "Civic Play", "origen": "civic.pdf", "md": "2"},
    ]
    buscar = lambda f: [e["md"] for e in N.filtrar_historial(hist, f)]
    assert buscar("") == ["1", "2"]
    assert buscar("regulacion") == ["1"]
    assert buscar("conflicto EMOCIONAL") == ["1"]
    assert buscar("halperin") == ["1"]
    assert buscar("civic conflicto") == []


def prueba_buscar_anteriores(tmp):
    destino = tmp / "destino"
    escribir(
        destino / "Articulo uno" / "Articulo uno.md",
        '---\ntitulo: "El primero"\norigen: "uno (1).pdf"\nmotor: "MinerU 4.4.6"\n'
        'calidad: "máxima calidad (advanced)"\n---\n\nTexto.\n',
    )
    escribir(destino / "otro" / "cualquiera.md", "# Segundo título\n\nTexto.\n")
    escribir(destino / "otro" / "cualquiera_content_list.json", "[]")
    escribir(destino / "MD" / "Brief.md", "# Brief para el modelo\n")
    (destino / "sin md").mkdir()
    ya = str(destino / "ya estaba")
    escribir(destino / "ya estaba" / "ya estaba.md", "# Repetido\n")
    escribir(destino / "ya estaba" / "ya estaba_layout.pdf", "%PDF")
    existentes = [{"titulo": "Repetido", "md": "x", "carpeta": ya, "fecha": "2026-01-01T00:00:00"}]
    nuevos = N.buscar_conversiones_anteriores(destino, existentes)
    por_titulo = {e["titulo"]: e for e in nuevos}
    assert set(por_titulo) == {"El primero", "Segundo título"}, set(por_titulo)
    assert por_titulo["El primero"]["origen"] == "uno (1).pdf"
    assert por_titulo["El primero"]["calidad"] == "advanced"
    assert por_titulo["Segundo título"]["origen"] == "otro"
    # Segunda búsqueda con los nuevos ya incluidos no devuelve repetidos
    assert N.buscar_conversiones_anteriores(destino, existentes + nuevos) == []


def prueba_migracion_desde_mineru(tmp):
    viejo = tmp / "MinerU"
    nuevo = tmp / "Destilario"
    escribir(viejo / "config.json", '{"calidad": "maxima", "destino": "D:/Docs"}')
    escribir(viejo / "historial.json", '[{"md": "a.md"}]')
    escribir(viejo / "biblioteca.db", "sqlite-simulado")
    copiados = N.migrar_datos_desde_mineru(nuevo, viejo)
    assert set(copiados) == {"config.json", "historial.json", "biblioteca.db"}, copiados
    assert (viejo / "config.json").is_file(), "no debe borrar la carpeta anterior"
    # Si ya existe en destino, no sobrescribe
    (nuevo / "config.json").write_text('{"calidad": "auto"}', encoding="utf-8")
    assert N.migrar_datos_desde_mineru(nuevo, viejo) == []
    assert '"auto"' in (nuevo / "config.json").read_text(encoding="utf-8")


def main():
    pruebas = [v for k, v in sorted(globals().items()) if k.startswith("prueba_")]
    mal = 0
    for p in pruebas:
        tmp = Path(tempfile.mkdtemp(prefix="dest_ph_"))
        try:
            p(tmp)
            print("bien ", p.__name__)
        except Exception as e:
            mal += 1
            print("MAL  ", p.__name__, repr(e))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    print(f"{len(pruebas) - mal} de {len(pruebas)} pruebas bien")
    sys.exit(1 if mal else 0)


if __name__ == "__main__":
    main()
