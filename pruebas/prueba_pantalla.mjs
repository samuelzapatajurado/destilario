// Prueba real de la interfaz WebView2 de Destilario (HTML/CSS/JS) en Chrome/Edge sin ventana.
// Verifica arranque con puente inyectado tardíamente (sin pantalla vacía), las 5 pestañas,
// Biblioteca v2 (catálogo + faltantes + modal carpetas), Verificar v2 (re-revisar + completar + informe),
// 0 errores de consola, 0 desbordes horizontales, y guarda capturas (claro, oscuro y compacto).
//
// Uso:
//   node pruebas/prueba_pantalla.mjs [CARPETA_CAPTURAS]
import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const INDEX = path.join(RAIZ, "destilario", "ui_web", "assets", "index.html");
const CAPTURAS = process.argv[2] ? path.resolve(process.argv[2]) : null;
const TMP = fs.mkdtempSync(path.join(os.tmpdir(), "dest_pantalla_"));
const PERFIL = path.join(TMP, "perfil");

const CANDIDATOS = [
  process.env.CHROME,
  "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
  "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
  "C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe",
].filter(Boolean);
const NAVEGADOR = CANDIDATOS.find((p) => fs.existsSync(p));
if (!NAVEGADOR) {
  console.error("No se encontró Chrome ni Edge para prueba_pantalla.mjs");
  process.exit(1);
}

const espera = (ms) => new Promise((ok) => setTimeout(ok, ms));

const PUENTE = `(() => {
  const F = window.__falso = {
    metaGuardados: [],
    revisadoVeces: 0,
    tema: "claro",
    carpetasExtra: ["D:\\\\Lecturas\\\\Seminario"],
    docs: [
      { id: 1, nombre: "Halperin_2013_Emotion_Regulation.pdf", ruta: "C:\\\\demo\\\\Halperin.pdf", es_pdf: true, peso: "PDF · 1,4 MB", estado: "listo", backend: "advanced", backend_nombre: "máxima calidad", md: "C:\\\\demo\\\\h.md", carpeta: "C:\\\\demo\\\\h", causa: "", explicacion: "", al_guardar: false, rebajado: false, motivo: "", t0: 0, modo: "todas", desde: "", hasta: "", rango: null, n_paginas: 12 },
      { id: 2, nombre: "Libro_Psicologia_Capitulos.pdf", ruta: "C:\\\\demo\\\\Libro.pdf", es_pdf: true, peso: "PDF · 8,2 MB", estado: "pendiente", backend: "", backend_nombre: "", md: "", carpeta: "", causa: "", explicacion: "", al_guardar: false, rebajado: false, motivo: "", t0: 0, modo: "tramo", desde: "41", hasta: "60", rango: [41, 60], n_paginas: 240 },
    ],
  };

  // Simula el arranque real de Edge WebView2: api llega vacía y se rellena 90 ms después.
  window.pywebview = { api: {} };
  addEventListener("DOMContentLoaded", () => setTimeout(() => {
    Object.assign(window.pywebview.api, funciones);
    dispatchEvent(new CustomEvent("pywebviewready"));
  }, 90));

  const funciones = {
    estado_inicial: async () => ({
      app: {
        nombre: "Destilario",
        version: "1.0.0",
        autor: "Samuel Zapata Jurado",
        filiacion: "Psicólogo clínico, Mente con Ciencia\\nDocente investigador, UNIMINUTO (Seccional Bello)\\nDocente e investigador, Universidad EAFIT",
        licencia: "Apache 2.0",
        cita_apa: "Zapata-Jurado, S. (2027). Destilario: aplicación de escritorio 100 % local para convertir documentos a Markdown, gestionar una biblioteca citable y verificar citas textuales (Versión 1.0.0) [Software de computación]. https://menteconciencia.com/apps/destilario",
        credito_motor: "El motor de conversión subyacente es MinerU (OpenDataLab, MinerU Open Source License), ejecutado en un entorno aislado.",
        ubicacion: "Aplicaciones Creadas\\\\Destilario",
      },
      cfg: { calidad: "auto", abrir: true, destino: "C:\\\\Users\\\\Demo\\\\Articulos", tema: F.tema, guardar: ["md", "figuras", "paginas", "diagnostico"], pulir: true, zotero: true, doi_internet: false, figuras: true, biblioteca: F.carpetasExtra },
      tema_efectivo: F.tema,
      calidades: [
        { clave: "auto", nombre: "Automática (recomendada)", detalle: "Empieza por la mejor y baja sola si la tarjeta gráfica no alcanza." },
        { clave: "maxima", nombre: "Máxima", detalle: "Tablas y fórmulas más limpias." },
        { clave: "equilibrada", nombre: "Equilibrada", detalle: "Algo menos de memoria." },
        { clave: "liviana", nombre: "Liviana", detalle: "Funciona siempre, incluso sin tarjeta gráfica." },
      ],
      salidas: [
        { clave: "md", nombre: "Texto en Markdown (.md)", detalle: "El documento destilado.", es_util: true, fijo: true },
        { clave: "figuras", nombre: "Figuras (carpeta images)", detalle: "Las figuras recortadas.", es_util: true, fijo: true },
        { clave: "paginas", nombre: "Texto con número de página (.json)", detalle: "Sirve para citar.", es_util: true, fijo: false },
        { clave: "diagnostico", nombre: "PDF de diagnóstico", detalle: "Recuadros de lectura.", es_util: true, fijo: false },
        { clave: "original", nombre: "Copia del original (.pdf)", detalle: "Copia idéntica.", es_util: false, fijo: false },
      ],
      zotero: { disponible: true, texto: "Encontré Zotero en este computador." },
      motor: { motor: true, cuda: true, gpu: "NVIDIA GeForce RTX 4060 Laptop GPU", version: "4.4.6" },
      convertir: { fase: "lista", calidad: "auto", cancelando: false, docs: F.docs, destino: "C:\\\\Users\\\\Demo\\\\Articulos", destino_corto: "Demo › Articulos" },
      biblioteca: { resumen: { docs: 32, paginas: 4686, sin_datos: 4 }, ocupada: false, avance: "", error: "" },
      verificar: { ruta: "C:\\\\demo\\\\Capitulo_3.docx", nombre: "Capitulo_3.docx", ocupada: false, avance: "", error: "", res: {
        resumen: { total: 3, bien: 1, mal: 1, ojo: 0, nada: 1 },
        textuales: [
          { estado: "texto", rotulo: "No coincide: el texto es distinto", grupo: "mal", texto: "de los mártires tiene una relación ambigua con el dolor", cita: "(Han, 2022, p. 19)", nota: "En la obra, p. 19:", libro: "de los mártires tiene una relación muy íntima con el dolor", distinto: [[35, 42]], distinto_obra: [[35, 45]], corregida: "“de los mártires tiene una relación muy íntima con el dolor” (Han, 2022, p. 19).", fila: { json: "j1", carpeta: "C:\\\\demo\\\\h", md: "C:\\\\demo\\\\h.md", titulo: "La sociedad paliativa", autores: "Han, B.", anio: "2022", pagina: 19, impresa: "19", texto: "La sociedad premoderna de los mártires tiene una relación muy íntima con el dolor.", cita: "(Han, 2022, p. 19)" }, puede_completar: false, orden: 0 },
          { estado: "sin_obra", rotulo: "No se puede revisar", grupo: "nada", texto: "Los esquemas precoces son estables y duraderos", cita: "(Young, 2013, p. 30)", nota: "El texto está tal cual en «Terapia de esquemas», p. 30, un documento sin autor o año.", libro: "", distinto: [], distinto_obra: [], corregida: "", fila: { json: "j2", carpeta: "C:\\\\demo\\\\y", md: "C:\\\\demo\\\\y.md", titulo: "Terapia de esquemas", autores: "", anio: "", pagina: 30, impresa: "30", texto: "Los esquemas precoces son estables y duraderos.", cita: "([falta el autor], [falta el año], p. 30)" }, puede_completar: true, orden: 1 },
          { estado: "ok", rotulo: "Coincide", grupo: "bien", texto: "La regulación emocional cambia las actitudes políticas", cita: "(Halperin et al., 2013, p. 387)", nota: "", libro: "", distinto: [], distinto_obra: [], corregida: "", fila: { json: "j3", carpeta: "C:\\\\demo\\\\h", md: "C:\\\\demo\\\\h.md", titulo: "Emotion Regulation", autores: "Halperin, E.; Porat, R.; Gross, J.", anio: "2013", pagina: 11, impresa: "387", texto: "La regulación emocional cambia las actitudes políticas.", cita: "(Halperin et al., 2013, p. 387)" }, puede_completar: false, orden: 2 },
        ],
        parafrasis: [{ quien: "Han", anio: "2022", esta: true, quiza: false }, { quien: "Foucault", anio: "1975", esta: false, quiza: false }],
      } },
      historial_total: 2,
    }),
    obtener_lectura: async () => ({
      ok: true,
      titulo: "Emotion Regulation in Intractable Conflicts",
      carpeta: "C:\\\\demo\\\\h",
      md_ruta: "C:\\\\demo\\\\h.md",
      markdown: "# Emotion Regulation\\n\\nLa regulación emocional cambia las actitudes políticas.",
      total_paginas: 12,
      bloques: [
        { tipo: "text", pagina: 1, text_level: 1, texto: "Can Emotion Regulation Change Political Attitudes?" },
        { tipo: "text", pagina: 1, text_level: 0, texto: "La regulación emocional cambia las actitudes políticas incluso en conflictos prolongados<sup>1</sup>." },
        { tipo: "text", pagina: 1, text_level: 0, texto: "La sociedad premoderna de los mártires tiene una relación muy íntima con el dolor.", cortes: [[39, 2]] },
        { tipo: "page_footnote", pagina: 1, text_level: 0, texto: "1. Datos recogidos en dos estudios experimentales." },
      ],
    }),
    contar_paginas_doc: async () => ({ ok: true, n_paginas: 240 }),
    fijar_rango: async (id, modo, d, h) => ({ ok: true, doc: { ...F.docs[1], modo, desde: d, hasta: h, rango: [Number(d) || 1, Number(h) || 10] } }),
    biblioteca_actualizar: async () => ({ ok: true, resumen: { docs: 32, paginas: 4686, sin_datos: 4 }, ocupada: false }),
    biblioteca_buscar: async (q) => ({
      ok: true,
      total_parrafos: 2,
      total_docs: 2,
      resumen: { docs: 32, paginas: 4686, sin_datos: 4 },
      resultados: [
        { doc: 1, json: "j1", carpeta: "C:\\\\demo\\\\h", md: "C:\\\\demo\\\\h.md", titulo: "La sociedad paliativa", autores: "Han, B.", anio: "2022", pagina: 19, impresa: "19", texto: "La sociedad premoderna de los mártires tiene una relación muy íntima con el dolor.", pasaje: "La sociedad premoderna de los mártires tiene una relación muy íntima con el dolor.", fragmento: "La sociedad premoderna de los mártires tiene una relación muy íntima con el dolor.", pasaje_en_fragmento: [0, 82], prefijo_elipsis: false, sufijo_elipsis: false, marcas: [[76, 81]], cita: "(Han, 2022, p. 19)", con_cita: "“La sociedad premoderna de los mártires tiene una relación muy íntima con el dolor” (Han, 2022, p. 19).", faltan_datos: false, sin_impresa: false, dudosa: true },
      ],
    }),
    biblioteca_listar_docs: async (soloFaltantes) => ({
      ok: true,
      resumen: { docs: 32, paginas: 4686, sin_datos: 4 },
      docs: [
        { id: 1, json: "j2", carpeta: "C:\\\\demo\\\\y", md: "C:\\\\demo\\\\y.md", titulo: "Terapia de esquemas", autores: "", anio: "", paginas: 412, completo: false, es_manual: false },
        ...(soloFaltantes ? [] : [{ id: 2, json: "j1", carpeta: "C:\\\\demo\\\\h", md: "C:\\\\demo\\\\h.md", titulo: "La sociedad paliativa", autores: "Han, B.", anio: "2022", paginas: 96, completo: true, es_manual: true }]),
      ],
    }),
    biblioteca_completar: async (j, a, n) => { F.metaGuardados.push([j, a, n]); return { ok: true, resumen: { docs: 32, paginas: 4686, sin_datos: 3 } }; },
    biblioteca_carpetas: async () => [
      { ruta: "C:\\\\Users\\\\Demo\\\\Articulos", corto: "Demo › Articulos", origen: "Carpeta de destino", extra: false, existe: true },
      { ruta: "D:\\\\Lecturas\\\\Seminario", corto: "Lecturas › Seminario", origen: "Añadida", extra: true, existe: true },
    ],
    biblioteca_quitar_carpeta: async () => ({ ok: true, carpetas: [{ ruta: "C:\\\\Users\\\\Demo\\\\Articulos", corto: "Demo › Articulos", origen: "Carpeta de destino", extra: false, existe: true }] }),
    mcp_estado: async () => ({ listo: true, incluido: false, programas: [
      { clave: "claude", nombre: "Claude Code", estado: "si", a_mano: false, detectado: true },
      { clave: "opencode", nombre: "OpenCode", estado: "no", a_mano: false, detectado: true },
    ] }),
    mcp_hacer: async (accion, programa) => { F.mcp = [accion, programa]; return { ok: true, mensaje: "Quedó conectado.", estado: { listo: true, incluido: false, programas: [
      { clave: "opencode", nombre: "OpenCode", estado: "si", a_mano: false, detectado: true },
    ] } }; },
    verificar_revisar_de_nuevo: async () => { F.revisadoVeces++; return { ok: true }; },
    verificar_copiar_informe: async () => ({ ok: true, copiado_win: true, markdown: "# Informe" }),
    historial_listar: async () => ({
      ok: true,
      total: 2,
      visibles: 2,
      resto: 0,
      destino_corto: "Demo › Articulos",
      grupos: [{
        grupo: "Hoy",
        items: [
          { titulo: "Can Emotion Regulation Change Political Attitudes?", origen: "halperin-2013.pdf", md: "C:\\\\demo\\\\h.md", carpeta: "C:\\\\demo\\\\h", meta: "Hace 5 min · máxima", existe: true },
          { titulo: "La sociedad paliativa", origen: "han-2022.pdf", md: "C:\\\\demo\\\\han.md", carpeta: "C:\\\\demo\\\\han", meta: "Hace 22 min · máxima", existe: true },
        ],
      }],
    }),
    ajustes_guardar: async (parche) => {
      if (parche.tema) F.tema = parche.tema === "oscuro" ? "oscuro" : "claro";
      return { ok: true, cfg: { calidad: "auto", abrir: true, destino: "C:\\\\Users\\\\Demo\\\\Articulos", tema: F.tema, guardar: ["md", "figuras", "paginas", "diagnostico"], pulir: true, zotero: true, doi_internet: false, figuras: true }, tema_efectivo: F.tema };
    },
    obtener_registro: async () => [{ texto: "[1/1] Halperin.pdf", nivel: "" }, { texto: "   listo (advanced)", nivel: "ok" }],
    copiar_texto: async () => ({ ok: true }),
    copiar_cita_app: async () => ({ ok: true, copiado_win: true, texto: "Zapata-Jurado, S. (2027)..." }),
    abrir_ruta: async () => ({ ok: true }),
  };
})();`;

const chrome = spawn(
  NAVEGADOR,
  [
    "--headless=new",
    "--remote-debugging-port=0",
    `--user-data-dir=${PERFIL}`,
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-extensions",
    "--disable-background-networking",
    "--disable-sync",
    "--window-size=1140,760",
    "about:blank",
  ],
  { stdio: "ignore", windowsHide: true }
);

let fallos = 0;
try {
  const archivo = path.join(PERFIL, "DevToolsActivePort");
  for (let i = 0; i < 100 && !fs.existsSync(archivo); i++) await espera(100);
  const puerto = fs.readFileSync(archivo, "utf8").split(/\r?\n/)[0];
  const pagina = (await (await fetch(`http://127.0.0.1:${puerto}/json`)).json()).find((t) => t.type === "page");
  const ws = new WebSocket(pagina.webSocketDebuggerUrl);
  await new Promise((ok, mal) => { ws.onopen = ok; ws.onerror = mal; });

  let n = 0;
  const pendientes = new Map();
  const errores = [];
  ws.onmessage = (m) => {
    const d = JSON.parse(m.data);
    if (d.method === "Runtime.exceptionThrown") {
      errores.push(d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text);
    }
    if (d.id && pendientes.has(d.id)) pendientes.get(d.id)(d);
  };
  const P = (method, params = {}) => new Promise((ok, mal) => {
    const id = ++n;
    pendientes.set(id, (d) => (d.error ? mal(new Error(d.error.message)) : ok(d.result)));
    ws.send(JSON.stringify({ id, method, params }));
  });
  const js = async (expression) => {
    const r = await P("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
    return r.result.value;
  };
  const revisa = (nombre, bien, detalle = "") => {
    if (bien) console.log("bien ", nombre);
    else { fallos++; console.error("FALLA", nombre, detalle); }
  };
  const captura = async (nombre) => {
    if (!CAPTURAS) return;
    fs.mkdirSync(CAPTURAS, { recursive: true });
    const { data } = await P("Page.captureScreenshot", { format: "png" });
    fs.writeFileSync(path.join(CAPTURAS, `${nombre}.png`), Buffer.from(data, "base64"));
  };
  const sinDesborde = () => js("document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1");

  await P("Page.enable");
  await P("Runtime.enable");
  await P("Emulation.setDeviceMetricsOverride", { width: 1140, height: 760, deviceScaleFactor: 1, mobile: false });
  await P("Page.addScriptToEvaluateOnNewDocument", { source: PUENTE });
  await P("Page.navigate", { url: pathToFileURL(INDEX).href + "?native=1#tema=claro" });

  for (let i = 0; i < 60; i++) {
    if (await js("Boolean(window.__destilarioListo)")) break;
    await espera(50);
  }
  revisa("arranque_tardio_sin_ventana_vacia", await js("Boolean(window.__destilarioListo)"));
  revisa("bloquea_window_open", await js("window.open('about:blank') === null"));

  // Barra lateral: el nombre de cada icono sale al pasar el mouse, y solo el de ese icono
  const raton = (x, y) => P("Input.dispatchMouseEvent", { type: "mouseMoved", x, y });
  const visibles = () => js(`[...document.querySelectorAll('#sidebar [data-letrero]')].filter((e) => { const s = getComputedStyle(e, '::after'); return s.display !== 'none' && s.visibility === 'visible' && s.opacity === '1'; }).map((e) => e.dataset.letrero).join('|')`);
  const letrerosA = async (sel) => {
    const [x, y] = await js(`(() => { const r = document.querySelector('${sel}').getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()`);
    await raton(x, y);
    await espera(160);
    for (let i = 0; i < 8 && !(await visibles()); i++) await espera(60);
    return visibles();
  };
  const ICONOS = [["#tab-convertir", "Convertir"], ["#tab-biblioteca", "Biblioteca"], ["#tab-verificar", "Verificar citas"], ["#tab-historial", "Historial"], ["#tab-ajustes", "Ajustes"]];
  const desplegada = [await letrerosA("#tab-verificar"), await letrerosA("#btn-sidebar-toggle")];
  revisa("letrero_desplegada_solo_boton", desplegada.join() === ",Plegar la barra lateral", JSON.stringify(desplegada));
  await js("document.getElementById('btn-sidebar-toggle').click()");
  await espera(220);
  for (const [sel, nombre] of ICONOS) {
    const visto = await letrerosA(sel);
    revisa(`letrero_${sel.slice(5)}`, visto === nombre, visto);
  }
  revisa("letrero_motor", (await letrerosA("#sidebar-motor-pill")) === (await js("document.getElementById('sidebar-motor-txt').textContent")));
  revisa("letrero_desplegar", (await letrerosA("#btn-sidebar-toggle")) === "Desplegar la barra lateral");
  await letrerosA("#tab-verificar");
  revisa("letrero_sin_desborde", await sinDesborde());
  await captura("00_letrero_claro");
  await js("document.getElementById('btn-sidebar-toggle').click()");
  await raton(700, 400);
  await espera(220);

  // 1. Convertir: seleccionar documento listo y leer hoja
  await js("document.querySelector('[data-doc-id=\"1\"]').click()");
  await espera(120);
  revisa("convertir_hoja_lectura", await js("document.querySelector('#hoja-content h1')?.textContent.includes('Emotion Regulation')"));
  revisa("hoja_marca_la_pagina_dentro_del_parrafo", await js("(() => { const c = document.querySelector('.hoja-corte'); return c?.textContent === 'página 2' && c.nextSibling.textContent.trim().startsWith('tiene una'); })()"));
  revisa("convertir_sin_desborde", await sinDesborde());
  await captura("01_convertir_claro");

  // Seleccionar PDF pendiente -> tarjeta rango
  await js("document.querySelector('[data-doc-id=\"2\"]').click()");
  await espera(80);
  revisa("convertir_tarjeta_rango", await js("document.getElementById('wb-rango').classList.contains('active')"));

  // 2. Biblioteca: búsqueda y catálogo v2
  await js("document.getElementById('tab-biblioteca').click()");
  await espera(80);
  await js("const inp = document.getElementById('bib-search-input'); inp.value = 'dolor'; inp.dispatchEvent(new Event('input'));");
  await espera(240);
  revisa("biblioteca_busqueda_y_cita", await js("document.querySelector('.passage-cita')?.textContent === '(Han, 2022, p. 19)'"));
  revisa("biblioteca_avisa_pagina_dudosa", await js("document.getElementById('panel-biblioteca')?.innerText.includes('puede seguir en la página siguiente') ?? document.body.innerText.includes('puede seguir en la página siguiente')"));
  await captura("02_biblioteca_buscar");

  await js("document.querySelector('[data-bvista=\"catalogo\"]').click()");
  await espera(120);
  revisa("biblioteca_catalogo_faltantes", await js("document.querySelector('.catalog-title')?.textContent === 'Terapia de esquemas'"));
  await captura("03_biblioteca_catalogo");

  // Modal carpetas
  await js("document.getElementById('btn-bib-carpetas').click()");
  await espera(80);
  revisa("biblioteca_modal_carpetas", await js("!document.getElementById('modal-carpetas').classList.contains('oculto') && document.querySelectorAll('.folder-item').length === 2"));
  await js("document.getElementById('btn-carpetas-cerrar').click()");

  // 3. Verificar v2
  await js("document.getElementById('tab-verificar').click()");
  await espera(100);
  revisa("verificar_tarjetas_y_botones", await js("document.querySelectorAll('.ver-card').length === 3 && !document.getElementById('btn-ver-revisar').classList.contains('oculto')"));
  revisa("verificar_completar_inline", await js("Boolean(document.querySelector('[data-vac=\"meta\"]'))"));
  revisa("verificar_dice_no_coincide", await js("document.getElementById('ver-status').textContent === '3 citas textuales: 1 coincide, 1 no coincide, 1 sin obra con que comparar.' && document.querySelector('.ver-card.g-mal .ver-badge').textContent.startsWith('No coincide')"));
  await captura("04_verificar_claro");

  // Editar autor y año directo desde Verificar -> dispara re-revisar
  await js("document.querySelector('[data-vac=\"meta\"]').click()");
  await espera(60);
  await js("document.getElementById('meta-autores').value = 'Young, J.'; document.getElementById('meta-anio').value = '2013'; document.getElementById('btn-meta-guardar').click()");
  await espera(120);
  revisa("verificar_guarda_y_revisa", await js("window.__falso.metaGuardados.length === 1 && window.__falso.revisadoVeces === 1"));

  // 4. Historial
  await js("document.getElementById('tab-historial').click()");
  await espera(100);
  revisa("historial_agrupado", await js("document.querySelectorAll('.hist-row').length === 2"));
  await captura("05_historial_claro");

  // 5. Ajustes + tema oscuro
  await js("document.getElementById('tab-ajustes').click()");
  await espera(100);
  revisa("ajustes_credito_mineru_y_apache", await js("document.getElementById('aj-licencia').textContent.includes('Apache 2.0') && document.getElementById('aj-credito-motor').textContent.includes('MinerU')"));
  revisa("ajustes_mcp_estado", await js("[...document.querySelectorAll('#aj-mcp .mcp-fila')].some((f) => f.innerText.includes('Claude Code') && f.innerText.includes('Conectado'))"));
  await js("document.querySelector('[data-mcp=\"conectar\"][data-prog=\"opencode\"]').click()");
  await espera(100);
  revisa("ajustes_mcp_conecta", await js("window.__falso.mcp.join() === 'conectar,opencode' && document.getElementById('aj-mcp').innerText.includes('Quedó conectado.')"));
  await js("document.querySelector('[data-tema=\"oscuro\"]').click()");
  await espera(120);
  revisa("tema_oscuro_aplicado", await js("document.documentElement.dataset.theme === 'dark'"));
  await captura("06_ajustes_oscuro");

  // Captura en modo compacto (460x640)
  await P("Emulation.setDeviceMetricsOverride", { width: 460, height: 640, deviceScaleFactor: 1, mobile: false });
  await js("document.getElementById('tab-convertir').click()");
  await espera(120);
  revisa("modo_compacto_sin_desborde", await sinDesborde());
  revisa("letrero_compacto", (await letrerosA("#tab-historial")) === "Historial" && (await sinDesborde()));
  await captura("07_compacto_oscuro");

  revisa("cero_guiones_largos_ni_medios", await js("!/[—–]/.test(document.body.innerText)"));
  revisa("cero_errores_js", errores.length === 0, JSON.stringify(errores));
  ws.close();
} finally {
  chrome.kill();
  try { fs.rmSync(TMP, { recursive: true, force: true }); } catch (_) {}
}

process.exit(fallos ? 1 : 0);
