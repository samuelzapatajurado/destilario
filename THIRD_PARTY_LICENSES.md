# Licencias de componentes de terceros

Destilario se distribuye bajo licencia **Apache 2.0** (ver `LICENSE` y `NOTICE`).
Los siguientes componentes y tipografías de terceros se utilizan como dependencias o en subproceso aislado:

| Componente | Versión | Licencia | Uso en Destilario | Texto |
|---|---|---|---|---|
| mineru | 4.4.6 | LicenseRef-MinerU-Open-Source-License | Motor de conversión de documentos (subproceso) | [ver](licencias/mineru.txt) |
| docvortex | 0.8.9 | MIT AND Apache-2.0 AND BSD-3-Clause | Representación intermedia de documentos de MinerU | [ver](licencias/docvortex.txt) |
| pywebview | 6.2.1 | BSD License | Ventana nativa Edge WebView2 | [ver](licencias/pywebview.txt) |
| pythonnet | 3.2.1 | MIT | Puente Python/.NET para Edge WebView2 en Windows | [ver](licencias/pythonnet.txt) |
| clr-loader | 0.3.1 | MIT | Cargador de runtime .NET para pythonnet | [ver](licencias/clr-loader.txt) |
| bottle | 0.13.5 | MIT | Servidor ligero interno de pywebview | [ver](licencias/bottle.txt) |
| proxy-tools | 0.1.0 | MIT | Utilidad de proxy usada por pywebview | [ver](licencias/proxy-tools.txt) |
| pillow | 13.0.0 | MIT-CMU | Generación de iconos y procesamiento de imágenes | [ver](licencias/pillow.txt) |
| pypdf | 7.2.0 | BSD-3-Clause | División, unión y diagnóstico de páginas PDF | [ver](licencias/pypdf.txt) |
| pypdfium2 | 5.15.2 | BSD-3-Clause, Apache-2.0, dependency licenses | Lectura de texto y páginas PDF | [ver](licencias/pypdfium2.txt) |
| reportlab | 5.1.3 | BSD License | Dibujo de recuadros en _layout.pdf | [ver](licencias/reportlab.txt) |
| python-docx | 1.2.0 | MIT | Lectura auxiliar de escritos Word en pruebas | [ver](licencias/python-docx.txt) |
| Newsreader (tipografía .woff2) | SIL OFL 1.1 | SIL Open Font License 1.1 | Tipografía editorial local de la interfaz WebView2 | [ver](licencias/newsreader-OFL.txt) |

## Nota sobre el motor MinerU

Destilario **no redistribuye** los binarios ni los pesos de los modelos de MinerU en este repositorio.
El script `instalar_motor.bat` instala MinerU 4.4.6 desde PyPI y sus modelos desde Hugging Face en un
entorno aislado del usuario (`C:\Herramientas\mineru4`), sujeto a la *MinerU Open Source License*
(Apache License 2.0 con términos adicionales de umbral comercial y atribución; ver `licencias/mineru.txt`).
