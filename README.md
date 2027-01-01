# Destilario

**Destila documentos académicos en conocimiento citable, 100 % en local.**

Destilario es una aplicación de escritorio gratuita y de código abierto (Apache 2.0) para Windows 10 y 11 que convierte documentos complejos (PDF, Word, PowerPoint, Excel e imágenes) en Markdown limpio listo para IA y Obsidian, indexa toda tu biblioteca de lecturas con citas APA exactas y verifica las citas textuales de tus escritos contra tus propias fuentes.

Ningún documento sale de tu computador. No requiere cuentas, suscripciones ni conexión a internet después de descargar los modelos del motor.

---

## Qué hace Destilario

1. **Convertir (destilar a Markdown listo para IA y Obsidian)**
   - Convierte PDF, DOCX, PPTX, XLSX e imágenes mediante el motor aislado **MinerU 4** (acelerado por GPU NVIDIA con respaldo automático por CPU).
   - Permite convertir **solo un rango de páginas** de un libro conservando la numeración real del libro.
   - Divide libros largos (80 páginas o más) por tramos automáticamente para no agotar la memoria del equipo ni de la tarjeta gráfica.
   - Prepara el Markdown con marcas de página impresa (`<!-- p. 11 del PDF; p. 387 impresa -->`), también dentro del párrafo que cruza de una página a otra, recupera notas al pie, limpia portadas de editoriales y encabezados repetidos, nombra las figuras de forma legible y completa autores, año y revista desde **Zotero** (leyendo una copia sin tocar tu base) o, solo si lo activas, por DOI en Crossref.
2. **Biblioteca (buscar pasajes y citar en APA)**
   - Índice local SQLite FTS5 sobre todo lo convertido (compatible también con las carpetas de [Audiolector](https://github.com/samuelzapatajurado/audiolector)).
   - Copia el pasaje literal con su cita APA y la página impresa donde está ese pasaje, o las dos si cruza de una a otra (`pp. 508-509`); avisa si la página no se pudo comprobar o si falta el número impreso, el autor o el año. **Nunca inventa datos**.
   - Catálogo integrado con filtro **Faltan autor o año**, edición rápida con **Guardar y siguiente**, y gestor de carpetas indexadas.
3. **Verificar citas**
   - Analiza escritos en Word (`.docx`), PDF, Markdown o texto plano y compara cada cita textual con la obra correspondiente de tu Biblioteca.
   - Detecta diferencias palabra por palabra, errores de página, año u obra, citas de segunda mano y citas sin atribución.
   - Permite completar metadatos faltantes ahí mismo, re-revisar con un clic y copiar o guardar el informe de verificación en Markdown.
4. **Historial y Ajustes**
   - Historial agrupado por día (sin duplicar el texto de los documentos), tema claro/oscuro sincronizado con Windows, selección archivo por archivo de lo que se guarda e instancia única nativa (abrir el icono dos veces trae al frente la ventana ya abierta).

---

## Requisitos

- **Sistema operativo:** Windows 10 (1903 o superior) o Windows 11 de 64 bits con procesador Intel o AMD. El instalador agrega, si faltan, dos piezas gratuitas de Microsoft: Visual C++ y WebView2.
- **GPU (recomendada):** NVIDIA con al menos 8 GB de VRAM para calidad máxima (`advanced`). Sin GPU NVIDIA funciona automáticamente en modo liviano por CPU (`basic`).
- **Espacio en disco:** ~6 GB para el entorno aislado y modelos (~2,5 GB sin GPU NVIDIA) + al menos 20 GB libres durante conversiones exigentes.

---

## Instalación en dos pasos

1. **Descargar Destilario:**
   En [menteconciencia.com/apps/destilario](https://menteconciencia.com/apps/destilario), o en [Releases](https://github.com/samuelzapatajurado/destilario/releases/latest), baja `Destilario_v1.0.0.zip`. Haz clic derecho sobre el ZIP, elige **Extraer todo** y deja la carpeta `Destilario` en un lugar definitivo (por ejemplo, `Documentos`): el icono de la app apunta a ella, así que no la muevas ni la borres después. No abras los archivos desde dentro del ZIP.
2. **Instalar (una sola vez):**
   Haz doble clic en `instalar.bat`. Al terminar deja el icono **Destilario** en el Escritorio y en el Menú Inicio.
   *(Para instalar el motor en otra ruta, arrastra la carpeta de destino sobre `instalar.bat`.)*

El instalador hace todo en orden: agrega Visual C++ y WebView2 si faltan (los descarga de Microsoft y comprueba su firma), instala `uv`, crea un entorno aislado de Python 3.12 en `C:\Herramientas\mineru4`, instala MinerU 4.4.6, PyTorch (CUDA si detecta GPU NVIDIA, o CPU) y `pywebview`, comprueba que el motor arranque, descarga los modelos (~3 GB con GPU NVIDIA; ~0,8 GB sin ella) y crea los iconos.

**Si Windows muestra una advertencia** al abrir un `.bat`, es porque el archivo viene de internet y no tiene firma digital de pago. Puedes leer su contenido antes de abrirlo (clic derecho › **Editar**). Para continuar:

- En la ventana azul "Windows protegió su PC", pulsa **Más información** y luego **Ejecutar de todas formas**.
- En la ventana "Abrir archivo: Advertencia de seguridad", pulsa **Ejecutar**.
- Si falta Visual C++, Windows pide permiso de administrador para instalarlo: comprueba que diga **Microsoft Corporation** y pulsa **Sí**.
- Si tienes activado **Smart App Control** (Seguridad de Windows › Control de aplicaciones y navegador), Windows 11 puede bloquear la instalación sin dejarte continuar, porque Destilario no tiene firma de pago.

**Qué esperar:** se abre una ventana negra, pide pulsar una tecla para empezar y descarga varios GB; puede tardar bastante según tu internet. No la cierres hasta que diga "DESTILARIO QUEDO INSTALADO". Si algo falla, dice qué paso fue y qué hacer. Si se corta, vuelve a abrir `instalar.bat`: si el motor ya estaba completo lo conserva, y si quedó a medias te pide escribir `SI` para instalarlo de nuevo.

**Si mueves la carpeta de Destilario,** abre `Crear acceso directo.bat` en la nueva ubicación para que el icono vuelva a funcionar.

**Para desinstalar,** borra la carpeta de Destilario, `C:\Herramientas\mineru4`, `%APPDATA%\Destilario` (tus ajustes y el índice de la Biblioteca) y los accesos directos. Tus documentos convertidos no se tocan, salvo que los hayas guardado dentro de esas carpetas.

Para uso desde consola también está disponible `convertir.bat` / `convertir.py`.

---

## Usarlo desde un programa de IA (MCP)

`destilario/mcp_servidor.py` es un servidor MCP local (stdio) para que un programa de IA consulte tu Biblioteca. Solo lee: guarda su propio índice (en `C:\Herramientas\mcp-apps\datos` si esa instalación existe, si no en `%LOCALAPPDATA%\Destilario\mcp`, o donde diga `MCP_APPS_DATOS`) y toma de la app la configuración, el historial y los autores y años escritos a mano.

**Lo fácil:** en la app, abre **Ajustes** y busca **Usar con un programa de IA**.

1. Pulsa **Instalar** (una sola vez, con internet). Crea un entorno de Python aparte, en `%LOCALAPPDATA%\Destilario\mcp`, con las versiones exactas de `requisitos_mcp.txt`; para quitarlo, borra esa carpeta.
2. Pulsa **Conectar** en Claude Code, Antigravity u OpenCode. Se guarda una copia de su configuración y solo se agrega esta app; **Desconectar** la quita.
3. Para cualquier otro programa compatible con MCP, usa **Copiar configuración** y pégala donde pida sus servidores.

Lo que puede hacer el programa de IA:

- `buscar_en_biblioteca`: pasajes literales con su cita APA, listos para pegar, con avisos de lo que falte.
- `leer_paginas`: el texto de hasta 5 páginas del PDF (sin títulos, tablas ni bibliografía).
- `listar_documentos`: el catálogo, con filtro y la opción de ver solo los que no tienen autor o año.
- `verificar_citas`: revisa las citas textuales de un `.docx`, `.pdf`, `.md` o `.txt` y devuelve el informe.

**A mano:** un entorno de Python 3.11 o superior con `pip install -r requisitos_mcp.txt`, y esta configuración (ajusta las rutas):

```json
{
  "mcpServers": {
    "destilario": {
      "command": "C:\\ruta\\al\\entorno\\Scripts\\python.exe",
      "args": ["-X", "utf8", "C:\\ruta\\a\\Destilario\\destilario\\mcp_servidor.py"]
    }
  }
}
```

**Privacidad:** el servidor corre en tu equipo, pero los pasajes, títulos e informes que devuelve llegan al proveedor de la IA que estés usando. Si un documento es sensible, no lo tengas en las carpetas de la Biblioteca mientras uses esta opción. Si quitas una carpeta de la Biblioteca, el servidor olvida sus documentos en la siguiente consulta (a lo sumo, un minuto después).

---

## Privacidad

- Toda la conversión, la indexación (`%APPDATA%\Destilario\biblioteca.db`) y la verificación de citas ocurren localmente.
- Zotero se lee siempre desde una copia temporal de solo lectura.
- La consulta de DOI a Crossref viene **apagada por defecto** y, si se enciende, solo envía el identificador DOI, nunca el texto del documento.

---

## Atribución y licencia

- **Destilario** se distribuye bajo licencia **Apache License 2.0** (ver [`LICENSE`](LICENSE) y [`NOTICE`](NOTICE)).
- **Motor subyacente:** Destilario invoca en un subproceso aislado a [MinerU](https://github.com/opendatalab/MinerU) (OpenDataLab / MinerU Team, *MinerU Open Source License*). Destilario es un proyecto independiente y no redistribuye los pesos de MinerU en este repositorio.
- El listado completo de dependencias y licencias está en [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md) y en [`licencias/`](licencias/).

---

## Cómo citar

> Zapata-Jurado, S. (2027). *Destilario: aplicación de escritorio 100 % local para convertir documentos a Markdown, gestionar una biblioteca citable y verificar citas textuales* (Versión 1.0.0) [Software de computación]. https://menteconciencia.com/apps/destilario

Desarrollado por **Samuel Zapata Jurado** ([ORCID 0009-0007-7958-8888](https://orcid.org/0009-0007-7958-8888)), Programa de Psicología (Grupo GIPSS), **Corporación Universitaria Minuto de Dios, UNIMINUTO**.
