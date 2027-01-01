/* Destilario WebView2 - Controlador de interfaz (100 % offline, 0 dependencias) */
(function () {
  "use strict";

  const ICONS = {
    brand: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none"><path d="M9 3h6M10 3v5.2L5.6 15.8A3 3 0 0 0 8.2 20h7.6a3 3 0 0 0 2.6-4.2L14 8.2V3" stroke="#93C5FD" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><path d="M8.5 15.5h7" stroke="#60A5FA" stroke-width="1.8" stroke-linecap="round"/><circle cx="12" cy="17.8" r="1.4" fill="#DBEAFE"/></svg>',
    panel: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/></svg>',
    convertir: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M9 14l2 2 4-4"/></svg>',
    biblioteca: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>',
    verificar: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>',
    historial: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>',
    ajustes: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.85 1 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>',
    subir: '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>',
    lupa: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
    aviso: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
    ok: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="var(--verde)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="m9 12 2 2 4-4"/></svg>',
    error: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="var(--rojo)" stroke-width="2.2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="m15 9-6 6M9 9l6 6"/></svg>',
    archivo: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="var(--gris)" stroke-width="1.8" stroke-linecap="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/></svg>',
    girando: '<svg class="spin" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="var(--acento-t)" stroke-width="2.2" stroke-linecap="round"><path d="M21 12a9 9 0 1 1-6.2-8.56"/></svg>',
  };

  const state = {
    tab: "convertir",
    app: null,
    cfg: {},
    calidades: [],
    salidas: [],
    zotero: { disponible: false, texto: "" },
    motor: null,
    convertir: { fase: "vacia", calidad: "auto", cancelando: false, docs: [], destino: "", destino_corto: "" },
    selDocId: null,
    leyendo: null, // { titulo, carpeta, md_ruta, markdown, total_paginas, bloques, origenTexto, resaltarTexto, resaltarPagina }
    vistaHoja: "lectura",
    notaPie: "",
    // Biblioteca v2
    bibVista: "buscar", // buscar | catalogo
    bibConsulta: "",
    bibRes: { resultados: [], total_parrafos: 0, total_docs: 0 },
    bibResumen: { docs: 0, paginas: 0, sin_datos: 0 },
    bibOcupada: false,
    bibAvance: "",
    bibError: "",
    catFiltro: "todos", // todos | faltantes
    catBusqueda: "",
    catDocs: [],
    // Verificar v2
    ver: { ruta: "", nombre: "", ocupada: false, avance: "", error: "", res: null },
    verFiltro: "todas",
    // Historial
    histFiltro: "",
    histDatos: { grupos: [], total: 0, visibles: 0, resto: 0, destino_corto: "" },
    // Ajustes
    detalleSalidas: false,
    // Modales
    metaContexto: null, // { clave_json, titulo, autores, anio, origen: "biblioteca"|"catalogo"|"verificar", siguienteLista: [] }
    confirmCallback: null,
  };

  let api = null;
  let booted = false;
  let eventsBound = false;
  let timerReloj = null;
  let bibDebounce = null;
  let toastTimer = null;
  let busyGuard = false;

  const $ = (id) => document.getElementById(id);

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function mmss(seg) {
    const s = Math.max(0, Math.floor(seg || 0));
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  }

  function nDocs(n) {
    return `${n} documento${n === 1 ? "" : "s"}`;
  }

  function aplicarTema(temaEff) {
    document.documentElement.dataset.theme = temaEff === "oscuro" ? "dark" : "light";
  }

  function toast(msg, ms = 2600) {
    const el = $("toast");
    if (!el || !msg) return;
    el.textContent = msg;
    el.classList.remove("oculto");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.add("oculto"), ms);
  }

  async function copiarAlPortapapeles(texto) {
    if (!texto) return;
    try {
      if (api && typeof api.copiar_texto === "function") {
        await api.copiar_texto(texto);
        return;
      }
    } catch (_) {}
    try {
      await navigator.clipboard.writeText(texto);
    } catch (_) {}
  }

  async function conGuard(fn) {
    if (busyGuard) return;
    busyGuard = true;
    try {
      return await fn();
    } finally {
      setTimeout(() => { busyGuard = false; }, 160);
    }
  }

  // ---------------- Eventos recibidos desde Python ----------------
  window.__destilarioEvento = function (ev) {
    if (!ev || !ev.tipo) return;
    if (ev.tipo === "motor") {
      state.motor = ev.motor;
      renderMotor();
      renderConvertir();
    } else if (ev.tipo === "convertir") {
      state.convertir = {
        fase: ev.fase,
        calidad: ev.calidad,
        cancelando: ev.cancelando,
        docs: ev.docs || [],
        destino: ev.destino || "",
        destino_corto: ev.destino_corto || "",
      };
      if (state.convertir.fase === "convirtiendo") {
        iniciarReloj();
      } else {
        detenerReloj();
      }
      renderConvertir();
      renderBadges();
    } else if (ev.tipo === "doc_listo") {
      if (!state.leyendo) {
        const d = state.convertir.docs.find((x) => x.id === ev.doc_id);
        if (d) {
          state.selDocId = d.id;
          abrirHojaDeDoc(d);
        }
      }
    } else if (ev.tipo === "biblioteca") {
      state.bibOcupada = Boolean(ev.ocupada);
      state.bibAvance = ev.avance || "";
      state.bibError = ev.error || "";
      if (ev.resumen) state.bibResumen = ev.resumen;
      if (ev.fin) {
        if (state.bibVista === "buscar" && state.bibConsulta.trim().length >= 3) {
          consultarBiblioteca();
        } else if (state.bibVista === "catalogo") {
          cargarCatalogo();
        }
      }
      renderBiblioteca();
      renderBadges();
    } else if (ev.tipo === "verificar") {
      state.ver.ocupada = Boolean(ev.ocupada);
      state.ver.ruta = ev.ruta || state.ver.ruta;
      state.ver.nombre = ev.nombre || state.ver.nombre;
      state.ver.avance = ev.avance || "";
      state.ver.error = ev.error || "";
      if (ev.res !== undefined) state.ver.res = ev.res;
      renderVerificar();
    } else if (ev.tipo === "historial_cambio") {
      state.histDatos.total = ev.total ?? state.histDatos.total;
      if (state.tab === "historial") cargarHistorial();
      renderBadges();
    } else if (ev.tipo === "ir_a" && ev.pestana) {
      irA(ev.pestana);
    } else if (ev.tipo === "log") {
      if (!$("modal-registro").classList.contains("oculto")) {
        cargarRegistro();
      }
    }
  };

  function iniciarReloj() {
    if (timerReloj) return;
    timerReloj = setInterval(() => {
      if (state.convertir.fase !== "convirtiendo") {
        detenerReloj();
        return;
      }
      renderDocList();
    }, 500);
  }

  function detenerReloj() {
    if (timerReloj) {
      clearInterval(timerReloj);
      timerReloj = null;
    }
  }

  // ---------------- Navegación ----------------
  function irA(tab) {
    state.tab = tab;
    window.__destilarioPestana = tab;
    document.querySelectorAll(".nav-item").forEach((btn) => {
      const activo = btn.dataset.tab === tab;
      btn.classList.toggle("active", activo);
      btn.setAttribute("aria-selected", String(activo));
    });
    document.querySelectorAll(".tab-panel").forEach((p) => {
      p.classList.toggle("active", p.id === `panel-${tab}`);
    });
    renderMotorBanner();
    if (tab === "biblioteca") {
      if (api) api.biblioteca_actualizar(false);
      if (state.bibVista === "catalogo") {
        cargarCatalogo();
      } else {
        setTimeout(() => $("bib-search-input")?.focus(), 40);
      }
    } else if (tab === "historial") {
      cargarHistorial();
    } else if (tab === "verificar") {
      renderVerificar();
    } else if (tab === "ajustes") {
      cargarMcp();
    }
  }

  // ---------------- Render: Badges y Motor ----------------
  function renderBadges() {
    const bConv = $("badge-convertir");
    const nConv = state.convertir.docs.length;
    bConv.textContent = String(nConv);
    bConv.classList.toggle("oculto", nConv === 0);

    const bBib = $("badge-biblioteca");
    const nBib = state.bibResumen.docs || 0;
    bBib.textContent = String(nBib);
    bBib.classList.toggle("oculto", nBib === 0);

    const faltanPill = $("bib-faltan-pill");
    const faltan = state.bibResumen.sin_datos || 0;
    faltanPill.textContent = `${faltan} sin datos`;
    faltanPill.classList.toggle("oculto", faltan === 0);

    const bHist = $("badge-historial");
    const nHist = state.histDatos.total || 0;
    bHist.textContent = String(nHist);
    bHist.classList.toggle("oculto", nHist === 0);
  }

  function renderMotorBanner() {
    const banner = $("motor-banner");
    const m = state.motor;
    if (!m || state.tab !== "convertir") {
      banner.classList.add("oculto");
      return;
    }
    if (!m.motor) {
      $("motor-banner-title").textContent = "No encuentro el motor de conversión (MinerU).";
      $("motor-banner-desc").textContent = "Ejecuta instalar_motor.bat y vuelve a abrir Destilario.";
      banner.classList.remove("oculto");
    } else if (!m.cuda) {
      $("motor-banner-title").textContent = "La tarjeta gráfica no está disponible.";
      $("motor-banner-desc").textContent = "Se convertirá en calidad liviana: las tablas salen menos limpias.";
      banner.classList.remove("oculto");
    } else {
      banner.classList.add("oculto");
    }
  }

  function renderMotor() {
    renderMotorBanner();
    renderEstadoMotor();
    $("sidebar-motor-pill").dataset.letrero = $("sidebar-motor-txt").textContent;
  }

  function renderEstadoMotor() {
    const m = state.motor;
    const dot = $("sidebar-motor-dot");
    const txt = $("sidebar-motor-txt");
    const ajGpu = $("aj-motor-gpu");
    const ajVer = $("aj-motor-ver");
    const btnComp = $("btn-aj-comprobar");

    if (!m) {
      dot.className = "dot dot-muted";
      txt.textContent = "Comprobando motor…";
      ajGpu.textContent = "Comprobando…";
      ajVer.textContent = "Comprobando…";
      btnComp.disabled = true;
      return;
    }
    btnComp.disabled = false;
    if (m.cuda) {
      const gpuLimpia = (m.gpu || "").replace("NVIDIA ", "").replace(" GPU", "");
      ajGpu.innerHTML = `<span class="dot dot-ok"></span>${esc(gpuLimpia ? "Lista · " + gpuLimpia : "Lista")}`;
    } else {
      ajGpu.innerHTML = `<span class="dot dot-warn"></span>No disponible`;
    }
    if (m.motor) {
      const ver = m.version ? `MinerU ${m.version}` : "MinerU";
      ajVer.innerHTML = `<span class="dot dot-ok"></span>${esc(ver)}`;
      dot.className = m.cuda ? "dot dot-ok" : "dot dot-warn";
      txt.textContent = m.cuda ? `${ver} · GPU` : `${ver} · CPU`;
    } else {
      ajVer.innerHTML = `<span class="dot dot-err"></span>No encontrado`;
      dot.className = "dot dot-err";
      txt.textContent = "Motor no encontrado";
    }
  }

  function rotularPlegado(plegada) {
    const btn = $("btn-sidebar-toggle");
    const texto = plegada ? "Desplegar la barra lateral" : "Plegar la barra lateral";
    btn.setAttribute("aria-expanded", String(!plegada));
    btn.setAttribute("aria-label", texto);
    btn.dataset.letrero = texto;
  }

  // ---------------- Render: 1. Convertir ----------------
  function hayGpu() {
    return state.motor === null ? true : Boolean(state.motor.cuda);
  }

  function hayMotor() {
    return state.motor === null ? true : Boolean(state.motor.motor);
  }

  function renderDocList() {
    const lista = $("doc-list");
    const docs = state.convertir.docs;
    const quieta = state.convertir.fase !== "convirtiendo";

    if (!docs.length) {
      lista.innerHTML = '<div class="doc-list-empty">Todavía no hay documentos.</div>';
      return;
    }

    const ahora = Date.now() / 1000;
    lista.innerHTML = docs.map((d) => {
      let ic = ICONS.archivo;
      let sub = d.peso;
      let clsSub = "";
      if (d.estado === "trabajando") {
        ic = ICONS.girando;
        sub = `Convirtiendo · ${mmss(ahora - d.t0)}`;
        clsSub = "st-work";
      } else if (d.estado === "listo") {
        if (d.rebajado) {
          ic = `<span style="color:var(--ambar)">${ICONS.aviso}</span>`;
          sub = `${d.backend_nombre} · ${d.motivo}`;
          clsSub = "st-warn";
        } else {
          ic = ICONS.ok;
          sub = d.backend_nombre ? `Listo · ${d.backend_nombre}` : "Listo";
        }
      } else if (d.estado === "fallo") {
        ic = ICONS.error;
        sub = d.al_guardar ? "No se pudo guardar" : "No se pudo convertir";
        clsSub = "st-err";
      } else if (!quieta) {
        sub = "En cola";
      } else if (state.convertir.fase === "cancelada") {
        sub = "Sin convertir";
      } else if (d.modo === "tramo" && d.rango) {
        sub = `${d.peso} · págs. ${d.rango[0]} a ${d.rango[1]}`;
      } else if (d.modo === "tramo") {
        ic = `<span style="color:var(--ambar)">${ICONS.aviso}</span>`;
        sub = `${d.peso} · revisa las páginas`;
        clsSub = "st-warn";
      }
      const sel = !state.leyendo && state.selDocId === d.id ? "selected" : "";
      const pend = quieta && d.estado === "pendiente" ? "pending" : "";
      const rmBtn = quieta ? `<button class="doc-row-rm" data-rm="${d.id}" type="button" title="Quitar">×</button>` : "";
      return `
        <div class="doc-row ${sel} ${pend}" data-doc-id="${d.id}" role="option" aria-selected="${Boolean(sel)}">
          <span class="doc-row-ic">${ic}</span>
          <div class="doc-row-body">
            <div class="doc-row-name" title="${esc(d.nombre)}">${esc(d.nombre)}</div>
            <div class="doc-row-sub ${clsSub}">${esc(sub)}</div>
          </div>
          ${rmBtn}
        </div>`;
    }).join("");
  }

  function mostrarWb(id) {
    document.querySelectorAll(".wb-view").forEach((v) => v.classList.toggle("active", v.id === id));
  }

  function renderWorkbench() {
    if (state.leyendo) {
      mostrarWb("wb-hoja");
      renderHoja();
      return;
    }
    const docs = state.convertir.docs;
    if (!docs.length) {
      mostrarWb("wb-vacia");
      return;
    }
    const d = docs.find((x) => x.id === state.selDocId) || null;
    if (!d) {
      mostrarWb("wb-fantasma");
      return;
    }
    if (d.estado === "pendiente" && d.es_pdf && state.convertir.fase !== "convirtiendo") {
      mostrarWb("wb-rango");
      renderRango(d);
      return;
    }
    if (d.estado === "pendiente") {
      mostrarWb("wb-fantasma");
      return;
    }
    if (d.estado === "trabajando") {
      mostrarWb("wb-mensaje");
      $("wb-msg-ic").innerHTML = ICONS.girando;
      $("wb-msg-title").textContent = "Destilando este documento";
      $("wb-msg-text").textContent = "Aparecerá aquí formateado en cuanto termine.";
      $("wb-msg-file").textContent = d.nombre;
      $("wb-msg-actions").innerHTML = "";
      return;
    }
    if (d.estado === "fallo") {
      mostrarWb("wb-mensaje");
      $("wb-msg-ic").innerHTML = ICONS.error;
      $("wb-msg-title").textContent = d.al_guardar
        ? "Se convirtió, pero no se pudo guardar"
        : "No se pudo convertir";
      $("wb-msg-text").textContent = d.explicacion || "No quedó registrada la causa. Mira el registro.";
      $("wb-msg-file").textContent = d.nombre;
      $("wb-msg-actions").innerHTML = `
        <button class="btn btn-primary btn-sm" id="btn-msg-reintentar" type="button">Reintentar</button>
        <button class="btn btn-secondary btn-sm" id="btn-msg-registro" type="button">Ver registro</button>`;
      $("btn-msg-reintentar").onclick = () => api && api.reintentar([d.id]);
      $("btn-msg-registro").onclick = abrirModalRegistro;
      return;
    }
    if (d.estado === "listo") {
      if (!state.leyendo || state.leyendo.carpeta !== d.carpeta) {
        abrirHojaDeDoc(d);
      } else {
        mostrarWb("wb-hoja");
        renderHoja();
      }
    }
  }

  function renderRango(d) {
    const n = d.n_paginas;
    $("rango-desc").textContent = n === null
      ? "Contando páginas del PDF…"
      : n > 0
        ? `Este PDF tiene ${n} página${n === 1 ? "" : "s"}.`
        : "No pude saber cuántas páginas tiene este PDF: se convertirá entero.";
    $("rango-todas").checked = d.modo !== "tramo";
    $("rango-tramo").checked = d.modo === "tramo";
    const inDesde = $("rango-desde");
    const inHasta = $("rango-hasta");
    if (document.activeElement !== inDesde) inDesde.value = d.desde || "";
    if (document.activeElement !== inHasta) inHasta.value = d.hasta || "";
    inDesde.disabled = !n;
    inHasta.disabled = !n;
    const fb = $("rango-feedback");
    if (d.modo === "tramo" && n > 0) {
      if (d.rango) {
        const k = d.rango[1] - d.rango[0] + 1;
        fb.textContent = `Se convertirá${k === 1 ? "" : "n"} ${k} página${k === 1 ? "" : "s"}: de la ${d.rango[0]} a la ${d.rango[1]}.`;
        fb.className = "rango-feedback";
      } else {
        fb.textContent = `Escribe dos números entre 1 y ${n}; el primero no puede ser mayor que el segundo.`;
        fb.className = "rango-feedback err";
      }
    } else {
      fb.textContent = "";
      fb.className = "rango-feedback";
    }
    $("rango-archivo").textContent = d.nombre;
  }

  async function abrirHojaDeDoc(d, extra = {}) {
    if (!api || (!d.carpeta && !d.md)) return;
    const res = await api.obtener_lectura(d.carpeta || "", d.md || "");
    if (!res || !res.ok) return;
    state.leyendo = { ...res, ...extra };
    mostrarWb("wb-hoja");
    renderHoja();
  }

  function formatearSuperSub(texto) {
    const partes = String(texto || "").split(/(<(?:sup|sub)>.*?<\/(?:sup|sub)>)/gi);
    return partes.map((p) => {
      const m = /^<(sup|sub)>(.*?)<\/\1>$/i.exec(p);
      if (m) return `<${m[1].toLowerCase()}>${esc(m[2].replace(/<[^>]+>/g, ""))}</${m[1].toLowerCase()}>`;
      return esc(p.replace(/<[^>]+>/g, ""));
    }).join("");
  }

  // Un párrafo que cruza de página lleva adentro una marca donde empieza la otra.
  function parrafoConPaginas(b) {
    let desde = 0;
    let salida = "";
    for (const [pos, pag] of b.cortes || []) {
      salida += `${formatearSuperSub(b.texto.slice(desde, pos))}<span class="hoja-corte">página ${pag}</span> `;
      desde = pos;
    }
    return salida + formatearSuperSub(String(b.texto || "").slice(desde));
  }

  const soloLetras = (t) => String(t || "").replace(/<[^>]+>/g, "").replace(/[^\p{L}\p{N}]/gu, "").toLowerCase();

  function renderHoja() {
    const doc = state.leyendo;
    if (!doc) return;
    const ctx = $("hoja-context");
    if (doc.origenTexto) {
      ctx.textContent = doc.origenTexto;
      ctx.classList.remove("oculto");
    } else {
      ctx.classList.add("oculto");
    }
    document.querySelectorAll("#seg-vista .seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.vista === state.vistaHoja);
    });
    const el = $("hoja-content");
    if (state.vistaHoja === "markdown") {
      el.classList.add("md-mode");
      el.textContent = doc.markdown || "(Sin texto.)";
      $("hoja-scroll").scrollTop = 0;
      return;
    }
    el.classList.remove("md-mode");
    if (doc.bloques && doc.bloques.length) {
      let pagActual = null;
      let primerTitulo = true;
      const aguja = soloLetras(doc.resaltarTexto).slice(0, 48);
      let hallado = false;
      const htmlPartes = [];
      for (const b of doc.bloques) {
        if (b.pagina !== pagActual) {
          pagActual = b.pagina;
          htmlPartes.push(`<div class="hoja-pag" data-pag="${pagActual}">PÁGINA ${pagActual} DE ${doc.total_paginas || pagActual}</div>`);
        }
        if (b.tipo === "image" || b.tipo === "table" || b.tipo === "chart") {
          let inner = "";
          if (b.tipo === "table" && b.pies && b.pies.length) {
            inner += b.pies.map((x) => `<figcaption>${esc(x)}</figcaption>`).join("");
          }
          if (b.img_url) {
            inner += `<img src="${b.img_url}" alt="Figura de página ${b.pagina}" loading="lazy" />`;
          } else if (b.tipo === "table" && b.table_html) {
            inner += b.table_html;
          }
          if (b.tipo !== "table" && b.pies && b.pies.length) {
            inner += b.pies.map((x) => `<figcaption>${esc(x)}</figcaption>`).join("");
          }
          if (b.notas && b.notas.length) {
            inner += b.notas.map((x) => `<figcaption>${esc(x)}</figcaption>`).join("");
          }
          if (inner) htmlPartes.push(`<figure class="blk-fig">${inner}</figure>`);
          continue;
        }
        const limpio = String(b.texto || "").replace(/<[^>]+>/g, "").replace(/\s+/g, " ").trim();
        const hit = aguja && !hallado && soloLetras(b.texto).includes(aguja);
        if (hit) hallado = true;
        const hlCls = hit ? " blk-highlight" : "";
        const idAttr = hit ? ' id="pasaje-objetivo"' : "";
        if (b.tipo === "equation") {
          htmlPartes.push(`<div class="blk-eq${hlCls}"${idAttr}>${esc(limpio)}</div>`);
        } else if (b.tipo === "ref_text") {
          htmlPartes.push(`<p class="blk-ref${hlCls}"${idAttr}>${formatearSuperSub(b.texto)}</p>`);
        } else if (b.tipo === "page_footnote") {
          htmlPartes.push(`<p class="blk-nota${hlCls}"${idAttr}>${formatearSuperSub(b.texto)}</p>`);
        } else if (b.text_level) {
          const tag = primerTitulo ? "h1" : "h2";
          primerTitulo = false;
          htmlPartes.push(`<${tag} class="${hlCls.trim()}"${idAttr}>${formatearSuperSub(b.texto)}</${tag}>`);
        } else {
          htmlPartes.push(`<p class="${hlCls.trim()}"${idAttr}>${parrafoConPaginas(b)}</p>`);
        }
      }
      el.innerHTML = htmlPartes.join("") || "<p>(Sin texto.)</p>";
    } else {
      el.textContent = doc.markdown || "(Sin texto.)";
    }

    setTimeout(() => {
      const obj = $("pasaje-objetivo") || (doc.resaltarPagina ? el.querySelector(`[data-pag="${doc.resaltarPagina}"]`) : null);
      if (obj) {
        obj.scrollIntoView({ behavior: "smooth", block: "center" });
      } else {
        $("hoja-scroll").scrollTop = 0;
      }
    }, 30);
  }

  function renderFooterConvertir() {
    const { fase, docs, cancelando, calidad, destino_corto } = state.convertir;
    const n = docs.length;
    const ok = docs.filter((d) => d.estado === "listo").length;
    const mal = docs.filter((d) => d.estado === "fallo").length;
    const pend = docs.filter((d) => d.estado === "pendiente").length;
    const rebajados = docs.filter((d) => d.estado === "listo" && d.rebajado).length;
    const lugar = destino_corto || "la carpeta que elijas";
    const calMap = { auto: "automática", maxima: "máxima", equilibrada: "equilibrada", liviana: "liviana" };
    const calTxt = hayGpu() ? (calMap[calidad] || "automática") : "liviana";

    let titulo = "";
    let detalle = "";
    let sub = "";
    let errDet = false;
    let iconoOk = false;
    let barra = false;
    let avance = 0;
    const btns = [];

    if (fase === "vacia") {
      sub = "Añade documentos para empezar.";
      btns.push({ texto: "Convertir", cls: "btn-primary", disabled: true, fn: null });
    } else if (fase === "lista") {
      titulo = `${nDocs(pend)} listo${pend === 1 ? "" : "s"} para convertir`;
      sub = hayMotor()
        ? `Se guardará${pend === 1 ? "" : "n"} en ${lugar}, en calidad ${calTxt}.`
        : "No encuentro el motor de MinerU: no se puede convertir.";
      btns.push({ texto: `Convertir ${nDocs(pend)}`, cls: "btn-primary", disabled: !hayMotor(), fn: iniciarConversion });
    } else if (fase === "convirtiendo") {
      const hechos = ok + mal;
      titulo = cancelando ? "Cancelando…" : `${hechos} de ${n} convertidos`;
      const ahora = docs.find((d) => d.estado === "trabajando");
      detalle = !cancelando && ahora ? `Ahora: ${ahora.nombre}` : "";
      barra = true;
      avance = Math.round((hechos / Math.max(1, n)) * 100);
      btns.push({ texto: "Ver registro", cls: "btn-text", disabled: false, fn: abrirModalRegistro });
      btns.push({ texto: "Cancelar", cls: "btn-secondary", disabled: cancelando, fn: () => api && api.cancelar_conversion() });
    } else if (fase === "cancelada") {
      titulo = `Cancelado. ${ok} de ${n} convertidos`;
      sub = "Los que faltan siguen en la lista.";
      btns.push({ texto: "Nueva conversión", cls: "btn-secondary", disabled: false, fn: vaciarDocs });
      btns.push({
        texto: `Continuar con ${pend === 1 ? "el que falta" : "los que faltan"}`,
        cls: "btn-primary",
        disabled: false,
        fn: iniciarConversion,
      });
    } else {
      titulo = `${ok} de ${n} convertidos`;
      if (mal) {
        detalle = mal === 1 ? "1 no se pudo convertir" : `${mal} no se pudieron convertir`;
        errDet = true;
      }
      iconoOk = !mal && !rebajados;
      if (rebajados) {
        sub = rebajados === 1 ? "1 salió en calidad liviana." : `${rebajados} salieron en calidad liviana.`;
      } else if (ok) {
        sub = `Guardado${ok === 1 ? "" : "s"} en ${lugar}.`;
      }
      btns.push({ texto: "Nueva conversión", cls: "btn-secondary", disabled: false, fn: vaciarDocs });
      if (mal) btns.push({ texto: "Reintentar", cls: "btn-secondary", disabled: false, fn: () => api && api.reintentar(null) });
      if (ok) btns.push({ texto: "Abrir carpeta", cls: "btn-primary", disabled: false, fn: () => api && api.abrir_ruta(state.convertir.destino) });
    }

    if (state.notaPie) sub = state.notaPie;

    $("footer-ic").innerHTML = iconoOk ? ICONS.ok : "";
    $("footer-ic").classList.toggle("oculto", !iconoOk);
    $("footer-title").textContent = titulo;
    $("footer-detail").textContent = detalle;
    $("footer-detail").className = `footer-detail${errDet ? " err" : ""}`;
    $("footer-sub").textContent = barra ? "" : sub;
    $("footer-sub").classList.toggle("oculto", barra || !sub);
    $("footer-progress").classList.toggle("oculto", !barra);
    $("footer-progress-fill").style.width = `${avance}%`;

    const cont = $("footer-buttons");
    cont.innerHTML = "";
    for (const b of btns) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `btn ${b.cls}`;
      btn.textContent = b.texto;
      btn.disabled = Boolean(b.disabled);
      if (b.fn) btn.onclick = b.fn;
      cont.appendChild(btn);
    }
  }

  function renderConvertir() {
    const quieta = state.convertir.fase !== "convirtiendo";
    const docs = state.convertir.docs;
    $("btn-anadir").disabled = !quieta;
    $("btn-vaciar").classList.toggle("oculto", !(docs.length && quieta));

    const hint = $("doc-col-hint");
    let pista = "";
    if (docs.some((d) => d.estado === "listo")) {
      pista = "Haz clic en un documento para leerlo.";
    } else if (quieta && docs.some((d) => d.estado === "pendiente" && d.es_pdf)) {
      pista = "Haz clic en un PDF si solo quieres algunas páginas.";
    } else if (docs.length) {
      pista = "O suelta más archivos sobre la ventana.";
    }
    hint.textContent = pista;
    hint.classList.toggle("oculto", !pista);

    $("conv-destino").textContent = state.convertir.destino_corto || "Sin elegir";
    $("conv-destino").title = state.convertir.destino || "";

    const selCal = $("conv-calidad");
    if (hayGpu()) {
      selCal.innerHTML = state.calidades.map((c) => `<option value="${esc(c.clave)}">${esc(c.nombre)}</option>`).join("");
      selCal.value = state.convertir.calidad;
      selCal.disabled = !quieta;
    } else {
      selCal.innerHTML = '<option value="liviana">Liviana (la única disponible ahora)</option>';
      selCal.value = "liviana";
      selCal.disabled = true;
    }

    renderDocList();
    renderWorkbench();
    renderFooterConvertir();
  }

  async function iniciarConversion() {
    if (!api) return;
    state.notaPie = "";
    state.leyendo = null;
    const res = await api.iniciar_conversion();
    if (res && !res.ok) {
      if (res.doc_invalido) state.selDocId = res.doc_invalido;
      if (res.nota) toast(res.nota, 3200);
      renderConvertir();
    }
  }

  async function vaciarDocs() {
    if (!api) return;
    state.selDocId = null;
    state.leyendo = null;
    state.notaPie = "";
    await api.vaciar_docs();
  }

  // ---------------- Render: 2. Biblioteca v2 ----------------
  async function consultarBiblioteca() {
    if (!api) return;
    const res = await api.biblioteca_buscar(state.bibConsulta);
    if (res && res.ok) {
      state.bibRes = res;
      if (res.resumen) state.bibResumen = res.resumen;
    }
    renderBiblioteca();
    renderBadges();
  }

  async function cargarCatalogo() {
    if (!api) return;
    const res = await api.biblioteca_listar_docs(state.catFiltro === "faltantes", state.catBusqueda);
    if (res && res.ok) {
      state.catDocs = res.docs || [];
      if (res.resumen) state.bibResumen = res.resumen;
    }
    renderBiblioteca();
    renderBadges();
  }

  function resaltarFragmento(frag, rangoPasaje, marcas, pref, suf) {
    // Divide el texto en puntos de corte para resaltar coincidencias y atenuar contexto.
    const cuts = new Set([0, frag.length, Math.max(0, rangoPasaje[0]), Math.min(frag.length, rangoPasaje[1])]);
    for (const [a, b] of marcas || []) {
      cuts.add(Math.max(0, a));
      cuts.add(Math.min(frag.length, b));
    }
    const pts = Array.from(cuts).sort((x, y) => x - y);
    let out = pref ? '<span class="passage-ctx">…</span>' : "";
    for (let i = 0; i < pts.length - 1; i++) {
      const a = pts[i];
      const b = pts[i + 1];
      if (b <= a) continue;
      const trozo = esc(frag.slice(a, b));
      const enPasaje = a >= rangoPasaje[0] && b <= rangoPasaje[1];
      const enMarca = (marcas || []).some(([ma, mb]) => a >= ma && b <= mb);
      if (enMarca) {
        out += `<mark class="hl-match">${trozo}</mark>`;
      } else if (!enPasaje) {
        out += `<span class="passage-ctx">${trozo}</span>`;
      } else {
        out += trozo;
      }
    }
    if (suf) out += '<span class="passage-ctx">…</span>';
    return out;
  }

  function renderBiblioteca() {
    document.querySelectorAll("#seg-bib-vista .seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.bvista === state.bibVista);
    });
    $("bib-buscar-bar").classList.toggle("oculto", state.bibVista !== "buscar");
    $("bib-catalogo-bar").classList.toggle("oculto", state.bibVista !== "catalogo");
    $("btn-bib-limpiar").classList.toggle("oculto", !state.bibConsulta);

    const st = $("bib-status");
    const r = state.bibResumen;
    if (state.bibError) {
      st.textContent = "No pude leer el índice. El detalle está en el registro.";
    } else if (state.bibAvance) {
      st.textContent = state.bibAvance;
    } else if (state.bibVista === "buscar" && state.bibConsulta.trim().length >= 3) {
      const { total_parrafos, total_docs, resultados } = state.bibRes;
      if (total_parrafos) {
        let s = `${total_parrafos} pasaje${total_parrafos === 1 ? "" : "s"} en ${nDocs(total_docs)}`;
        if (total_parrafos > resultados.length) s += `. Se muestran los ${resultados.length} mejores.`;
        st.textContent = s;
      } else {
        st.textContent = "Sin coincidencias para esta búsqueda.";
      }
    } else {
      const pags = (r.paginas || 0).toLocaleString("es-CO");
      const base = r.docs ? `${nDocs(r.docs)} · ${pags} páginas` : "Sin documentos indexados todavía";
      st.textContent = r.sin_datos ? `${base} · ${r.sin_datos} sin autor o año` : base;
    }

    const body = $("bib-body");
    if (state.bibVista === "catalogo") {
      renderCatalogoBody(body);
      return;
    }

    if (state.bibConsulta.trim().length < 3) {
      body.innerHTML = `
        <div class="empty-state">
          <h2>Busca una idea y copia el pasaje con su cita</h2>
          <p>Escribe una o varias palabras. Entre comillas se busca la frase exacta. Cada resultado trae el texto literal, su autor, su año y su página.</p>
          <p>Se busca en todo lo que convirtieron Destilario y Audiolector en este computador. El índice vive en local y nada sale a internet.</p>
        </div>`;
      return;
    }

    const items = state.bibRes.resultados || [];
    if (!items.length && !state.bibOcupada) {
      body.innerHTML = `
        <div class="empty-state">
          <h2>Nada coincide con «${esc(state.bibConsulta.trim())}»</h2>
          <p>Prueba con menos palabras o con el comienzo de la palabra: «migra» encuentra migrantes y migración.</p>
        </div>`;
      return;
    }

    body.innerHTML = `<div class="result-list">${items.map((e, idx) => {
      const fragHtml = resaltarFragmento(e.fragmento, e.pasaje_en_fragmento, e.marcas, e.prefijo_elipsis, e.sufijo_elipsis);
      const avisos = [];
      if (e.faltan_datos) avisos.push('<span class="tag-warn">falta autor o año</span>');
      if (e.sin_impresa) avisos.push('<span class="tag-warn">sin número impreso: revisa la página</span>');
      if (e.dudosa) avisos.push('<span class="tag-warn">puede seguir en la página siguiente: compruébala</span>');
      return `
        <article class="passage-card" data-bidx="${idx}">
          <div class="passage-doc">${esc(e.titulo)}</div>
          <div class="passage-text">${fragHtml}</div>
          <div class="passage-cita-row">
            <span class="passage-cita">${esc(e.cita)}</span>
            ${avisos.join("")}
          </div>
          <div class="card-link-row">
            <button class="link-action strong" data-bac="copiar" data-bidx="${idx}" type="button">Copiar con cita</button>
            <button class="link-action" data-bac="ver" data-bidx="${idx}" type="button">Ver en el documento</button>
            <button class="link-action" data-bac="meta" data-bidx="${idx}" type="button">${e.faltan_datos ? "Completar autor y año" : "Corregir autor y año"}</button>
          </div>
        </article>`;
    }).join("")}</div>`;
  }

  function renderCatalogoBody(body) {
    document.querySelectorAll("#seg-cat-filtro .seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.cfiltro === state.catFiltro);
    });
    if (!state.catDocs.length) {
      body.innerHTML = `
        <div class="empty-state">
          <h2>${state.catFiltro === "faltantes" ? "Todos los documentos tienen autor y año" : "No hay documentos que mostrar"}</h2>
          <p>${state.catFiltro === "faltantes" ? "Tu Biblioteca está lista para citar y verificar sin huecos." : "Convierte un documento o añade una carpeta ya convertida desde el botón Carpetas."}</p>
        </div>`;
      return;
    }

    body.innerHTML = `<div class="catalog-card">${state.catDocs.map((d, idx) => {
      const estadoBadge = d.completo
        ? `<span class="tag-ok">${esc(d.autores)} (${esc(d.anio)})</span>`
        : '<span class="tag-warn">Falta autor o año</span>';
      const manualTag = d.es_manual ? '<span class="tag-muted">Editado a mano</span>' : "";
      return `
        <div class="catalog-row">
          <div class="catalog-info">
            <div class="catalog-title">${esc(d.titulo)}</div>
            <div class="catalog-meta">
              ${estadoBadge}
              ${manualTag}
              <span>${d.paginas} pág${d.paginas === 1 ? "" : "s"}.</span>
            </div>
          </div>
          <div class="catalog-actions">
            <button class="btn btn-secondary btn-xs" data-cac="meta" data-cidx="${idx}" type="button">${d.completo ? "Editar" : "Completar"}</button>
            <button class="btn btn-text btn-xs" data-cac="ver" data-cidx="${idx}" type="button">Leer</button>
            <button class="btn btn-text btn-xs" data-cac="carpeta" data-cidx="${idx}" type="button">Carpeta</button>
          </div>
        </div>`;
    }).join("")}</div>`;
  }

  // ---------------- Render: 3. Verificar v2 ----------------
  function marcarTramos(texto, tramos) {
    if (!tramos || !tramos.length) return esc(texto);
    let out = "";
    let pos = 0;
    for (const [a, b] of tramos) {
      if (a > pos) out += esc(texto.slice(pos, a));
      out += `<span class="diff-mark">${esc(texto.slice(a, b))}</span>`;
      pos = b;
    }
    if (pos < texto.length) out += esc(texto.slice(pos));
    return out;
  }

  function renderVerificar() {
    const v = state.ver;
    const hayRes = Boolean(v.res && v.res.textuales);
    $("btn-ver-elegir").disabled = v.ocupada;
    $("btn-ver-revisar").classList.toggle("oculto", !v.ruta || v.ocupada);
    $("btn-ver-copiar-inf").classList.toggle("oculto", !hayRes || v.ocupada);
    $("btn-ver-guardar-inf").classList.toggle("oculto", !hayRes || v.ocupada);
    $("ver-meta-bar").classList.toggle("oculto", !v.ruta);
    $("ver-file-name").textContent = v.nombre || "";

    document.querySelectorAll("#seg-ver-filtro .seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.vfiltro === state.verFiltro);
    });

    const st = $("ver-status");
    if (v.avance) {
      st.textContent = v.avance;
    } else if (v.error) {
      st.textContent = "No se pudo revisar el documento.";
    } else if (v.res) {
      const r = v.res.resumen;
      if (!r.total) {
        st.textContent = "No encontré citas textuales con su cita en este escrito.";
      } else {
        let s = `${r.total} cita${r.total === 1 ? "" : "s"} textual${r.total === 1 ? "" : "es"}: ${r.bien} coincide${r.bien === 1 ? "" : "n"}`;
        if (r.mal) s += `, ${r.mal} no coincide${r.mal === 1 ? "" : "n"}`;
        if (r.ojo) s += `, ${r.ojo} por completar o comprobar`;
        if (r.nada) s += `, ${r.nada} sin obra con que comparar.`;
        else s += ".";
        st.textContent = s;
      }
    } else {
      st.textContent = "Comprueba las citas textuales de un escrito contra tu Biblioteca.";
    }

    const body = $("ver-body");
    if (v.error) {
      body.innerHTML = `<div class="empty-state"><h2>No se pudo revisar</h2><p>${esc(v.error)}</p></div>`;
      return;
    }
    if (v.ocupada) {
      body.innerHTML = `<div class="empty-state"><h2>Revisando el escrito…</h2><p>${esc(v.avance)}</p></div>`;
      return;
    }
    if (!v.res) {
      body.innerHTML = `
        <div class="dropzone" id="dropzone-verificar">
          <div class="dropzone-ic">${ICONS.verificar}</div>
          <h2 class="display-title">Comprueba las citas de un escrito</h2>
          <p class="muted-lead">Elige o suelta aquí un Word (.docx), PDF, .md o .txt. Cada texto entre comillas se compara con la obra citada: palabras exactas, autor, año y página.</p>
          <div class="dropzone-actions">
            <button class="btn btn-primary" id="btn-ver-drop-elegir" type="button">Elegir documento</button>
          </div>
          <p class="privacy-note">Solo se compara con tu Biblioteca local. El escrito no se guarda ni sale a internet.</p>
        </div>`;
      $("btn-ver-drop-elegir").onclick = () => conGuard(() => api && api.verificar_elegir());
      return;
    }

    let lista = v.res.textuales || [];
    if (state.verFiltro === "corregir") {
      lista = lista.filter((r) => r.grupo === "mal" || r.grupo === "ojo");
    }
    const aparte = lista.filter((r) => r.estado === "comillas");
    const principales = lista.filter((r) => r.estado !== "comillas");

    let html = "";
    if (!principales.length && state.verFiltro === "corregir") {
      html += '<div class="empty-state"><h2>Nada por corregir</h2><p>Todas las citas comparables coinciden con tus fuentes.</p></div>';
    } else {
      html += `<div class="result-list">${principales.map((r, idx) => {
        const citaHtml = r.cita ? ` <span class="passage-ctx">${esc(r.cita)}</span>` : "";
        const libroHtml = r.estado === "texto" && r.libro
          ? `<div class="ver-book-box">“${marcarTramos(r.libro, r.distinto_obra)}”</div>`
          : "";
        const acciones = [];
        if (r.fila) {
          acciones.push(`<button class="link-action" data-vac="ver" data-vidx="${idx}" type="button">Ver en el documento</button>`);
        }
        if (r.corregida) {
          const rot = r.cita ? "Copiar con la cita corregida" : "Copiar con su cita";
          acciones.push(`<button class="link-action strong" data-vac="copiar" data-vidx="${idx}" type="button">${rot}</button>`);
        }
        if (r.fila && r.puede_completar) {
          acciones.push(`<button class="link-action strong" data-vac="meta" data-vidx="${idx}" type="button">Completar autor y año</button>`);
        }
        return `
          <article class="ver-card g-${esc(r.grupo)}">
            <div class="ver-badge">${esc(r.rotulo)}</div>
            <div class="passage-text">“${marcarTramos(r.texto, r.distinto)}”${citaHtml}</div>
            ${r.nota ? `<div class="ver-note">${esc(r.nota)}</div>` : ""}
            ${libroHtml}
            ${acciones.length ? `<div class="card-link-row">${acciones.join("")}</div>` : ""}
          </article>`;
      }).join("")}</div>`;
    }

    if (aparte.length) {
      html += `
        <div class="ver-extra-sec">
          <h3>Entre comillas y sin cita (${aparte.length})</h3>
          <div class="ver-extra-list">
            <div class="page-sub" style="margin:0 0 4px 0">No están en tu Biblioteca. Si alguno es de otra persona, le falta la cita.</div>
            ${aparte.map((r) => `<div>“${esc(r.texto.length > 130 ? r.texto.slice(0, 128) + "…" : r.texto)}”</div>`).join("")}
          </div>
        </div>`;
    }

    const par = v.res.parafrasis || [];
    if (par.length && state.verFiltro === "todas") {
      html += `
        <div class="ver-extra-sec">
          <h3>Obras citadas sin comillas (${par.length})</h3>
          <div class="ver-extra-list">
            <div class="page-sub" style="margin:0 0 4px 0">Son paráfrasis o menciones: aquí no se comprueba si son fieles.</div>
            ${par.map((p) => {
              const tag = p.esta
                ? '<span class="tag-ok">está en tu Biblioteca</span>'
                : p.quiza
                  ? '<span class="tag-warn">puede estar sin autor o año</span>'
                  : '<span class="tag-muted">no está en tu Biblioteca</span>';
              return `<div><strong>${esc(p.quien)}, ${esc(p.anio)}</strong> ${tag}</div>`;
            }).join("")}
          </div>
        </div>`;
    }

    body.innerHTML = html;
    body._principales = principales;
  }

  // ---------------- Render: 4. Historial ----------------
  async function cargarHistorial() {
    if (!api) return;
    const res = await api.historial_listar(state.histFiltro);
    if (res && res.ok) {
      state.histDatos = res;
      renderHistorial();
      renderBadges();
    }
  }

  function renderHistorial() {
    const body = $("hist-body");
    const h = state.histDatos;
    if (!h.total) {
      body.innerHTML = `
        <div class="empty-state">
          <h2>Todavía no hay nada en el historial</h2>
          <p>Cada documento que destiles quedará aquí con su título, para volver a leerlo, copiarlo o abrir su carpeta.</p>
          ${h.destino_corto ? `<button class="btn btn-secondary btn-sm" id="btn-hist-scan" type="button">Buscar conversiones anteriores en ${esc(h.destino_corto)}</button>` : ""}
        </div>`;
      const scan = $("btn-hist-scan");
      if (scan) scan.onclick = escanearHistorial;
      return;
    }
    if (!h.grupos.length) {
      body.innerHTML = `<div class="empty-state"><h2>Sin coincidencias</h2><p>Nada coincide con «${esc(state.histFiltro.trim())}».</p></div>`;
      return;
    }

    let html = h.grupos.map((g) => `
      <div class="hist-group">
        <div class="hist-group-label">${esc(g.grupo)}</div>
        <div class="hist-card">
          ${g.items.map((it) => `
            <div class="hist-row ${it.existe ? "" : "missing"}" data-hcarp="${esc(it.carpeta)}" data-hmd="${esc(it.md)}" data-hexiste="${it.existe ? "1" : "0"}">
              <div class="hist-main">
                <div class="hist-title">${esc(it.titulo)}</div>
                <div class="hist-sub">${it.existe ? esc(it.origen) : "Ya no está en su carpeta: se movió o se borró · " + esc(it.origen)}</div>
              </div>
              <div class="hist-right">
                ${it.meta ? `<span class="hist-meta">${esc(it.meta)}</span>` : ""}
                ${it.existe
                  ? `<button class="link-action strong" data-hac="abrir" type="button">Abrir</button>
                     <button class="link-action" data-hac="copiar" type="button">Copiar texto</button>
                     <button class="link-action" data-hac="carpeta" type="button">Carpeta</button>`
                  : `<button class="link-action" data-hac="quitar" type="button">Quitar</button>`}
              </div>
            </div>`).join("")}
        </div>
      </div>`).join("");

    if (h.resto > 0) {
      html += `<p class="page-sub">Y ${h.resto} más. Usa la búsqueda para encontrarlos.</p>`;
    }
    html += `
      <div class="hist-footer-links">
        ${h.destino_corto ? `<button class="link-action" id="btn-hist-scan-2" type="button">Buscar conversiones anteriores en ${esc(h.destino_corto)}</button>` : ""}
        <button class="link-action" id="btn-hist-vaciar" type="button">Vaciar el historial</button>
      </div>`;

    body.innerHTML = html;
    const scan2 = $("btn-hist-scan-2");
    if (scan2) scan2.onclick = escanearHistorial;
    const vac = $("btn-hist-vaciar");
    if (vac) {
      vac.onclick = () => abrirConfirmacion(
        "¿Vaciar el historial?",
        "Los documentos convertidos no se borran: siguen intactos en sus carpetas.",
        async () => {
          await api.historial_vaciar();
          cargarHistorial();
          toast("Historial vaciado.");
        }
      );
    }
  }

  async function escanearHistorial() {
    if (!api) return;
    const res = await api.historial_buscar_anteriores();
    if (res && res.nota) toast(res.nota, 3200);
    cargarHistorial();
  }

  // ---------------- Render: 5. Ajustes ----------------
  function renderAjustes() {
    const cfg = state.cfg;
    const calWrap = $("aj-calidades");
    calWrap.innerHTML = state.calidades.map((c) => `
      <label class="radio-row">
        <input type="radio" name="aj-calidad" value="${esc(c.clave)}" ${cfg.calidad === c.clave ? "checked" : ""} />
        <span><strong>${esc(c.nombre)}</strong><small>${esc(c.detalle)}</small></span>
      </label>`).join("");

    $("aj-destino").textContent = state.convertir.destino_corto || "Sin elegir";
    $("aj-abrir").checked = Boolean(cfg.abrir);
    $("aj-figuras").checked = Boolean(cfg.figuras);
    $("aj-pulir").checked = Boolean(cfg.pulir);
    $("aj-zotero").checked = Boolean(cfg.zotero);
    $("aj-zotero-desc").textContent = state.zotero.texto || "";
    $("aj-doi-internet").checked = Boolean(cfg.doi_internet);

    const utilesSet = new Set(state.salidas.filter((s) => s.es_util).map((s) => s.clave));
    const actuales = new Set(cfg.guardar || []);
    const esSoloUtiles = actuales.size === utilesSet.size && [...utilesSet].every((k) => actuales.has(k));
    $("aj-utiles").checked = esSoloUtiles;
    const note = $("aj-salidas-custom");
    if (!esSoloUtiles) {
      note.textContent = actuales.size === state.salidas.length
        ? "Ahora se guardan todos los archivos."
        : `Selección propia: ${actuales.size} de ${state.salidas.length} archivos.`;
      note.classList.remove("oculto");
    } else {
      note.classList.add("oculto");
    }

    $("btn-aj-detalle").textContent = state.detalleSalidas
      ? "Ocultar la lista"
      : "Ver y elegir archivo por archivo";
    const det = $("aj-salidas-detalle");
    det.classList.toggle("oculto", !state.detalleSalidas);
    if (state.detalleSalidas) {
      const renderGrupo = (titulo, esUtil) => {
        const items = state.salidas.filter((s) => s.es_util === esUtil);
        return `<div class="salidas-group-lbl">${titulo}</div>` + items.map((s) => `
          <label class="toggle-row">
            <input type="checkbox" data-salida="${esc(s.clave)}" ${actuales.has(s.clave) ? "checked" : ""} ${s.fijo ? "disabled" : ""} />
            <span><strong>${esc(s.nombre)}</strong><small>${esc(s.detalle)}${s.fijo ? " Se guarda siempre." : ""}</small></span>
          </label>`).join("");
      };
      det.innerHTML = renderGrupo("Lo útil", true) + renderGrupo("Archivos técnicos", false);
    }

    document.querySelectorAll("#seg-tema .seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.tema === (cfg.tema || "sistema"));
    });

    if (state.app) {
      $("aj-ubicacion").textContent = state.app.ubicacion || "";
      $("aj-autor").textContent = state.app.autor || "";
      $("aj-filiacion").textContent = state.app.filiacion || "";
      $("aj-licencia").textContent = `Licencia ${state.app.licencia || "Apache 2.0"} · Código abierto`;
      $("aj-cita-apa").textContent = state.app.cita_apa || "";
      $("aj-credito-motor").textContent = state.app.credito_motor || "";
    }
    renderMotor();
    renderMcp();
  }

  // Usar con un programa de IA (MCP): instalar el componente y conectar cada programa
  const mcp = { datos: null, ocupado: "", mensaje: "", ok: true };

  function renderMcp() {
    const caja = $("aj-mcp");
    if (!caja) return;
    const d = mcp.datos;
    const quieto = mcp.ocupado ? " disabled" : "";
    const boton = (accion, programa, texto, primario) =>
      `<button class="btn ${primario ? "btn-primary" : "btn-secondary"} btn-sm" type="button" data-mcp="${accion}" data-prog="${programa}"${quieto}>${texto}</button>`;
    const ESTADOS = {
      no: ["Sin conectar", "gris"],
      si: ["Conectado", "ok"],
      otra: ["Conectado a otra copia de la app", "ojo"],
      error: ["Su configuración tiene un error", "ojo"],
    };
    const filas = !d ? "" : d.programas.map((p) => {
      let [texto, tono] = p.detectado ? ESTADOS[p.estado] : ["No lo encontré en este equipo", "gris"];
      let botones = "";
      if (p.a_mano && d.listo && p.estado !== "si") {
        texto = "Su configuración tiene comentarios que se perderían: pega esta entrada a mano.";
        botones = boton("copiar", p.clave, "Copiar entrada");
      } else if (p.estado === "otra") botones = boton("conectar", p.clave, "Actualizar") + boton("desconectar", p.clave, "Desconectar");
      else if (p.estado === "si") botones = boton("desconectar", p.clave, "Desconectar");
      else if (p.estado === "no" && p.detectado && d.listo) botones = boton("conectar", p.clave, "Conectar");
      return `<div class="mcp-fila"><div><strong>${esc(p.nombre)}</strong><small class="mcp-${tono}">${texto}</small></div><div class="mcp-botones">${botones}</div></div>`;
    }).join("");
    const componente = !d ? "Comprobando..."
      : d.incluido ? (d.listo ? "Incluido en la app" : "Esta versión no lo trae")
      : d.listo ? "Instalado" : "Sin instalar. Se descarga una sola vez de internet y queda en su propia carpeta.";
    const avance = {
      instalar: "Instalando. Puede tardar un par de minutos; no cierres la app.",
      probar: "Probando...", conectar: "Conectando...", desconectar: "Desconectando...",
    }[mcp.ocupado];
    caja.innerHTML = `
      <div class="card-sec">
        <p class="mcp-texto">Claude Code, Antigravity, OpenCode y otros programas compatibles con MCP pueden buscar en tu Biblioteca, leer páginas y verificar citas. Por ejemplo: «Busca en mi Biblioteca qué dice Skinner sobre el tacto, con página». Solo leen: no cambian ni borran tus documentos.</p>
        <p class="mcp-aviso"><strong>Privacidad:</strong> el servidor corre en este computador, pero lo que consultes (pasajes, títulos e informes) le llega a la empresa de la IA que uses. No lo conectes si trabajas con documentos sensibles.</p>
      </div>
      <div class="card-sec mcp-borde">
        <div class="mcp-fila"><div><strong>Componente</strong><small class="mcp-${d && d.listo ? "ok" : "gris"}">${componente}</small></div>
          <div class="mcp-botones">${!d ? "" : d.listo ? boton("probar", "", "Probar") : d.incluido ? "" : boton("instalar", "", "Instalar", true)}</div></div>
        ${filas}
        ${d && d.listo ? `<div class="mcp-fila"><div><strong>Otro programa</strong><small class="mcp-gris">Pega la configuración donde ese programa pida sus servidores MCP.</small></div><div class="mcp-botones">${boton("copiar", "", "Copiar configuración")}</div></div>` : ""}
        <p class="mcp-mensaje ${mcp.ok ? "" : "mcp-mal"}" role="status">${esc(avance || mcp.mensaje)}</p>
      </div>`;
    caja.querySelectorAll("[data-mcp]").forEach((b) => {
      b.onclick = () => hacerMcp(b.dataset.mcp, b.dataset.prog);
    });
  }

  async function cargarMcp() {
    if (!api || mcp.ocupado) return;
    try { mcp.datos = await api.mcp_estado(); } catch (_) { return; }
    renderMcp();
  }

  async function hacerMcp(accion, programa) {
    if (!api || mcp.ocupado) return;
    if (accion === "copiar") {
      const r = await api.mcp_copiar(programa);
      if (r && !r.ok) await copiarAlPortapapeles(r.texto);
      mcp.ok = true;
      mcp.mensaje = "Configuración copiada.";
      renderMcp();
      return;
    }
    mcp.ocupado = accion;
    renderMcp();
    try {
      const r = await api.mcp_hacer(accion, programa);
      mcp.datos = r.estado;
      mcp.ok = r.ok;
      mcp.mensaje = r.mensaje;
    } catch (_) {
      mcp.ok = false;
      mcp.mensaje = "No se pudo. Intenta de nuevo.";
    }
    mcp.ocupado = "";
    renderMcp();
  }

  // ---------------- Modales ----------------
  function abrirModalMeta(ctx) {
    state.metaContexto = ctx;
    $("meta-doc-titulo").textContent = ctx.titulo || "";
    $("meta-autores").value = ctx.autores || "";
    $("meta-anio").value = ctx.anio || "";
    const tieneSig = Boolean(ctx.siguienteLista && ctx.siguienteLista.length > 0);
    $("btn-meta-siguiente").classList.toggle("oculto", !tieneSig);
    $("modal-meta").classList.remove("oculto");
    setTimeout(() => $("meta-autores").focus(), 20);
  }

  function cerrarModalMeta() {
    $("modal-meta").classList.add("oculto");
    state.metaContexto = null;
  }

  async function guardarModalMeta(irAlSiguiente = false) {
    const ctx = state.metaContexto;
    if (!ctx || !api) return;
    const autores = $("meta-autores").value.trim();
    const anio = $("meta-anio").value.trim();
    const res = await api.biblioteca_completar(ctx.clave_json, autores, anio);
    if (!res || !res.ok) {
      toast(res?.error || "No se pudo guardar.", 3000);
      return;
    }
    if (res.resumen) state.bibResumen = res.resumen;
    renderBadges();

    if (irAlSiguiente && ctx.siguienteLista && ctx.siguienteLista.length) {
      const sig = ctx.siguienteLista[0];
      const resto = ctx.siguienteLista.slice(1);
      await cargarCatalogo();
      abrirModalMeta({
        clave_json: sig.json,
        titulo: sig.titulo,
        autores: sig.autores,
        anio: sig.anio,
        origen: "catalogo",
        siguienteLista: resto,
      });
      toast("Guardado. Siguiente documento.");
      return;
    }

    const origen = ctx.origen;
    cerrarModalMeta();
    toast("Autor y año guardados.");
    if (origen === "biblioteca") {
      consultarBiblioteca();
    } else if (origen === "catalogo") {
      cargarCatalogo();
    } else if (origen === "verificar") {
      api.verificar_revisar_de_nuevo();
    }
  }

  async function abrirModalCarpetas() {
    if (!api) return;
    const lista = await api.biblioteca_carpetas();
    renderListaCarpetas(lista || []);
    $("modal-carpetas").classList.remove("oculto");
  }

  function renderListaCarpetas(lista) {
    const el = $("carpetas-lista");
    if (!lista.length) {
      el.innerHTML = '<p class="page-sub">Todavía no hay carpetas configuradas.</p>';
      return;
    }
    el.innerHTML = lista.map((c) => `
      <div class="folder-item">
        <div class="folder-item-main">
          <div class="folder-item-path">${esc(c.ruta)}</div>
          <div class="folder-item-orig">${esc(c.origen)}${c.existe ? "" : " · no encontrada"}</div>
        </div>
        ${c.extra ? `<button class="btn btn-text btn-xs" data-qcarp="${esc(c.ruta)}" type="button">Quitar</button>` : '<span class="tag-muted">Automática</span>'}
      </div>`).join("");
  }

  async function abrirModalRegistro() {
    $("modal-registro").classList.remove("oculto");
    await cargarRegistro();
  }

  async function cargarRegistro() {
    if (!api) return;
    const lineas = await api.obtener_registro();
    const box = $("reg-contenido");
    if (!lineas || !lineas.length) {
      box.textContent = "Todavía no hay nada en el registro.";
      return;
    }
    box.innerHTML = lineas.map((l) => {
      const cls = l.nivel ? ` class="log-${esc(l.nivel)}"` : "";
      return `<div${cls}>${esc(l.texto)}</div>`;
    }).join("");
    box.scrollTop = box.scrollHeight;
  }

  function abrirConfirmacion(titulo, texto, onSi) {
    $("modal-conf-title").textContent = titulo;
    $("modal-conf-texto").textContent = texto;
    state.confirmCallback = onSi;
    $("modal-confirmar").classList.remove("oculto");
  }

  function cerrarConfirmacion() {
    $("modal-confirmar").classList.add("oculto");
    state.confirmCallback = null;
  }

  // ---------------- Vínculo de eventos ----------------
  function bindEvents() {
    // Iconos estáticos
    $("brand-mark").innerHTML = ICONS.brand;
    $("btn-sidebar-toggle").innerHTML = ICONS.panel;
    $("nav-ic-convertir").innerHTML = ICONS.convertir;
    $("nav-ic-biblioteca").innerHTML = ICONS.biblioteca;
    $("nav-ic-verificar").innerHTML = ICONS.verificar;
    $("nav-ic-historial").innerHTML = ICONS.historial;
    $("nav-ic-ajustes").innerHTML = ICONS.ajustes;
    $("ic-drop-convertir").innerHTML = ICONS.subir;
    $("ic-bib-lupa").innerHTML = ICONS.lupa;
    $("ic-cat-lupa").innerHTML = ICONS.lupa;
    $("ic-hist-lupa").innerHTML = ICONS.lupa;
    $("motor-banner-ic").innerHTML = ICONS.aviso;

    // Bloquear navegación/ventanas accidentales dentro de WebView2
    document.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && ["n", "t", "r"].includes(e.key.toLowerCase())) {
        e.preventDefault();
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "f") {
        e.preventDefault();
        if (state.tab === "biblioteca") {
          (state.bibVista === "catalogo" ? $("cat-search-input") : $("bib-search-input"))?.focus();
        } else {
          irA("historial");
          setTimeout(() => $("hist-search-input")?.focus(), 40);
        }
      }
      if (e.key === "Escape") {
        if (!$("modal-meta").classList.contains("oculto")) cerrarModalMeta();
        else if (!$("modal-carpetas").classList.contains("oculto")) $("modal-carpetas").classList.add("oculto");
        else if (!$("modal-registro").classList.contains("oculto")) $("modal-registro").classList.add("oculto");
        else if (!$("modal-confirmar").classList.contains("oculto")) cerrarConfirmacion();
      }
    });

    // Drag & drop visual feedback (el drop real llega por pywebviewFullPath)
    window.addEventListener("dragover", (e) => {
      e.preventDefault();
      $("dropzone-convertir")?.classList.add("drag-over");
      $("dropzone-verificar")?.classList.add("drag-over");
    });
    window.addEventListener("dragleave", (e) => {
      if (!e.relatedTarget) {
        $("dropzone-convertir")?.classList.remove("drag-over");
        $("dropzone-verificar")?.classList.remove("drag-over");
      }
    });
    window.addEventListener("drop", (e) => {
      e.preventDefault();
      $("dropzone-convertir")?.classList.remove("drag-over");
      $("dropzone-verificar")?.classList.remove("drag-over");
    });

    // Sidebar toggle
    $("btn-sidebar-toggle").onclick = () => {
      const sb = $("sidebar");
      document.documentElement.classList.remove("sb-collapsed-init");
      const plegada = sb.classList.toggle("collapsed");
      rotularPlegado(plegada);
      try { localStorage.setItem("destilario_sidebar_plegada", plegada ? "1" : "0"); } catch (_) {}
    };

    // Navegación pestañas
    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.onclick = () => irA(btn.dataset.tab);
    });
    $("btn-motor-banner-ver").onclick = () => irA("ajustes");

    // Convertir: acciones
    $("btn-elegir-archivos").onclick = () => conGuard(() => api && api.elegir_archivos());
    $("btn-anadir").onclick = () => conGuard(() => api && api.elegir_archivos());
    $("btn-elegir-carpeta").onclick = () => conGuard(() => api && api.elegir_carpeta());
    $("btn-vaciar").onclick = vaciarDocs;
    $("btn-conv-destino").onclick = () => conGuard(async () => {
      if (!api) return;
      const r = await api.elegir_destino();
      if (r && r.destino) {
        state.cfg.destino = r.destino;
        renderAjustes();
      }
    });
    $("conv-calidad").onchange = (e) => api && api.cambiar_calidad_sesion(e.target.value);

    // Convertir: lista de docs
    $("doc-list").onclick = async (e) => {
      const rm = e.target.closest("[data-rm]");
      if (rm) {
        e.stopPropagation();
        const id = Number(rm.dataset.rm);
        if (state.selDocId === id) state.selDocId = null;
        await api.quitar_doc(id);
        return;
      }
      const row = e.target.closest("[data-doc-id]");
      if (!row) return;
      const id = Number(row.dataset.docId);
      state.selDocId = id;
      state.leyendo = null;
      const d = state.convertir.docs.find((x) => x.id === id);
      if (d && d.estado === "pendiente" && d.es_pdf && d.n_paginas === null && api) {
        await api.contar_paginas_doc(id);
      }
      renderConvertir();
    };

    // Convertir: rango de páginas
    const actualizarRango = () => {
      if (!api || !state.selDocId) return;
      const modo = $("rango-tramo").checked ? "tramo" : "todas";
      api.fijar_rango(state.selDocId, modo, $("rango-desde").value, $("rango-hasta").value);
    };
    $("rango-todas").onchange = actualizarRango;
    $("rango-tramo").onchange = () => {
      actualizarRango();
      $("rango-desde").focus();
    };
    $("rango-desde").oninput = () => { $("rango-tramo").checked = true; actualizarRango(); };
    $("rango-hasta").oninput = () => { $("rango-tramo").checked = true; actualizarRango(); };

    // Hoja de lectura
    $("seg-vista").onclick = (e) => {
      const btn = e.target.closest("[data-vista]");
      if (!btn) return;
      state.vistaHoja = btn.dataset.vista;
      renderHoja();
    };
    $("btn-hoja-copiar").onclick = async () => {
      if (!state.leyendo) return;
      await copiarAlPortapapeles(state.leyendo.markdown || "");
      toast("Texto copiado al portapapeles.");
    };
    $("btn-hoja-carpeta").onclick = () => {
      if (api && state.leyendo && state.leyendo.carpeta) api.abrir_ruta(state.leyendo.carpeta);
    };

    // Biblioteca v2
    $("seg-bib-vista").onclick = (e) => {
      const btn = e.target.closest("[data-bvista]");
      if (!btn) return;
      state.bibVista = btn.dataset.bvista;
      if (state.bibVista === "catalogo") cargarCatalogo();
      else renderBiblioteca();
    };
    $("bib-search-input").oninput = (e) => {
      state.bibConsulta = e.target.value;
      clearTimeout(bibDebounce);
      bibDebounce = setTimeout(consultarBiblioteca, 160);
    };
    $("btn-bib-limpiar").onclick = () => {
      state.bibConsulta = "";
      $("bib-search-input").value = "";
      consultarBiblioteca();
      $("bib-search-input").focus();
    };
    $("cat-search-input").oninput = (e) => {
      state.catBusqueda = e.target.value;
      clearTimeout(bibDebounce);
      bibDebounce = setTimeout(cargarCatalogo, 140);
    };
    $("seg-cat-filtro").onclick = (e) => {
      const btn = e.target.closest("[data-cfiltro]");
      if (!btn) return;
      state.catFiltro = btn.dataset.cfiltro;
      cargarCatalogo();
    };
    $("btn-bib-actualizar").onclick = () => api && api.biblioteca_actualizar(true);
    $("btn-bib-carpetas").onclick = abrirModalCarpetas;

    $("bib-body").onclick = async (e) => {
      const bBtn = e.target.closest("[data-bac]");
      if (bBtn) {
        const item = (state.bibRes.resultados || [])[Number(bBtn.dataset.bidx)];
        if (!item) return;
        const ac = bBtn.dataset.bac;
        if (ac === "copiar") {
          await copiarAlPortapapeles(item.con_cita);
          toast(item.faltan_datos ? "Copiado, pero a la cita le falta el autor o el año." : `Copiado con su cita: ${item.cita}`);
        } else if (ac === "ver") {
          await abrirHojaDeDoc(
            { carpeta: item.carpeta, md: item.md },
            { origenTexto: `Abierto desde la Biblioteca: ${item.cita}`, resaltarTexto: item.pasaje, resaltarPagina: item.pagina }
          );
          irA("convertir");
        } else if (ac === "meta") {
          abrirModalMeta({ clave_json: item.json, titulo: item.titulo, autores: item.autores, anio: item.anio, origen: "biblioteca" });
        }
        return;
      }
      const cBtn = e.target.closest("[data-cac]");
      if (cBtn) {
        const idx = Number(cBtn.dataset.cidx);
        const doc = state.catDocs[idx];
        if (!doc) return;
        const ac = cBtn.dataset.cac;
        if (ac === "meta") {
          const faltantesResto = state.catDocs.slice(idx + 1).filter((x) => !x.completo);
          abrirModalMeta({
            clave_json: doc.json,
            titulo: doc.titulo,
            autores: doc.autores,
            anio: doc.anio,
            origen: "catalogo",
            siguienteLista: faltantesResto,
          });
        } else if (ac === "ver") {
          await abrirHojaDeDoc({ carpeta: doc.carpeta, md: doc.md }, { origenTexto: "Abierto desde el catálogo" });
          irA("convertir");
        } else if (ac === "carpeta") {
          api && api.abrir_ruta(doc.carpeta);
        }
      }
    };

    // Verificar v2
    $("btn-ver-elegir").onclick = () => conGuard(() => api && api.verificar_elegir());
    $("btn-ver-revisar").onclick = () => api && api.verificar_revisar_de_nuevo();
    $("btn-ver-copiar-inf").onclick = async () => {
      if (!api) return;
      const r = await api.verificar_copiar_informe();
      if (r && r.ok) {
        if (!r.copiado_win && r.markdown) await copiarAlPortapapeles(r.markdown);
        toast("Informe copiado al portapapeles.");
      }
    };
    $("btn-ver-guardar-inf").onclick = () => conGuard(async () => {
      if (!api) return;
      const r = await api.verificar_guardar_informe();
      if (r && r.guardado) toast("Informe guardado en Markdown.");
      else if (r && r.error) toast(r.error, 3200);
    });
    $("seg-ver-filtro").onclick = (e) => {
      const btn = e.target.closest("[data-vfiltro]");
      if (!btn) return;
      state.verFiltro = btn.dataset.vfiltro;
      renderVerificar();
    };
    $("ver-body").onclick = async (e) => {
      const btn = e.target.closest("[data-vac]");
      if (!btn) return;
      const lista = $("ver-body")._principales || [];
      const item = lista[Number(btn.dataset.vidx)];
      if (!item) return;
      const ac = btn.dataset.vac;
      if (ac === "ver" && item.fila) {
        await abrirHojaDeDoc(
          { carpeta: item.fila.carpeta, md: item.fila.md },
          { origenTexto: `Abierto desde Verificar: ${item.fila.cita}`, resaltarTexto: item.fila.texto, resaltarPagina: item.fila.pagina }
        );
        irA("convertir");
      } else if (ac === "copiar" && item.corregida) {
        await copiarAlPortapapeles(item.corregida);
        toast(`Copiado con su cita: ${item.fila?.cita || ""}`);
      } else if (ac === "meta" && item.fila) {
        abrirModalMeta({
          clave_json: item.fila.json,
          titulo: item.fila.titulo,
          autores: item.fila.autores,
          anio: item.fila.anio,
          origen: "verificar",
        });
      }
    };

    // Historial
    $("hist-search-input").oninput = (e) => {
      state.histFiltro = e.target.value;
      cargarHistorial();
    };
    $("hist-body").onclick = async (e) => {
      const row = e.target.closest(".hist-row");
      if (!row) return;
      const carp = row.dataset.hcarp;
      const md = row.dataset.hmd;
      const existe = row.dataset.hexiste === "1";
      const btn = e.target.closest("[data-hac]");
      const ac = btn ? btn.dataset.hac : (existe ? "abrir" : "");
      if (ac === "abrir" && existe) {
        await abrirHojaDeDoc({ carpeta: carp, md }, { origenTexto: "Abierto desde el Historial" });
        irA("convertir");
      } else if (ac === "copiar" && existe) {
        const r = await api.copiar_md_archivo(md);
        if (r && r.ok) toast("Texto Markdown copiado.");
      } else if (ac === "carpeta" && existe) {
        api && api.abrir_ruta(carp);
      } else if (ac === "quitar") {
        await api.historial_quitar(carp);
        cargarHistorial();
      }
    };

    // Ajustes
    const guardarAjuste = async (parche) => {
      if (!api) return;
      const r = await api.ajustes_guardar(parche);
      if (r && r.ok) {
        state.cfg = r.cfg;
        if (r.tema_efectivo) aplicarTema(r.tema_efectivo);
        renderAjustes();
      }
    };
    $("aj-calidades").onchange = (e) => {
      if (e.target.name === "aj-calidad") guardarAjuste({ calidad: e.target.value });
    };
    $("btn-aj-destino").onclick = () => conGuard(async () => {
      if (!api) return;
      const r = await api.elegir_destino();
      if (r && r.destino) {
        state.cfg.destino = r.destino;
        state.convertir.destino = r.destino;
        state.convertir.destino_corto = r.destino_corto || r.destino;
        renderAjustes();
        renderConvertir();
      }
    });
    $("aj-abrir").onchange = (e) => guardarAjuste({ abrir: e.target.checked });
    $("aj-figuras").onchange = (e) => guardarAjuste({ figuras: e.target.checked });
    $("aj-pulir").onchange = (e) => guardarAjuste({ pulir: e.target.checked });
    $("aj-zotero").onchange = (e) => guardarAjuste({ zotero: e.target.checked });
    $("aj-doi-internet").onchange = (e) => guardarAjuste({ doi_internet: e.target.checked });
    $("aj-utiles").onchange = (e) => {
      const utiles = state.salidas.filter((s) => s.es_util).map((s) => s.clave);
      const todas = state.salidas.map((s) => s.clave);
      guardarAjuste({ guardar: e.target.checked ? utiles : todas });
    };
    $("btn-aj-detalle").onclick = () => {
      state.detalleSalidas = !state.detalleSalidas;
      renderAjustes();
    };
    $("aj-salidas-detalle").onchange = (e) => {
      const clave = e.target.dataset.salida;
      if (!clave) return;
      const actual = new Set(state.cfg.guardar || []);
      if (e.target.checked) actual.add(clave);
      else actual.delete(clave);
      guardarAjuste({ guardar: Array.from(actual) });
    };
    $("seg-tema").onclick = (e) => {
      const btn = e.target.closest("[data-tema]");
      if (!btn) return;
      guardarAjuste({ tema: btn.dataset.tema });
    };
    $("btn-aj-comprobar").onclick = () => api && api.comprobar_motor();
    $("btn-aj-registro").onclick = abrirModalRegistro;
    $("btn-aj-copiar-cita").onclick = async () => {
      if (!api) return;
      const r = await api.copiar_cita_app();
      if (r && !r.copiado_win && r.texto) await copiarAlPortapapeles(r.texto);
      toast("Cita APA copiada.");
    };

    // Modales
    $("btn-meta-cerrar").onclick = cerrarModalMeta;
    $("btn-meta-cancelar").onclick = cerrarModalMeta;
    $("btn-meta-guardar").onclick = () => guardarModalMeta(false);
    $("btn-meta-siguiente").onclick = () => guardarModalMeta(true);
    $("meta-autores").onkeydown = (e) => { if (e.key === "Enter") guardarModalMeta(e.ctrlKey); };
    $("meta-anio").onkeydown = (e) => { if (e.key === "Enter") guardarModalMeta(e.ctrlKey); };

    $("btn-carpetas-cerrar").onclick = () => $("modal-carpetas").classList.add("oculto");
    $("btn-carpetas-listo").onclick = () => $("modal-carpetas").classList.add("oculto");
    $("btn-carpetas-anadir").onclick = () => conGuard(async () => {
      if (!api) return;
      const r = await api.biblioteca_anadir_carpeta();
      if (r && r.carpetas) renderListaCarpetas(r.carpetas);
    });
    $("carpetas-lista").onclick = async (e) => {
      const btn = e.target.closest("[data-qcarp]");
      if (!btn || !api) return;
      const r = await api.biblioteca_quitar_carpeta(btn.dataset.qcarp);
      if (r && r.carpetas) renderListaCarpetas(r.carpetas);
      toast("Carpeta quitada de la Biblioteca.");
    };

    $("btn-reg-cerrar").onclick = () => $("modal-registro").classList.add("oculto");
    $("btn-reg-ok").onclick = () => $("modal-registro").classList.add("oculto");
    $("btn-reg-limpiar").onclick = async () => {
      if (api) await api.limpiar_registro();
      cargarRegistro();
    };
    $("btn-reg-copiar").onclick = async () => {
      await copiarAlPortapapeles($("reg-contenido").textContent || "");
      toast("Registro copiado.");
    };

    $("btn-conf-cerrar").onclick = cerrarConfirmacion;
    $("btn-conf-no").onclick = cerrarConfirmacion;
    $("btn-conf-si").onclick = async () => {
      const cb = state.confirmCallback;
      cerrarConfirmacion();
      if (cb) await cb();
    };
  }

  // ---------------- Arranque seguro (blindado contra ventana vacía) ----------------
  function nativeReady() {
    return Boolean(
      window.pywebview &&
      window.pywebview.api &&
      typeof window.pywebview.api.estado_inicial === "function"
    );
  }

  async function init() {
    if (booted) return;
    if (!nativeReady()) return;
    booted = true;
    api = window.pywebview.api;

    if (!eventsBound) {
      eventsBound = true;
      bindEvents();
    }

    const snap = await api.estado_inicial();
    if (!snap) return;
    state.app = snap.app;
    state.cfg = snap.cfg || {};
    state.calidades = snap.calidades || [];
    state.salidas = snap.salidas || [];
    state.zotero = snap.zotero || { disponible: false, texto: "" };
    state.motor = snap.motor;
    state.convertir = snap.convertir || state.convertir;
    state.bibResumen = snap.biblioteca?.resumen || state.bibResumen;
    state.bibOcupada = Boolean(snap.biblioteca?.ocupada);
    state.bibAvance = snap.biblioteca?.avance || "";
    state.bibError = snap.biblioteca?.error || "";
    state.ver = snap.verificar || state.ver;
    state.histDatos.total = snap.historial_total || 0;

    aplicarTema(snap.tema_efectivo || "claro");
    if (localStorage.getItem("destilario_sidebar_plegada") === "1") {
      $("sidebar").classList.add("collapsed");
      rotularPlegado(true);
    }
    document.documentElement.classList.remove("sb-collapsed-init");

    renderConvertir();
    renderBiblioteca();
    renderVerificar();
    renderAjustes();
    renderBadges();
    window.__destilarioListo = true;
  }

  function tryBoot() {
    if (nativeReady()) {
      init().catch((err) => {
        console.error("Error al iniciar Destilario:", err);
        toast("Destilario no terminó de abrir. Cierra y vuelve a abrir la ventana.", 8000);
      });
      return true;
    }
    return false;
  }

  function scheduleBoot() {
    if (tryBoot()) return;
    const inicio = Date.now();
    const timer = setInterval(() => {
      if (tryBoot()) {
        clearInterval(timer);
        return;
      }
      if (Date.now() - inicio >= 10000) {
        clearInterval(timer);
        toast("No se pudo conectar con el motor local de Destilario. Cierra y vuelve a abrir.", 10000);
      }
    }, 40);
  }

  window.addEventListener("pywebviewready", tryBoot);
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", scheduleBoot);
  } else {
    scheduleBoot();
  }
})();
