// Fangames: pinta lo que le pasa el launcher (biblioteca, ajustes, motores) y le devuelve las órdenes.
// Todo el texto entra con textContent: los manifiestos son archivos del usuario, no HTML de confianza.
"use strict";

const Fangames = (() => {
  const $ = (sel) => document.querySelector(sel);
  const ESTADOS = { jugable: "var(--ok)", beta: "var(--warn)", "en pruebas": "var(--ash)" };
  let datos = { juegos: [], avisos: [], en_juego: [], ajustes: {}, motores: [], importando: false };
  let actual = null;
  let vista = "biblioteca";
  let categoria = "fangames";
  const enCategoria = (j) => (categoria === "oficiales") === !!j.oficial;
  const visibles = () => datos.juegos.filter(enCategoria);
  let origen = null;
  let temporizador = null;

  // pywebview (Linux y Windows); las órdenes que llegan antes de que esté listo esperan a «pywebviewready»
  const enviar = (cmd, extra = {}) => {
    const mandar = () => window.pywebview.api.mensaje({ cmd, ...extra });
    if (window.pywebview?.api?.mensaje) mandar();
    else window.addEventListener("pywebviewready", mandar, { once: true });
  };

  function el(tag, attrs = {}, ...hijos) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === "class") n.className = v;
      else if (k === "style") n.style.cssText = v;
      else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
      else if (v !== false && v != null) n.setAttribute(k, v === true ? "" : v);
    }
    for (const h of hijos.flat()) if (h != null && h !== false && h !== "") n.append(h instanceof Node ? h : String(h));
    return n;
  }
  const llenar = (nodo, hijos) => nodo.replaceChildren(...hijos.flat().filter((h) => h != null && h !== false && h !== ""));

  const inicial = (nombre) => (nombre.replace(/^pok[eé]mon\s+/i, "")[0] || "?").toUpperCase();
  const jugando = (j) => datos.en_juego.includes(j.id);
  const colorDe = (j) => j.color || getComputedStyle(document.documentElement).getPropertyValue("--accent").trim();
  const urlCss = (u) => `url("${u.replace(/["\\]/g, "\\$&")}")`;

  function cuando(segundos) {
    if (!segundos) return "nunca";
    const dias = Math.floor((Date.now() / 1000 - segundos) / 86400);
    if (dias <= 0) return "hoy";
    if (dias === 1) return "ayer";
    if (dias < 30) return `hace ${dias} días`;
    return new Date(segundos * 1000).toLocaleDateString("es-ES", { day: "numeric", month: "short", year: "numeric" });
  }

  function tiempo(minutos) {
    if (!minutos) return "0 min";
    const h = Math.floor(minutos / 60);
    return h ? `${h} h ${minutos % 60} min` : `${minutos} min`;
  }

  function miniatura(j, clase) {
    if (j.portada) return el("span", { class: clase }, el("img", { src: j.portada, alt: "" }));
    if (j.logo) return el("span", { class: clase }, el("img", { src: j.logo, alt: "", class: "logo-mini" }));
    return el("span", { class: clase }, inicial(j.nombre));
  }

  // ── lateral ──
  function pintarLista() {
    document.querySelectorAll("#categorias button").forEach((b) => {
      b.classList.toggle("activa", b.dataset.categoria === categoria);
      b.querySelector("span").textContent = datos.juegos.filter((j) => (b.dataset.categoria === "oficiales") === !!j.oficial).length;
    });
    llenar($("#lista"), visibles().map((j) => {
      const punto = jugando(j) ? "punto jugando" : j.listo ? "punto listo" : "punto";
      const linea = jugando(j) ? "jugando ahora" : j.listo ? j.motor_nombre : "falta algo";
      return el("button", {
        class: "juego" + (j.id === actual && vista === "biblioteca" ? " activo" : ""), style: `--color:${colorDe(j)}`,
        "data-id": j.id, onclick: () => elegir(j.id), ondblclick: () => j.listo && enviar("jugar", { id: j.id }),
      }, miniatura(j, "ficha-mini"), el("span", {}, el("div", { class: "titulo" }, j.nombre),
        el("div", { class: "linea" }, el("span", { class: punto }), linea)));
    }));
  }

  function cambiarVista(nueva) {
    vista = nueva;
    document.querySelectorAll("#pestanas button").forEach((b) => b.classList.toggle("activa", b.dataset.vista === nueva));
    document.querySelectorAll(".vista").forEach((v) => v.classList.toggle("activa", v.id === `vista-${nueva}`));
    pintarLista();
  }

  // ── ficha ──
  function problema(j) {
    if (!j.instalado && j.parche) return "No lo tienes instalado: dale a «Instalar con parche». Bajo el parche oficial de su autor y lo aplico a tu ROM (la busco en tus juegos y en Descargas; si no la encuentro, te la pido).";
    if (!j.instalado && j.descarga) return "No lo tienes instalado: bájalo de su web con «Descargar» y luego dale a «Instalar el .zip».";
    if (!j.instalado) return `No encuentro el juego en ${j.ruta}. Descomprímelo ahí o añádelo desde «＋ Añadir».`;
    if (!j.motor_listo) return `Falta el motor ${j.motor_nombre}: lo tienes en Ajustes → Motores.`;
    return null;
  }

  function filaInfo(etiqueta, valor) {
    return valor ? [el("dt", {}, etiqueta), el("dd", {}, valor)] : [];
  }

  function pintarFicha() {
    const caja = $("#vista-biblioteca");
    const j = visibles().find((x) => x.id === actual);
    if (!j) {
      llenar(caja, [el("div", { class: "vacio" }, el("div", { class: "kanji" }, "遊"),
        el("p", {}, categoria === "oficiales" ? "Todavía no hay ningún juego oficial: añade la ROM de un cartucho tuyo." : "Todavía no hay ningún fangame en la biblioteca."),
        el("button", { class: "jugar", onclick: () => cambiarVista("anadir") }, "＋ Añadir un juego"),
        ...datos.avisos.map((a) => el("p", { class: "nota" }, a)))]);
      return;
    }
    document.documentElement.style.setProperty("--juego", colorDe(j));
    const imagen = j.banner || j.captura || j.fondo || j.logo;
    const meta = [j.autor, j.version && `v${j.version.replace(/^v/i, "")}`].filter(Boolean).join(" · ");
    const enMarcha = jugando(j);
    const web = j.web && /^https?:\/\//.test(j.web) ? el("a", { href: j.web }, j.web.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, "")) : null;
    const fallo = problema(j);

    llenar(caja, [
      el("div", { class: "heroe" }, el("div", {
        class: "banner" + (j.banner || j.captura ? "" : " difuso"), style: imagen ? `background-image:${urlCss(imagen)}` : "",
      })),
      el("div", { class: "cabecera" },
        miniatura(j, "portada"),
        el("div", { class: "titular" },
          j.logo && !j.portada ? el("img", { class: "logo", src: j.logo, alt: "" }) : null,
          el("h1", {}, j.nombre),
          meta && el("div", { class: "meta" }, meta),
          el("div", { class: "chips" },
            el("span", { class: "chip", style: `--c:${ESTADOS[j.estado] || "var(--ash)"}` }, j.estado),
            el("span", { class: "chip", style: `--c:${colorDe(j)}` }, j.motor_nombre),
            j.genero && el("span", { class: "chip" }, j.genero),
            ...j.etiquetas.map((t) => el("span", { class: "chip" }, t))))),
      el("div", { class: "acciones" },
        el("button", { class: "jugar", disabled: !j.listo || enMarcha, onclick: () => enviar("jugar", { id: j.id }) },
          enMarcha ? "Jugando…" : "▶  Jugar"),
        !j.instalado && j.descarga && !j.parche && el("button", { class: "secundario", onclick: () => enviar("web", { url: j.descarga }) }, "⬇ Descargar"),
        !j.instalado && el("button", { class: "secundario", disabled: datos.importando,
          onclick: () => { cambiarVista("anadir"); llenar($("#progreso"), []); enviar("instalar", { id: j.id }); } }, j.parche ? "🩹 Instalar con parche" : "Instalar el .zip"),
        j.instalado && el("button", { class: "secundario", onclick: () => enviar("carpeta", { id: j.id }) }, "Carpeta"),
        j.ultima_vez && el("button", { class: "secundario", onclick: () => enviar("log", { id: j.id }) }, "Log"),
        el("div", { class: "datos" },
          el("span", {}, el("b", {}, cuando(j.ultima_vez)), "última partida"),
          el("span", {}, el("b", {}, tiempo(j.minutos)), "jugado"))),
      fallo && el("div", { class: "problema" }, "⚠ " + fallo),
      el("div", { class: "cuerpo" },
        el("div", { class: "tarjeta" }, el("h3", {}, "Sobre el juego"),
          el("p", { class: "descripcion" }, j.descripcion || "Sin descripción todavía."),
          j.caracteristicas.length > 0 && el("ul", { class: "caracteristicas" }, j.caracteristicas.map((c) => el("li", {}, c))),
          j.captura && !j.oficial && el("img", { class: "captura", src: j.captura, alt: `Captura de ${j.nombre}` })),
        el("div", { class: "tarjeta" }, el("h3", {}, "Información"),
          el("dl", { class: "info" },
            filaInfo("Autor", j.autor), filaInfo("Versión", j.version), filaInfo("Género", j.genero),
            filaInfo("Idioma", j.idioma), filaInfo("Región", j.region), filaInfo("Salió", j.lanzamiento),
            filaInfo("Motor", j.motor_nombre), filaInfo("Web", web), filaInfo("Carpeta", j.ruta)),
          j.notas && el("p", { class: "notas" }, j.notas))),
      el("div", { class: "cuerpo" }, el("div", { class: "tarjeta" }, el("h3", {}, "Jugar con amigos"),
        el("p", { class: "descripcion" }, j.online),
        el("p", { class: "notas" }, el("a", { href: j.guia_online }, "Guía para jugar online paso a paso")))),
      j.rom ? seccionModificar(j) : el("div", { class: "cuerpo modificar" }, tarjetaNuzlocke(j)),
    ]);
    caja.scrollTop = 0;
  }

  // ── modificar: randomizer, parches, mods y Nuzlocke (juegos oficiales y hacks en ROM) ──
  const REGLAS = {
    una_captura: "Solo el primer Pokémon de cada zona", debilitado_muerto: "Si se debilita, está muerto",
    apodos: "Apodo a todas las capturas", clausula_duplicados: "Cláusula de duplicados",
    clausula_shiny: "Cláusula shiny", sin_objetos_combate: "Sin objetos en combate",
    limite_nivel: "No superar el nivel del siguiente líder", modo_fijo: "Estilo de combate «Fijo»",
    aleatorio: "Juego aleatorizado", parejas: "Capturas en pareja", muere_pareja: "Si cae uno de la pareja, cae el otro",
    monotipo: "Solo Pokémon de un tipo",
  };
  const ESTADOS_CAPTURA = { equipo: "En el equipo", caja: "En la caja", muerto: "Muerto", fallido: "Fallido" };

  function guardarNuzlocke(j) {
    enviar("nuzlocke", { id: j.id, datos: j.nuzlocke });
  }

  function seccionModificar(j) {
    const tipos = Object.entries(j.desafios || {});
    const tipo = el("select", { "aria-label": "Desafío" }, tipos.map(([k, [nombre]]) => el("option", { value: k }, nombre)));
    const explicacion = el("p", { class: "notas" }, tipos[0]?.[1][1] || "");
    tipo.addEventListener("change", () => { explicacion.textContent = j.desafios[tipo.value][1]; });
    return el("div", { class: "cuerpo modificar" },
      el("div", { class: "tarjeta" }, el("h3", {}, "Modificar el juego"),
        el("p", { class: "descripcion" }, "Crea una versión nueva sin tocar la original: aleatoria (tipos, Pokémon salvajes, entrenadores, "
          + "iniciales…), con un parche de un hack o con mods. Cada versión aparece como un juego más."),
        el("div", { class: "acciones-mod" },
          j.randomizable && el("button", { class: "secundario", onclick: () => enviar("randomizar", { id: j.id }) }, "🎲 Randomizer"),
          el("button", { class: "secundario", disabled: datos.importando, onclick: () => { cambiarVista("anadir"); enviar("parchear", { id: j.id }); } },
            "🩹 Aplicar parche"),
          j.mods && el("button", { class: "secundario", onclick: () => enviar("mods", { id: j.id }) }, "📂 Carpeta de mods")),
        !j.randomizable && el("p", { class: "notas" }, "El randomizer llega hasta la 7.ª generación (GB, GBA, NDS y 3DS)."),
        !j.desafio && tipos.length > 0 && el("div", { class: "desafio" },
          el("h3", {}, "Crear un desafío"),
          el("div", { class: "fila-desafio" }, tipo,
            el("button", { class: "jugar", disabled: datos.importando,
              onclick: () => { cambiarVista("anadir"); enviar("desafio", { id: j.id, tipo: tipo.value }); } }, "Crear")),
          explicacion)),
      tarjetaNuzlocke(j));
  }

  function tarjetaNuzlocke(j) {
    const n = j.nuzlocke;
    const vivos = n.capturas.filter((c) => c.estado === "equipo" || c.estado === "caja").length;
    const muertos = n.capturas.filter((c) => c.estado === "muerto").length;
    const zona = el("input", { placeholder: "Zona (Ruta 1)", maxlength: "60" });
    const poke = el("input", { placeholder: "Pokémon", maxlength: "40" });
    const apodo = el("input", { placeholder: "Apodo", maxlength: "30" });
    const pareja = el("input", { placeholder: "Pareja", maxlength: "40" });
    const conPareja = n.reglas.parejas;
    const amigo = n.companero;
    const anadir = () => {
      if (!zona.value.trim() || !poke.value.trim()) return;
      n.capturas.push({ zona: zona.value.trim(), pokemon: poke.value.trim(), apodo: apodo.value.trim(),
                        pareja: pareja.value.trim(), estado: "equipo" });
      guardarNuzlocke(j);
      pintarFicha();
    };
    return el("div", { class: "tarjeta nuzlocke" },
        el("h3", {}, j.desafio && j.desafios[j.desafio] ? j.desafios[j.desafio][0] : "Nuzlocke"),
        el("label", { class: "interruptor" },
          el("input", { type: "checkbox", checked: n.activo, onchange: (e) => { n.activo = e.target.checked; guardarNuzlocke(j); pintarFicha(); } }),
          el("span", { class: "pista-int" }), n.activo ? `En marcha · ${vivos} vivos · ${muertos} caídos` : "Empezar un Nuzlocke"),
        n.activo && el("div", { class: "reglas" }, Object.entries(REGLAS).map(([k, texto]) => el("label", { class: "regla" },
          el("input", { type: "checkbox", checked: n.reglas[k], onchange: (e) => { n.reglas[k] = e.target.checked; guardarNuzlocke(j); } }),
          texto))),
        n.activo && el("div", { class: "nueva-captura" + (conPareja ? " con-pareja" : "") }, zona, poke, apodo, conPareja && pareja,
          el("button", { class: "secundario", onclick: anadir }, "Añadir")),
        n.activo && n.capturas.length > 0 && el("table", { class: "capturas" },
          el("tbody", {}, n.capturas.map((c, i) => el("tr", { class: c.estado },
            el("td", {}, c.zona), el("td", {}, el("b", {}, c.apodo || c.pokemon), c.apodo ? ` (${c.pokemon})` : ""),
            conPareja && el("td", { class: "pareja" }, c.pareja ? `⇄ ${c.pareja}` : ""),
            el("td", {}, el("select", { onchange: (e) => { c.estado = e.target.value; guardarNuzlocke(j); pintarFicha(); } },
              Object.entries(ESTADOS_CAPTURA).map(([v, t]) => el("option", { value: v, selected: v === c.estado }, t)))),
            el("td", {}, el("button", { class: "quitar", title: "Quitar", onclick: () => { n.capturas.splice(i, 1); guardarNuzlocke(j); pintarFicha(); } }, "✕")))))),
        n.activo && conPareja && el("div", { class: "companero" },
          el("h3", {}, amigo.nombre ? `Seguimiento de ${amigo.nombre}` : "Con un amigo"),
          el("p", { class: "notas" }, "Exporta tu seguimiento y pásaselo; importa el suyo y vuestras capturas se emparejan por zona."),
          el("div", { class: "acciones-mod" },
            el("button", { class: "secundario", onclick: () => enviar("exportar_nuzlocke", { id: j.id }) }, "📤 Exportar el mío"),
            el("button", { class: "secundario", onclick: () => enviar("importar_companero", { id: j.id }) }, "📥 Importar el suyo")),
          amigo.capturas.length > 0 && el("table", { class: "capturas" }, el("tbody", {}, amigo.capturas.map((c) => el("tr", { class: c.estado },
            el("td", {}, c.zona), el("td", {}, el("b", {}, c.apodo || c.pokemon), c.apodo ? ` (${c.pokemon})` : ""),
            el("td", {}, ESTADOS_CAPTURA[c.estado])))))));
  }

  function elegir(id) {
    actual = id;
    if (vista !== "biblioteca") cambiarVista("biblioteca");
    pintarLista();
    pintarFicha();
    document.querySelector(`.juego[data-id="${CSS.escape(id)}"]`)?.scrollIntoView({ block: "nearest" });
  }

  function mover(paso) {
    const ids = visibles().map((j) => j.id);
    if (!ids.length) return;
    elegir(ids[(Math.max(0, ids.indexOf(actual)) + paso + ids.length) % ids.length]);
  }

  function jugarActual() {
    const j = datos.juegos.find((x) => x.id === actual);
    if (vista === "biblioteca" && j?.listo && !jugando(j)) enviar("jugar", { id: j.id });
  }

  // ── motores, ajustes y añadir ──
  function pintarMotores() {
    const filas = () => datos.motores.map((m) => el("div", { class: "motor" },
      el("span", { class: m.listo ? "punto listo" : "punto" }),
      el("b", {}, m.nombre),
      el("span", {}, el("small", {}, m.listo ? m.para : `No está instalado · ${m.para}`), el("code", {}, m.ruta))));
    llenar($("#motores-ajustes"), filas());
    llenar($("#motores-anadir"), filas());
  }

  function pintarAjustes() {
    const a = datos.ajustes;
    $("#aj-carpeta").value = a.carpeta_juegos ?? "";
    $("#aj-orden").value = a.orden ?? "recientes";
    $("#aj-minimizar").checked = !!a.minimizar_al_jugar;
    $("#aj-completa").checked = !!a.pantalla_completa;
    $("#aj-escalado").value = a.escalado ?? "nitido";
    $("#aj-no-listos").checked = !!a.mostrar_no_listos;
    $("#aj-jugador").value = a.jugador ?? "";
    $("#aj-teclas").checked = !!a.teclas_unificadas;
    $("#crear-accesos").hidden = !!datos.windows;
    $("#aj-completa-texto").textContent = datos.windows ? " Pantalla completa en los emuladores"
      : " Jugar a pantalla completa, adaptado al monitor (RPG Maker y emuladores)";
  }

  function pintarAnadir() {
    $("#importar").disabled = !origen || datos.importando;
    $("#importar").textContent = datos.importando ? "Trabajando…" : "Añadir a la biblioteca";
  }

  function lineaProgreso(texto, clase) {
    const pre = $("#progreso");
    pre.hidden = false;
    pre.append(el("div", { class: clase || "" }, texto));
    pre.scrollTop = pre.scrollHeight;
  }

  function aplicarTema(t = {}) {
    const mapa = { accent: "--accent", accentBright: "--accent-bright", accentDark: "--accent-dark", bone: "--bone",
                   ash: "--ash", surface: "--surface", card: "--card", track: "--track" };
    for (const [k, v] of Object.entries(mapa)) if (t[k]) document.documentElement.style.setProperty(v, t[k]);
  }

  // ── eventos ──
  document.addEventListener("click", (e) => {
    const a = e.target.closest?.("a[href]");
    if (!a || !/^https?:\/\//.test(a.getAttribute("href"))) return;
    e.preventDefault();
    enviar("web", { url: a.getAttribute("href") });
  });
  document.querySelectorAll("#pestanas button").forEach((b) => b.addEventListener("click", () => cambiarVista(b.dataset.vista)));
  document.querySelectorAll("[data-abrir]").forEach((b) => b.addEventListener("click", (e) => {
    e.preventDefault();
    enviar("abrir", { que: b.dataset.abrir });
  }));
  $("#recargar").addEventListener("click", () => enviar("recargar"));
  document.querySelectorAll("#categorias button").forEach((b) => b.addEventListener("click", () => {
    categoria = b.dataset.categoria;
    if (!visibles().some((j) => j.id === actual)) actual = visibles()[0]?.id ?? null;
    if (vista !== "biblioteca") cambiarVista("biblioteca");
    pintarLista();
    pintarFicha();
  }));
  $("#elegir-zip").addEventListener("click", () => enviar("elegir_origen", { tipo: "zip" }));
  $("#elegir-carpeta").addEventListener("click", () => enviar("elegir_origen", { tipo: "carpeta" }));
  $("#importar").addEventListener("click", () => {
    if (!origen || datos.importando) return;
    llenar($("#progreso"), []);
    enviar("importar", { origen, nombre: $("#nombre-nuevo").value });
  });
  $("#guardar-ajustes").addEventListener("click", () => enviar("guardar_ajustes", { ajustes: {
    carpeta_juegos: $("#aj-carpeta").value.trim(), orden: $("#aj-orden").value,
    minimizar_al_jugar: $("#aj-minimizar").checked, mostrar_no_listos: $("#aj-no-listos").checked,
    pantalla_completa: $("#aj-completa").checked, escalado: $("#aj-escalado").value,
    jugador: $("#aj-jugador").value.trim(),
    teclas_unificadas: $("#aj-teclas").checked,
  } }));
  $("#bajar-motores").addEventListener("click", () => { cambiarVista("anadir"); llenar($("#progreso"), []); enviar("motores"); });
  $("#crear-accesos").addEventListener("click", () => enviar("accesos"));

  document.addEventListener("keydown", (e) => {
    const escribiendo = e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement;
    const enBotonDeAccion = e.target instanceof HTMLButtonElement && !e.target.classList.contains("juego");
    if (e.key === "F5") { enviar("recargar"); e.preventDefault(); return; }
    if (escribiendo) return;
    if (e.key === "ArrowDown") { mover(1); e.preventDefault(); }
    else if (e.key === "ArrowUp") { mover(-1); e.preventDefault(); }
    else if (e.key === "Enter" && !enBotonDeAccion) { jugarActual(); e.preventDefault(); }
  });

  const pulsados = new Set();
  function sondearMando() {
    for (const p of navigator.getGamepads?.() || []) {
      if (!p) continue;
      const eje = p.axes[1] || 0;
      const botones = { abajo: p.buttons[13]?.pressed || eje > 0.6, arriba: p.buttons[12]?.pressed || eje < -0.6,
                        a: p.buttons[0]?.pressed };
      for (const [k, v] of Object.entries(botones)) {
        const clave = `${p.index}:${k}`;
        if (v && !pulsados.has(clave)) {
          pulsados.add(clave);
          if (k === "abajo") mover(1); else if (k === "arriba") mover(-1); else jugarActual();
        } else if (!v) pulsados.delete(clave);
      }
    }
    requestAnimationFrame(sondearMando);
  }
  window.addEventListener("gamepadconnected", () => requestAnimationFrame(sondearMando), { once: true });

  return {
    enviar,
    vista: cambiarVista,
    cargar(nuevos) {
      datos = { ...datos, ...nuevos };
      aplicarTema(nuevos.tema);
      if (!visibles().some((j) => j.id === actual)) actual = visibles()[0]?.id ?? null;
      pintarLista();
      pintarFicha();
      pintarMotores();
      pintarAjustes();
      pintarAnadir();
    },
    origen(ruta) {
      origen = ruta;
      const caja = $("#origen");
      caja.textContent = ruta;
      caja.classList.remove("vacio-origen");
      pintarAnadir();
    },
    progreso(p) {
      if (p.linea) lineaProgreso(p.linea, p.linea.startsWith("✘") ? "mal" : p.linea.startsWith("✔") ? "ok" : "");
      if (!p.fin) return;
      if (p.ok) {
        lineaProgreso("Listo. Ya lo tienes en la biblioteca.", "ok");
        origen = null;
        $("#origen").textContent = "Ningún juego elegido";
        $("#origen").classList.add("vacio-origen");
        $("#nombre-nuevo").value = "";
        if (p.id) actual = p.id;
      }
      pintarAnadir();
    },
    aviso(texto) {
      const caja = $("#aviso");
      caja.textContent = texto;
      caja.classList.add("visible");
      clearTimeout(temporizador);
      temporizador = setTimeout(() => caja.classList.remove("visible"), 6000);
    },
  };
})();

window.Fangames = Fangames;
if (["anadir", "ajustes"].includes(location.hash.slice(1))) Fangames.vista(location.hash.slice(1));
Fangames.enviar("ready");
