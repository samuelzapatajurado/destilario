---
titulo: LEEME de Destilario
tipo: guia
proyecto: Destilario
estado: vigente
actualizado: 2026-12-16
---

> Índice del proyecto: [[../00_MAPA/MOC_Destilario|MOC_Destilario]] · Ver también [[../00_MAPA/Conceptos/Limite de VRAM 8GB|Límite de VRAM 8GB]]

# Destilario: documentos en conocimiento citable

Aplicación de escritorio 100 % local para convertir documentos a Markdown preparado para IA y Obsidian, buscar pasajes en tu Biblioteca con citas APA exactas y verificar citas textuales de tus escritos. Antes conocida como `_MinerU` (renombrada el 2026-12-16 para separar la identidad propia de la app del motor subyacente **MinerU 4**).

---

## Los dos pasos

1. **`instalar.bat`**: agrega Visual C++ y WebView2 si faltan (`preparar_windows.ps1`), instala el entorno aislado en `C:\Herramientas\mineru4` (MinerU 4.4.6, PyTorch CUDA/CPU, `pywebview` y modelos), comprueba que arranque (`herramientas/comprobar_motor.py`) y deja el icono en el Escritorio y Menú Inicio. Una sola vez; si el motor ya está completo, lo conserva. *(Ya lo tienes listo.)* Para rehacer solo el icono: **`Crear acceso directo.bat`**.
2. **Icono Destilario**: el uso diario, en ventana nativa Edge WebView2 y con instancia única (si abres el icono dos veces, trae al frente la ventana ya abierta).

Desde consola sigue funcionando `convertir.bat` / `convertir.py` (también usado por [[../00_MAPA/MOC_Audiolector|Audiolector]]).

---

## Migración automática de datos

Tus preferencias, historial y Biblioteca viven ahora en `%APPDATA%\Destilario\`:

- `config.json` (preferencias y carpetas de la Biblioteca)
- `historial.json` (títulos, nombres y rutas, nunca el texto)
- `biblioteca.db` (índice SQLite FTS5 en modo WAL con tus pasajes y los autores/años completados a mano)

Al abrir Destilario por primera vez, si aún no existen esos archivos pero existe `%APPDATA%\MinerU\`, **se copian automáticamente** sin borrar la carpeta vieja.

---

## Las cinco secciones

### 1. Convertir
- Suelta PDF, DOCX, PPTX, XLSX o imágenes (o una carpeta entera) sobre la ventana.
- Al hacer clic en un PDF pendiente puedes elegir **Qué páginas convertir** (*Todas* o *Solo algunas*, conservando la numeración del libro).
- Los libros de 80 páginas o más se dividen automáticamente en tramos de 40 páginas (`destilario/partes.py`) y se unen al final.
- Al terminar, el panel derecho muestra la **Hoja de lectura** (con figuras, tablas, fórmulas y notas al pie) o el **Markdown** crudo, con botones **Copiar texto** y **Abrir carpeta**.

### 2. Biblioteca
- **Buscar pasajes:** busca palabras, prefijos o frases exactas entre comillas en todo lo convertido por Destilario y Audiolector. Copia el pasaje literal con su cita APA y la página impresa donde está ese pasaje, o las dos si cruza de una a otra (`pp. 508-509`). Avisa si falta autor, año o página impresa, o si la página no se pudo comprobar; nunca los inventa.
- **Documentos (catálogo):** lista todas las obras indexadas, permite filtrar por **Faltan autor o año**, y editar metadatos rápido con **Guardar y siguiente**.
- **Carpetas:** muestra las carpetas automáticas y permite añadir o quitar carpetas extra de la Biblioteca.
- `del_nombre()` reconoce patrones como `Bhaskar, R. (2008) - ...`, `Han_2022_-_...`, `Canino_y_Alegria_2008_-_...`, `Lopez-Mallama_et_al_2026_-_...` y `Perez_Almonacid_2022_...`.

### 3. Verificar
- Elige o suelta un Word (`.docx`), PDF, `.md` o `.txt`. Compara cada cita textual (comillas o bloque) con las obras de tu Biblioteca.
- Permite filtrar **Todas / Por corregir**, **Volver a revisar** con un clic, **Completar autor y año** directamente cuando encuentra el texto en una obra sin metadatos (re-verificando al guardar), **Copiar con la cita corregida**, **Copiar informe** y **Guardar informe (.md)**.
- No juzga paráfrasis: de ellas solo indica si la obra está en tu Biblioteca.

### 4. Historial
- Agrupado por día (*Hoy*, *Ayer*, fecha), con buscador instantáneo, **Abrir**, **Copiar texto**, **Carpeta**, **Buscar conversiones anteriores** y **Vaciar historial**.

### 5. Ajustes
- Calidad predeterminada, carpeta de destino, abrir al terminar, transcribir figuras, preparar para IA y Obsidian, Zotero (copia de solo lectura), DOI en Crossref (apagado por defecto) y elección archivo por archivo de qué se guarda.
- Tema **Claro / Oscuro / Predeterminado** (sincronizado con la barra de título de Windows).
- Estado del motor (**Tarjeta gráfica**, **Motor MinerU**, **Registro** en modal) y tarjeta **Autor, cita APA, licencia Apache 2.0 y crédito a MinerU (OpenDataLab)**.

---

## El motor: MinerU 4

Destilario invoca **MinerU 4.4.6** en `C:\Herramientas\mineru4` a través de `destilario/mineru_v4.py`, sin internet (`HF_HUB_OFFLINE=1`).

| Calidad (app) | Motor | Tarjeta | Nota |
|---|---|---|---|
| Máxima | `advanced` | 7,3 a 7,5 GB | La más limpia en tablas, fórmulas y texto |
| Equilibrada | `standard` | 6,8 GB | Puede partir palabras o perder celdas |
| Liviana | `basic` | 1,6 a 2,1 GB / CPU | Funciona siempre, incluso sin GPU |

Al convertir en máxima calidad, Windows puede ampliar la memoria virtual temporalmente; conviene mantener al menos 20 GB libres en el disco.

---

## Pruebas y estructura del código

```text
Destilario/
├── Destilario.pyw              # Ventana nativa Edge WebView2 (sin consola)
├── convertir.py / .bat         # CLI de consola (compatible con Audiolector)
├── destilario/                 # Paquete Python (nucleo, motor, mineru_v4, partes, pulido, identidad, biblioteca, verificador, ui_web/)
├── herramientas/               # generar_icono.py, reunir_licencias.py y comprobar_motor.py
├── licencias/                  # Textos completos de licencias de terceros
├── pruebas/                    # Pruebas unitarias, de puente WebView2, de pantalla y de ventana real
├── LICENSE / NOTICE / THIRD_PARTY_LICENSES.md / pyproject.toml / README.md
└── instalar.bat / preparar_windows.ps1 / crear_acceso.ps1 / reparar_gpu.bat / diagnostico_app.bat
```

## Red de enlaces

- Índice: [[../00_MAPA/MAPA_GENERAL|MAPA_GENERAL]]
- Proyecto: [[../00_MAPA/MOC_Destilario|MOC_Destilario]]
- Conceptos: [[../00_MAPA/Conceptos/Limite de VRAM 8GB|Límite de VRAM 8GB]] · [[../00_MAPA/Conceptos/Procesamiento local y privacidad|Procesamiento local y privacidad]] · [[../00_MAPA/Conceptos/Accesos directos de escritorio|Accesos directos de escritorio]]
- Registro de avance: [[../MEMORIA_PROYECTO|MEMORIA_PROYECTO]]
