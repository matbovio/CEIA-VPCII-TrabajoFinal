/* Garita: lo común a todas las vistas. La conexión en vivo, la sesión, la navegación y las utilidades.
   sala.js arma la pantalla principal y otras.js el registro y el laboratorio. */
"use strict";

// ---------- Utilidades ----------

const $ = (selector, raiz = document) => raiz.querySelector(selector);
const $$ = (selector, raiz = document) => [...raiz.querySelectorAll(selector)];
const esc = (valor) => String(valor ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const numero = (n, decimales = 2) => Number(n).toLocaleString("es-AR", { minimumFractionDigits: decimales, maximumFractionDigits: decimales });
const entero = (n) => Number(n).toLocaleString("es-AR");
const hora = (iso) => (iso ? new Date(iso).toLocaleTimeString("es-AR", { hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" }) : "");
const fechaHora = (iso) => (iso ? new Date(iso).toLocaleString("es-AR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" }) : "");
const tiempoVideo = (cuadro, fps) => {
  const segundos = Math.max(0, cuadro) / (fps || 30);
  const minutos = Math.floor(segundos / 60);
  return `${String(minutos).padStart(2, "0")}:${numero(segundos - minutos * 60, 2).padStart(5, "0")}`;
};

const ESTADOS = {
  libre: "Esperando un vehículo", leyendo: "Leyendo", reposicionarse: "Reposicionar", permitido: "Permitido",
  denegado: "Denegado", no_confiable: "Sin lectura confiable", error: "Error",
};
const COLOR_ESTADO = {
  leyendo: "var(--leyendo)", reposicionarse: "var(--reposicionarse)", permitido: "var(--permitido)",
  denegado: "var(--denegado)", no_confiable: "var(--no_confiable)", error: "var(--denegado)",
};
// Los mismos valores que estilos.css, para dibujar en los canvas.
const HEX = {
  leyendo: "#7fb2ee", reposicionarse: "#e5a23c", permitido: "#5cc174", denegado: "#e0584d", no_confiable: "#9b9da0",
  chapa: "#f4f4ef", mercosur: "#2d5fc4", mercosurClaro: "#8fb0f0", descartada: "#c9cacb",
  yolo26: "#f4f4ef", faster_rcnn: "#d59bf6", yolov9_base: "#67d3c6",
};
const CODIGO_ESTADO = { 1: "leyendo", 2: "reposicionarse", 3: "permitido", 4: "denegado", 5: "no_confiable" };
const CORTO = { yolo26: "YOLO26n", faster_rcnn: "Faster R-CNN", yolov9_base: "YOLOv9 base" };
const FORMATOS = {
  auto_viejo: "auto, formato viejo", auto_mercosur: "auto, Mercosur", moto_vieja: "moto, formato viejo", moto_mercosur: "moto, Mercosur",
};
// Las mismas plantillas que postproceso.py (OC04): L = letra, D = dígito.
const PLANTILLAS = {
  auto_viejo: /^[A-Z]{3}\d{3}$/, auto_mercosur: /^[A-Z]{2}\d{3}[A-Z]{2}$/,
  moto_mercosur: /^[A-Z]\d{3}[A-Z]{3}$/, moto_vieja: /^\d{3}[A-Z]{3}$/,
};
const limpiarPatente = (texto) => String(texto ?? "").toUpperCase().replace(/[^A-Z0-9]/g, "");
const formatoDe = (patente) => Object.keys(PLANTILLAS).find((f) => PLANTILLAS[f].test(patente)) ?? null;

function chapa(patente, formato, tamano = "") {
  if (!patente) return `<span class="chapa vacia ${tamano}"><span class="num">&nbsp;···&nbsp;</span></span>`;
  formato = formato || formatoDe(patente);
  const p = patente;
  const separada = {
    auto_mercosur: `${p.slice(0, 2)} ${p.slice(2, 5)} ${p.slice(5)}`,
    moto_mercosur: `${p.slice(0, 1)} ${p.slice(1, 4)} ${p.slice(4)}`,
    auto_viejo: `${p.slice(0, 3)} ${p.slice(3)}`,
    moto_vieja: `${p.slice(0, 3)} ${p.slice(3)}`,
  }[formato] ?? p;
  const mercosur = String(formato).endsWith("mercosur");
  return `<span class="chapa ${mercosur ? "mercosur" : "vieja"} ${tamano}" title="Patente de ${esc(FORMATOS[formato] ?? "formato desconocido")}">` +
    `<span class="banda">${mercosur ? "REPÚBLICA ARGENTINA" : "ARGENTINA"}</span><span class="num">${esc(separada)}</span></span>`;
}

const trazo = (d) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const ICONOS = {
  reproducir: `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14l11-7z" fill="currentColor"/></svg>`,
  pausa: `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z" fill="currentColor"/></svg>`,
  anterior: `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 5h2v14H6zM19 5v14L9.5 12z" fill="currentColor"/></svg>`,
  siguiente: `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M16 5h2v14h-2zM5 5v14l9.5-7z" fill="currentColor"/></svg>`,
  inicio: `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 5h2v14H5zM20 5v14l-7-7zM13 5v14l-7-7z" fill="currentColor"/></svg>`,
  mas: trazo('<path d="M12 5v14M5 12h14"/>'),
  menos: trazo('<path d="M5 12h14"/>'),
  volver: trazo('<path d="M19 12H5M11 6l-6 6 6 6"/>'),
};

// La barrera de cada cámara. El dibujo entra entero en su recuadro tanto baja como levantada: el brazo mide lo mismo
// que la altura que hay sobre el eje, y gira sobre la luz, que se pone verde al abrir.
const barreraSVG = () => `
  <svg class="barrera" viewBox="0 0 48 48" role="img" aria-label="Barrera cerrada">
    <path class="piso" d="M0 44.5H48"/>
    <rect class="apoyo" x="40.5" y="38.6" width="3" height="5.9"/>
    <rect class="gabinete" x="3" y="30" width="12" height="14.5" rx="1.5"/>
    <g class="brazo"><rect x="9" y="33.6" width="35" height="4.8" rx="2.4"/></g>
    <circle class="luz" cx="9" cy="36" r="3.3"/>
  </svg>`;

// La misma barrera, a lo ancho, en el ingreso.
const barreraGrandeSVG = () => `
  <svg class="barrera barrera-grande abierta" viewBox="0 0 400 48" aria-hidden="true">
    <path class="piso" d="M0 47H400"/>
    <rect class="apoyo" x="378" y="29" width="6" height="18"/>
    <rect class="gabinete" x="2" y="14" width="30" height="33" rx="3"/>
    <g class="brazo"><rect x="17" y="18" width="372" height="10" rx="5"/></g>
    <circle class="luz" cx="17" cy="23" r="6.5"/>
  </svg>`;

// El número de cada cámara es su lugar en la sala. Los eventos viejos (del CSV) no guardan el id: se busca por nombre.
const numeroDe = (id, nombre = null) => {
  const i = app.camaras.findIndex((c) => c.id === id || (!id && nombre && c.nombre === nombre));
  return i < 0 ? null : i + 1;
};

function avisar(texto, tipo = "") {
  const aviso = document.createElement("div");
  aviso.className = `aviso ${tipo}`;
  aviso.textContent = texto;
  $("#avisos").append(aviso);
  setTimeout(() => aviso.remove(), 4200);
}

async function api(ruta, { metodo = "GET", json, form } = {}) {
  const opciones = { method: metodo, headers: {} };
  if (json !== undefined) {
    opciones.headers["Content-Type"] = "application/json";
    opciones.body = JSON.stringify(json);
  }
  if (form) opciones.body = form;
  const respuesta = await fetch(ruta, opciones);
  let datos = null;
  try { datos = await respuesta.json(); } catch { /* sin cuerpo */ }
  if (respuesta.status === 401 && ruta !== "/api/sesion") {
    mostrarLogin("Tu sesión terminó: volvé a entrar.");
    throw new Error("Tu sesión terminó: volvé a entrar.");
  }
  if (!respuesta.ok) throw new Error(datos?.error ?? `El servidor respondió ${respuesta.status}.`);
  return datos;
}

// ---------- Estado ----------

const app = {
  usuario: null,
  camaras: [],
  totales: { ingresos: 0, egresos: 0, denegados: 0, dudosas: 0 },
  registrados: { activos: 0, total: 0 },
  eventos: [], // decisiones finales, la más nueva primero
  opciones: { detectores: [], ocrs: [], modelos_fast: [], piso: 0.1 },
  vivo: new Map(), // id de cámara -> lo último que llegó de ella (cuadro, telemetría, líneas de tiempo)
  ws: null,
  conectado: false,
  vista: null,
  reloj: null,
  dibujoPedido: false,
};

function vivoDe(id) {
  if (!app.vivo.has(id)) app.vivo.set(id, { tele: null, url: null, ocr: null, lineas: null, vuelta: null, cargando: false });
  return app.vivo.get(id);
}

async function cargarLineas(id) {
  const vivo = vivoDe(id);
  if (vivo.lineas || vivo.cargando) return;
  vivo.cargando = true;
  try {
    const datos = await api(`/api/camaras/${encodeURIComponent(id)}/lineas`);
    vivo.lineas = { total: datos.total, fps: datos.fps, trazas: datos.trazas, cinta: datos.cinta, votos: datos.votos };
    pedirDibujo();
  } catch { /* se reintenta con el próximo estado */ }
  vivo.cargando = false;
}

// La telemetría de cada cuadro también alimenta la línea de tiempo de su cámara.
function anotarEnLineas(vivo, tele) {
  const l = vivo.lineas;
  if (!l || tele.c < 0 || tele.c >= l.total) return;
  const traza = (l.trazas[tele.m] ??= new Array(l.total).fill(null));
  traza[tele.c] = tele.d.reduce((max, d) => Math.max(max, d[4]), 0);
  if (!tele.a) {
    l.cinta[tele.c] = { leyendo: 1, reposicionarse: 2, permitido: 3, denegado: 4, no_confiable: 5 }[tele.v?.e] ?? 0;
    if (tele.o?.texto) l.votos[tele.c] = tele.o.texto;
  }
}

function pedirDibujo() {
  if (app.dibujoPedido) return;
  app.dibujoPedido = true;
  requestAnimationFrame(() => { app.dibujoPedido = false; app.vista?.dibujar?.(); });
}

// ---------- En vivo: WebSocket ----------

function conectarEnVivo() {
  const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/ws`);
  ws.binaryType = "arraybuffer";
  app.ws = ws;
  ws.onopen = () => { app.conectado = true; pintarBarra(); };
  ws.onmessage = (m) => (typeof m.data === "string" ? recibirMensaje(JSON.parse(m.data)) : recibirCuadro(m.data));
  ws.onclose = (e) => {
    if (app.ws !== ws) return; // se cerró a propósito
    app.conectado = false;
    pintarBarra();
    if (e.code === 4401) return mostrarLogin("Tu sesión terminó: volvé a entrar.");
    setTimeout(() => app.usuario && app.ws === ws && conectarEnVivo(), 1500);
  };
}

function cerrarEnVivo() {
  const ws = app.ws;
  app.ws = null;
  app.conectado = false;
  ws?.close();
}

const decodificador = new TextDecoder();

// Cada cuadro: [1 byte: largo del id][id][4 bytes: largo de la telemetría][telemetría JSON][jpeg].
function recibirCuadro(buffer) {
  const datos = new Uint8Array(buffer);
  const largo = datos[0];
  const id = decodificador.decode(datos.subarray(1, 1 + largo));
  const largoTele = new DataView(buffer).getUint32(1 + largo);
  const tele = JSON.parse(decodificador.decode(datos.subarray(5 + largo, 5 + largo + largoTele)));
  const url = URL.createObjectURL(new Blob([datos.subarray(5 + largo + largoTele)], { type: "image/jpeg" }));
  const vivo = vivoDe(id);
  const anterior = vivo.url;
  vivo.url = url;
  vivo.tele = tele;
  if (tele.o) vivo.ocr = { ...tele.o, cuadro: tele.c };
  anotarEnLineas(vivo, tele);
  $$(`img[data-cam="${CSS.escape(id)}"]`).forEach((img) => {
    img.src = url;
    img.hidden = false;
    const espera = img.closest(".visor")?.querySelector(".espera");
    if (espera) espera.hidden = true;
  });
  app.vista?.alCuadro?.(id, tele);
  pedirDibujo();
  if (anterior) setTimeout(() => URL.revokeObjectURL(anterior), 2000);
}

function recibirMensaje(mensaje) {
  if (mensaje.tipo === "estado") {
    Object.assign(app, { camaras: mensaje.camaras, totales: mensaje.totales, registrados: mensaje.registrados });
    for (const camara of app.camaras) {
      const vivo = vivoDe(camara.id);
      if (!vivo.lineas) cargarLineas(camara.id);
      else if (vivo.vuelta !== null && vivo.vuelta !== camara.vuelta) {
        // Volvió a empezar el video: la cinta de estados y los votos son de la vuelta nueva.
        vivo.lineas.cinta = new Array(vivo.lineas.total).fill(0);
        vivo.lineas.votos = {};
      }
      vivo.vuelta = camara.vuelta;
    }
    pintarBarra();
    app.vista?.alEstado?.();
  } else if (mensaje.tipo === "evento") {
    const evento = mensaje.evento;
    if (evento.final) {
      app.eventos.unshift(evento);
      app.eventos.length = Math.min(app.eventos.length, 80);
    }
    app.vista?.alEvento?.(evento);
  }
}

// ---------- Login ----------

function mostrarLogin(mensaje = "") {
  cerrarEnVivo();
  app.usuario = null;
  clearInterval(app.reloj);
  // El nombre va en una chapa Mercosur, y abajo del formulario está la barrera: baja al cargar, niega con un
  // cabeceo si la clave está mal y se levanta para dejar pasar.
  $("#raiz").innerHTML = `
    <main class="login">
      <div class="login-centro">
        <h1 class="chapa mercosur gigante" aria-label="Garita"><span class="banda">REPÚBLICA ARGENTINA<i class="bandera"></i></span><span class="num">GARITA</span></h1>
        <p class="bajada">Control de acceso por patente para playas de estacionamiento</p>
        <form id="form-login" class="tarjeta-login">
          <label class="campo"><span>Usuario</span><input class="entrada" name="usuario" autocomplete="username" required autofocus></label>
          <label class="campo"><span>Clave</span><input class="entrada" name="clave" type="password" autocomplete="current-password" required></label>
          <p class="error" id="error-login" role="alert">${esc(mensaje)}</p>
          <button class="boton principal grande" type="submit">Entrar</button>
        </form>
        ${barreraGrandeSVG()}
        <p class="pie-login">Trabajo final de Visión por Computadora II, CEIA, FIUBA</p>
      </div>
    </main>`;
  const barrera = $(".barrera-grande");
  requestAnimationFrame(() => requestAnimationFrame(() => barrera.classList.remove("abierta")));
  $("#form-login").addEventListener("submit", async (e) => {
    e.preventDefault();
    let usuario;
    try {
      usuario = (await api("/api/sesion", { metodo: "POST", json: Object.fromEntries(new FormData(e.target)) })).usuario;
    } catch (error) {
      $("#error-login").textContent = error.message;
      barrera.classList.remove("negando");
      void barrera.getBoundingClientRect(); // para que la animación vuelva a empezar
      barrera.classList.add("negando");
      return;
    }
    $("#error-login").textContent = "";
    barrera.classList.add("abierta");
    $(".login").classList.add("pasando");
    const quieto = matchMedia("(prefers-reduced-motion: reduce)").matches;
    await new Promise((listo) => setTimeout(listo, quieto ? 0 : 800));
    app.usuario = usuario;
    try { await iniciarApp(); } catch (error) { mostrarLogin(error.message); }
  });
}

// ---------- Estructura y navegación ----------

const VISTAS = {
  sala: { titulo: "Sala", montar: (c, extra) => montarSala(c, extra) },
  registro: { titulo: "Registro", montar: (c) => montarRegistro(c) },
  laboratorio: { titulo: "Laboratorio", montar: (c) => montarLaboratorio(c) },
};

async function iniciarApp() {
  const estado = await api("/api/estado");
  Object.assign(app, { camaras: estado.camaras, totales: estado.totales, registrados: estado.registrados, eventos: estado.eventos, opciones: estado.opciones, ajustes: estado.ajustes });
  app.camaras.forEach((c) => cargarLineas(c.id));
  $("#raiz").innerHTML = `
    <header class="barra">
      <a class="marca" href="#/sala"><svg viewBox="0 0 32 20" aria-hidden="true"><rect x="1" y="1" width="30" height="18" rx="2" fill="#fbfbf7" stroke="#151515" stroke-width="1.5"/><rect x="1.75" y="1.75" width="28.5" height="4" fill="#1d3c8f"/><path d="M5.5 12.5h5M12.5 12.5h7M21.5 12.5h5" stroke="#151515" stroke-width="3"/></svg>Garita</a>
      <nav aria-label="Secciones">
        <a href="#/sala" data-vista="sala">Sala</a>
        <a href="#/registro" data-vista="registro">Registro</a>
        <a href="#/laboratorio" data-vista="laboratorio">Laboratorio</a>
      </nav>
      <div class="derecha">
        <span class="conexion" id="conexion" hidden></span>
        <span class="reloj" id="reloj"></span>
        <span class="usuario">${esc(app.usuario)}</span>
        <button class="boton chico" id="salir">Salir</button>
      </div>
    </header>
    <main class="contenido" id="contenido"></main>`;
  $("#salir").addEventListener("click", async () => {
    try { await api("/api/sesion", { metodo: "DELETE" }); } catch { /* igual se sale */ }
    location.hash = "";
    mostrarLogin();
  });
  clearInterval(app.reloj);
  const tic = () => { const r = $("#reloj"); if (r) r.textContent = new Date().toLocaleTimeString("es-AR", { hourCycle: "h23" }); };
  tic();
  app.reloj = setInterval(tic, 1000);
  window.onhashchange = ir;
  pintarBarra();
  ir();
  conectarEnVivo();
}

function ir() {
  if (!app.usuario) return;
  const [pedida, ...extra] = location.hash.replace(/^#\/?/, "").split("/");
  const clave = VISTAS[pedida] ? pedida : "sala";
  $$(".barra nav a").forEach((a) => (a.dataset.vista === clave ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")));
  document.title = `${VISTAS[clave].titulo} en Garita`;
  app.vista?.desmontar?.();
  const contenido = $("#contenido");
  contenido.innerHTML = "";
  app.vista = VISTAS[clave].montar(contenido, extra.map(decodeURIComponent)) ?? {};
  pedirDibujo();
}

// Solo se avisa cuando se corta la conexión con el servidor.
function pintarBarra() {
  const conexion = $("#conexion");
  if (!conexion) return;
  conexion.hidden = app.conectado;
  conexion.textContent = "Se cortó la conexión, reconectando";
}

function arrancar() {
  fetch("/api/sesion")
    .then((r) => (r.ok ? r.json() : Promise.reject()))
    .then((d) => { app.usuario = d.usuario; return iniciarApp(); })
    .catch(() => mostrarLogin());
}
