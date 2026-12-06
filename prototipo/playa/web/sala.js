/* Garita: la sala. A la izquierda, las cámaras (o una sola, inspeccionada); a la derecha, lo que pasó y la lista de
   autorizados. Todo se actualiza con lo que llega por el WebSocket (base.js). */
"use strict";

// ---------- Acciones sobre las cámaras ----------

const controlar = (id, accion, datos = {}) =>
  api(`/api/camaras/${encodeURIComponent(id)}/control`, { metodo: "POST", json: { accion, ...datos } }).catch((e) => avisar(e.message, "mal"));
const cambiarCamara = (id, cambios) =>
  api(`/api/camaras/${encodeURIComponent(id)}`, { metodo: "PATCH", json: cambios }).catch((e) => avisar(e.message, "mal"));
const camaraPorId = (id) => app.camaras.find((c) => c.id === id);

// Throttle sencillo: la última llamada siempre se hace.
function espaciar(funcion, ms) {
  let espera = null, pendiente = null;
  return (...args) => {
    pendiente = args;
    if (espera) return;
    funcion(...pendiente);
    pendiente = null;
    espera = setTimeout(function salir() {
      espera = null;
      if (pendiente) { funcion(...pendiente); pendiente = null; espera = setTimeout(salir, ms); }
    }, ms);
  };
}

// El umbral se puede arrastrar: mientras tanto se muestra el valor local, sin esperar al servidor.
function umbralDe(camara) {
  const local = vivoDe(camara.id).umbralLocal;
  return local ?? camara.modelo.umbral;
}
const enviarUmbral = espaciar((id, valor) => cambiarCamara(id, { umbral: valor }), 180);

// ---------- Cajas sobre el video ----------

function dibujarCajas(svg, tele, zoom = 1) {
  if (!svg || !tele) return;
  svg.setAttribute("viewBox", `0 0 ${tele.w} ${tele.h}`);
  // Píxeles de pantalla por píxel del video: así las etiquetas miden lo mismo con cualquier zoom.
  const k = (Math.min(svg.clientWidth / tele.w, svg.clientHeight / tele.h) || 1) * zoom;
  const letra = 12 / k, aire = 3 / k, altoEtiqueta = letra + 2 * aire;
  const etiqueta = (x, y, texto, fondo, colorTexto = "#141414") => {
    const ancho = texto.length * letra * 0.56 + 2 * aire;
    const arriba = Math.max(0, y - altoEtiqueta);
    return `<rect x="${x}" y="${arriba}" width="${ancho}" height="${altoEtiqueta}" style="fill:${fondo};stroke:none"/>` +
      `<text x="${x + aire}" y="${arriba + altoEtiqueta - aire * 1.4}" font-size="${letra}" fill="${colorTexto}">${esc(texto)}</text>`;
  };
  let partes = "";
  // Comparando: las cajas de los otros detectores, cada una con el color de su modelo. Suelen caer en el mismo
  // lugar que la de la cámara, así que sus etiquetas se apilan por encima.
  Object.entries(tele.x ?? {}).forEach(([clave, otro], i) => {
    for (const [x1, y1, x2, y2, conf] of otro.d) {
      if (conf < otro.u) continue;
      partes += `<rect x="${x1}" y="${y1}" width="${x2 - x1}" height="${y2 - y1}" style="stroke:${HEX[clave]};stroke-width:1.5;stroke-dasharray:6 2"/>`;
      partes += etiqueta(x1, y1 - (i + 1) * (altoEtiqueta + aire), `${CORTO[clave]} ${numero(conf)}`, HEX[clave]);
    }
  });
  {
    for (const [x1, y1, x2, y2, conf, aceptada, idVehiculo] of tele.d) {
      if (!aceptada) {
        partes += `<rect x="${x1}" y="${y1}" width="${x2 - x1}" height="${y2 - y1}" style="stroke:${HEX.descartada};stroke-width:1.2;stroke-dasharray:4 3;opacity:.75"/>`;
        partes += `<text x="${x1}" y="${y2 + letra}" font-size="${letra}" fill="${HEX.descartada}">${numero(conf)}</text>`;
        continue;
      }
      const v = tele.v && tele.v.id === idVehiculo ? tele.v : null;
      const color = v ? HEX[v.e] : HEX.chapa;
      partes += `<rect x="${x1}" y="${y1}" width="${x2 - x1}" height="${y2 - y1}" style="stroke:${color};stroke-width:2"/>`;
      let texto = tele.x ? `${CORTO[tele.m]} ${numero(conf)}` : numero(conf);
      if (v?.p) texto += `  ${v.p}${["permitido", "denegado"].includes(v.e) ? "" : `  ${v.votos[v.p] ?? 0}/${v.vm}`}`;
      partes += etiqueta(x1, y1, texto, color);
    }
  }
  svg.innerHTML = partes;
}

// ---------- La traza de confianza ----------
// Eje x: los cuadros del video. Eje y: la confianza más alta del detector en ese cuadro. La línea azul es el umbral.
// Abajo, la cinta con el estado del vehículo en cada cuadro de esta vuelta.

function geometriaTraza(canvas, grande) {
  const ancho = canvas.clientWidth, alto = canvas.clientHeight;
  const cinta = grande ? 9 : 5;
  return { ancho, alto, cinta, arriba: grande ? 22 : 7, abajo: alto - cinta - (grande ? 6 : 3) };
}

function dibujarTraza(canvas, camara, grande = false) {
  const vivo = vivoDe(camara.id);
  const l = vivo.lineas;
  const g = geometriaTraza(canvas, grande);
  if (!g.ancho) return;
  const dpr = window.devicePixelRatio || 1;
  if (canvas.width !== Math.round(g.ancho * dpr) || canvas.height !== Math.round(g.alto * dpr)) {
    canvas.width = Math.round(g.ancho * dpr);
    canvas.height = Math.round(g.alto * dpr);
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, g.ancho, g.alto);
  if (!l) return;
  const total = l.total;
  const x = (c) => ((c + 0.5) / total) * g.ancho;
  const y = (v) => g.arriba + (1 - v) * (g.abajo - g.arriba);

  if (grande) {
    ctx.strokeStyle = "rgba(255,255,255,0.07)";
    ctx.lineWidth = 1;
    for (const v of [0, 0.5, 1]) { ctx.beginPath(); ctx.moveTo(0, Math.round(y(v)) + 0.5); ctx.lineTo(g.ancho, Math.round(y(v)) + 0.5); ctx.stroke(); }
  }

  const linea = (valores, color, alfa, grosor) => {
    if (!valores) return;
    ctx.strokeStyle = color;
    ctx.globalAlpha = alfa;
    ctx.lineWidth = grosor;
    ctx.lineJoin = "round";
    ctx.beginPath();
    let ultimo = -99;
    for (let c = 0; c < total; c++) {
      const v = valores[c];
      if (v == null) continue;
      if (c - ultimo > 6) ctx.moveTo(x(c), y(v)); else ctx.lineTo(x(c), y(v));
      ultimo = c;
    }
    ctx.stroke();
    ctx.globalAlpha = 1;
  };
  const modelo = camara.modelo.detector;
  for (const [clave, valores] of Object.entries(l.trazas)) if (clave !== modelo) linea(valores, HEX[clave] ?? "#999", 0.4, 1.2);
  linea(l.trazas[modelo], HEX[modelo] ?? HEX.chapa, 1, grande ? 2 : 1.5);

  // El umbral: lo que está arriba de esta línea cuenta como patente.
  const umbral = umbralDe(camara);
  const yu = Math.round(y(umbral)) + 0.5;
  ctx.strokeStyle = HEX.mercosur;
  ctx.lineWidth = 1.5;
  ctx.beginPath(); ctx.moveTo(0, yu); ctx.lineTo(g.ancho, yu); ctx.stroke();
  ctx.font = `600 ${grande ? 12 : 11}px "Avenir Next Condensed", "Avenir Next", sans-serif`;
  const textoUmbral = `umbral ${numero(umbral)}`;
  const anchoTexto = ctx.measureText(textoUmbral).width + 10;
  const yTexto = Math.min(Math.max(yu - 8, 0), g.alto - g.cinta - 16);
  ctx.fillStyle = HEX.mercosur;
  ctx.fillRect(g.ancho - anchoTexto, yTexto, anchoTexto, 15);
  ctx.fillStyle = "#fff";
  ctx.fillText(textoUmbral, g.ancho - anchoTexto + 5, yTexto + 11.5);

  // La cinta de estados y las lecturas que votaron.
  const paso = Math.max(1, g.ancho / total);
  for (let c = 0; c < total; c++) {
    const estado = CODIGO_ESTADO[l.cinta[c]];
    if (!estado) continue;
    ctx.fillStyle = HEX[estado];
    ctx.fillRect(x(c) - paso / 2, g.alto - g.cinta, paso + 0.5, g.cinta);
  }
  ctx.fillStyle = HEX.chapa;
  for (const c of Object.keys(l.votos)) ctx.fillRect(x(Number(c)) - 0.75, g.alto - g.cinta - (grande ? 5 : 3), 1.5, grande ? 5 : 3);

  // Dónde está el video ahora.
  const actual = vivo.tele?.c ?? camara.cuadro;
  if (actual >= 0) {
    ctx.fillStyle = "rgba(255,255,255,0.9)";
    ctx.fillRect(Math.round(x(actual)) - 0.5, 0, 1, g.alto);
  }

  if (grande) {
    let xl = 6;
    for (const clave of Object.keys(l.trazas).sort((a, b) => (a === modelo ? -1 : b === modelo ? 1 : 0))) {
      ctx.fillStyle = HEX[clave] ?? "#999";
      ctx.globalAlpha = clave === modelo ? 1 : 0.55;
      ctx.fillRect(xl, 7, 10, 3);
      ctx.fillText(CORTO[clave] ?? clave, xl + 14, 13);
      xl += ctx.measureText(CORTO[clave] ?? clave).width + 30;
    }
    ctx.globalAlpha = 1;
  }
}

// Arrastrar la línea azul cambia el umbral de la cámara; en la línea de tiempo grande, arrastrar en otro lado
// mueve el video a ese cuadro.
function conectarTraza(canvas, idCamara, { grande = false, alTocar = null } = {}) {
  let modo = null;
  const valorEn = (evento) => {
    const r = canvas.getBoundingClientRect();
    const g = geometriaTraza(canvas, grande);
    const camara = camaraPorId(idCamara);
    const yu = g.arriba + (1 - umbralDe(camara)) * (g.abajo - g.arriba);
    const px = evento.clientX - r.left, py = evento.clientY - r.top;
    const v = 1 - (py - g.arriba) / (g.abajo - g.arriba);
    const total = vivoDe(idCamara).lineas?.total ?? camara.total;
    return { cerca: Math.abs(py - yu) < 8, umbral: Math.round(Math.min(0.95, Math.max(0.1, v)) * 100) / 100, cuadro: Math.floor((px / r.width) * total) };
  };
  const buscar = espaciar((cuadro) => controlar(idCamara, "ir", { cuadro }), 90);
  canvas.addEventListener("pointermove", (e) => {
    const p = valorEn(e);
    if (modo === "umbral") {
      vivoDe(idCamara).umbralLocal = p.umbral;
      enviarUmbral(idCamara, p.umbral);
      pedirDibujo();
    } else if (modo === "buscar") {
      buscar(p.cuadro);
    } else {
      canvas.style.cursor = p.cerca ? "ns-resize" : grande ? "col-resize" : "pointer";
    }
  });
  canvas.addEventListener("pointerdown", (e) => {
    const p = valorEn(e);
    if (p.cerca) modo = "umbral";
    else if (grande) { modo = "buscar"; controlar(idCamara, "pausa"); buscar(p.cuadro); }
    else return alTocar?.();
    canvas.setPointerCapture(e.pointerId);
  });
  const soltar = () => {
    if (modo === "umbral") setTimeout(() => { vivoDe(idCamara).umbralLocal = null; pedirDibujo(); }, 1200);
    modo = null;
  };
  canvas.addEventListener("pointerup", soltar);
  canvas.addEventListener("pointercancel", soltar);
}

// ---------- La barrera (el dibujo está en base.js) ----------

function pintarBarrera(contenedor, abierta) {
  const barrera = $(".barrera", contenedor);
  if (!barrera) return;
  barrera.classList.toggle("abierta", !!abierta);
  barrera.setAttribute("aria-label", abierta ? "Barrera abierta" : "Barrera cerrada");
}

function textoQuien(c) {
  if (c.titular) return `<strong>${esc(c.titular)}</strong>${c.suspendido ? ", acceso suspendido" : ""}`;
  if (c.estado === "denegado") return "No está autorizada";
  if (c.estado === "no_confiable") return "Se fue sin una lectura confiable";
  if (c.estado === "leyendo" && c.patente) return `${c.votos} de ${c.votos_minimos} lecturas iguales`;
  return "";
}

// ---------- El muro de cámaras ----------

function tarjetaHTML(c) {
  const vivo = vivoDe(c.id);
  const n = numeroDe(c.id);
  return `
    <article class="camara" data-id="${esc(c.id)}">
      <header class="camara-cabeza">
        <span class="numero-camara">Cámara ${n}</span>
        ${c.nombre === `Cámara ${n}` ? "" : `<h2 title="${esc(c.nombre)}">${esc(c.nombre)}</h2>`}
        <span class="modelo" style="--c:${HEX[c.modelo.detector]}" data-campo="modelo"></span>
      </header>
      <div class="visor" data-accion="abrir" title="Abrir el inspector">
        <div class="lienzo"><img data-cam="${esc(c.id)}" alt="Video de ${esc(c.nombre)}" ${vivo.url ? `src="${vivo.url}"` : "hidden"}><svg data-cajas></svg></div>
        <div class="espera" ${vivo.url ? "hidden" : ""}>Conectando con la cámara</div>
        <span class="sobre izq" data-campo="cuadro"></span>
        <span class="sobre der" data-campo="fps"></span>
        <div class="mensaje" data-campo="mensaje"></div>
      </div>
      <canvas class="traza" data-traza title="Confianza del detector a lo largo del video. Arrastrá la línea azul para cambiar el umbral."></canvas>
      <footer class="camara-pie">
        <div class="lectura"><span data-campo="chapa"></span><span class="quien" data-campo="quien"></span></div>
        <div class="acciones">
          <button class="boton icono" data-accion="pausa"></button>
          ${barreraSVG()}
        </div>
      </footer>
    </article>`;
}

function pintarTarjeta(tarjeta, c) {
  const campo = (nombre) => $(`[data-campo="${nombre}"]`, tarjeta);
  tarjeta.dataset.estado = c.estado;
  campo("modelo").innerHTML = `<i></i>${esc(CORTO[c.modelo.detector])}, umbral ${numero(umbralDe(c))}`;
  campo("cuadro").innerHTML = c.pausado ? `<span class="pausa-marca">En pausa, cuadro ${entero(c.cuadro)}</span>` : `cuadro ${entero(Math.max(0, c.cuadro))}`;
  campo("fps").textContent = c.pausado ? "" : `${numero(c.fps, 1)} por segundo`;
  const mensaje = campo("mensaje");
  mensaje.textContent = c.mensaje;
  mensaje.style.setProperty("--c", COLOR_ESTADO[c.estado] ?? "var(--texto-3)");
  const clave = `${c.patente}|${c.formato}`;
  if (campo("chapa").dataset.clave !== clave) {
    campo("chapa").dataset.clave = clave;
    campo("chapa").innerHTML = chapa(c.patente, c.formato, "chica");
  }
  campo("quien").innerHTML = textoQuien(c);
  const pausa = $('[data-accion="pausa"]', tarjeta);
  pausa.innerHTML = c.pausado ? ICONOS.reproducir : ICONOS.pausa;
  pausa.title = c.pausado ? "Seguir" : "Pausar";
  pausa.setAttribute("aria-label", pausa.title);
  pintarBarrera(tarjeta, c.barrera_abierta);
}

// ---------- El inspector de una cámara ----------
// Ocupa justo la ventana, sin scroll: el video toma el alto que sobra y el panel de la derecha no crece. Si la
// ventana es baja (zoom del navegador), el panel muestra una cosa por vez con dos pestañas: el detector, y el OCR
// con lo que lee (ver estilos.css).

const maxima = (detecciones) => detecciones.reduce((m, d) => Math.max(m, d[4]), 0);

function montarInspector(principal, id) {
  const c0 = camaraPorId(id);
  if (!c0) { location.hash = "#/sala"; return null; }
  const vivo = vivoDe(id);
  principal.innerHTML = `
    <div class="inspector">
      <div class="inspector-cabeza">
        <a class="boton" href="#/sala" title="Volver a la sala (Esc)">${ICONOS.volver}Sala</a>
        <nav class="cambiar-camara" aria-label="Cámaras"><span>Cámara</span><div class="grupo" id="otras-camaras"></div></nav>
        <input class="entrada nombre-camara" id="nombre-camara" value="${esc(c0.nombre)}" maxlength="40" aria-label="Nombre de la cámara" title="Cambiar el nombre">
        <span class="archivo" data-campo="video"></span>
        <button class="boton peligro" id="quitar-camara">Quitar cámara</button>
      </div>
      <div class="mesa">
        <div class="pantalla">
          <div class="herramientas" role="toolbar" aria-label="Herramientas del visor">
            <button class="boton" id="comparar" title="Correr los tres detectores en cada cuadro (tecla C)">Comparar modelos</button>
            <span class="separador"></span>
            <button class="boton icono" data-zoom="menos" title="Alejar (tecla -)" aria-label="Alejar">${ICONOS.menos}</button>
            <span class="zoom-valor numeros" data-campo="zoom">1×</span>
            <button class="boton icono" data-zoom="mas" title="Acercar (tecla +)" aria-label="Acercar">${ICONOS.mas}</button>
            <button class="boton" data-zoom="ajustar" title="Ver el cuadro entero (tecla 0)">Ajustar</button>
            <button class="boton" data-zoom="seguir" title="Seguir la patente con el zoom (tecla F)">Seguir la patente</button>
          </div>
          <div class="visor" id="visor">
            <div class="lienzo" id="lienzo"><img data-cam="${esc(id)}" alt="Video de ${esc(c0.nombre)}" ${vivo.url ? `src="${vivo.url}"` : "hidden"}><svg data-cajas></svg></div>
            <div class="espera" ${vivo.url ? "hidden" : ""}>Conectando con la cámara</div>
            <div class="mensaje" data-campo="mensaje"></div>
          </div>
          <div class="transporte">
            <button class="boton icono" data-control="inicio" title="Ir al principio" aria-label="Ir al principio">${ICONOS.inicio}</button>
            <button class="boton icono" data-control="anterior" title="Cuadro anterior (flecha izquierda)" aria-label="Cuadro anterior">${ICONOS.anterior}</button>
            <button class="boton icono grande" data-control="reproducir" id="reproducir"></button>
            <button class="boton icono" data-control="siguiente" title="Cuadro siguiente (flecha derecha)" aria-label="Cuadro siguiente">${ICONOS.siguiente}</button>
            <span class="tiempo" data-campo="tiempo"></span>
            <div class="grupo empuje" id="velocidades" role="group" aria-label="Velocidad">
              ${[0.25, 0.5, 1, 2].map((v) => `<button class="boton" data-velocidad="${v}">${{ 0.25: "¼×", 0.5: "½×", 1: "1×", 2: "2×" }[v]}</button>`).join("")}
            </div>
          </div>
          <canvas class="linea-tiempo" id="linea-tiempo" title="Hacé clic o arrastrá para ir a un cuadro. Arrastrá la línea azul para cambiar el umbral."></canvas>
        </div>
        <aside class="ficha" id="ficha" data-pestana="detector">
          <div class="pestanas" role="tablist" aria-label="Qué mirar">
            <button role="tab" data-pestana="detector" aria-selected="true">Detector</button>
            <button role="tab" data-pestana="lectura" aria-selected="false">OCR y votos</button>
          </div>
          <section data-panel="detector">
            <div class="titulo"><h3>Detector</h3><span data-campo="comparando"></span></div>
            <div class="modelos-vivo" id="modelos-vivo" role="group" aria-label="Detector de esta cámara">
              ${app.opciones.detectores.map((d) => `
                <button class="modelo-fila" data-usar="${d.clave}" style="--c:${HEX[d.clave] ?? "#999"}" ${d.disponible ? "" : "disabled"}>
                  <span class="nombre"><i></i>${esc(CORTO[d.clave] ?? d.nombre)}</span>
                  <span class="numeros valor"></span>
                  <span class="numeros ms"></span>
                  <span class="etiqueta"></span>
                  <span class="medidor"><b></b><u></u></span>
                </button>`).join("")}
            </div>
            <div class="umbral">
              <div class="fila"><label for="umbral">Umbral <output id="valor-umbral"></output></label><span id="umbral-validacion"></span></div>
              <input type="range" id="umbral" min="0.10" max="0.95" step="0.01">
            </div>
          </section>
          <section class="panel-ocr" data-panel="lectura">
            <div class="titulo"><h3>OCR</h3></div>
            <div class="grupo ancho" id="ocr" role="group" aria-label="Motor de OCR">
              ${app.opciones.ocrs.map((o) => `<button class="boton" data-ocr="${o.clave}">${esc(o.nombre)}</button>`).join("")}
            </div>
            <select class="entrada" id="modelo-fast" aria-label="Modelo de fast-plate-ocr">${app.opciones.modelos_fast.map((m) => `<option>${esc(m)}</option>`).join("")}</select>
          </section>
          <section class="panel-lectura" data-panel="lectura">
            <div class="titulo"><h3>Lo que lee el OCR</h3><span class="numeros" data-campo="cuadro-ocr"></span></div>
            <div class="lupa" id="lupa"></div>
            <div class="leyo" id="lectura-ocr"></div>
            <div class="votos" id="votos"></div>
          </section>
        </aside>
      </div>
    </div>`;

  // --- Zoom y arrastre sobre el video ---
  const visor = $("#visor"), lienzo = $("#lienzo");
  const zoom = { s: 1, x: 0, y: 0, seguir: false };
  const limitar = () => {
    const w = visor.clientWidth, h = visor.clientHeight;
    zoom.s = Math.min(8, Math.max(1, zoom.s));
    zoom.x = Math.min(0, Math.max(w - w * zoom.s, zoom.x));
    zoom.y = Math.min(0, Math.max(h - h * zoom.s, zoom.y));
  };
  const redibujar = () => dibujarCajas($("svg", lienzo), vivo.tele, zoom.s);
  const aplicarZoom = () => {
    limitar();
    lienzo.style.transform = `translate(${zoom.x}px, ${zoom.y}px) scale(${zoom.s})`;
    lienzo.classList.toggle("siguiendo", zoom.seguir);
    visor.classList.toggle("zoom", zoom.s > 1);
    $('[data-campo="zoom"]').textContent = `${numero(zoom.s, zoom.s % 1 ? 1 : 0)}×`;
    $('[data-zoom="seguir"]').setAttribute("aria-pressed", String(zoom.seguir));
    redibujar();
  };
  const acercar = (factor, cx = visor.clientWidth / 2, cy = visor.clientHeight / 2) => {
    const s = Math.min(8, Math.max(1, zoom.s * factor));
    zoom.x = cx - ((cx - zoom.x) * s) / zoom.s;
    zoom.y = cy - ((cy - zoom.y) * s) / zoom.s;
    zoom.s = s;
    aplicarZoom();
  };
  // Seguir la patente: centra la caja del vehículo y la agranda hasta un tercio del ancho del visor.
  const seguirPatente = (tele) => {
    const cajas = tele.d.filter((d) => d[5]);
    if (!cajas.length) return;
    const [x1, y1, x2, y2] = cajas.reduce((a, b) => (b[2] - b[0] > a[2] - a[0] ? b : a));
    const w = visor.clientWidth, h = visor.clientHeight;
    const k = Math.min(w / tele.w, h / tele.h);
    const ox = (w - tele.w * k) / 2, oy = (h - tele.h * k) / 2;
    zoom.s = Math.min(5, Math.max(1.5, (0.33 * w) / ((x2 - x1) * k)));
    zoom.x = w / 2 - (ox + ((x1 + x2) / 2) * k) * zoom.s;
    zoom.y = h / 2 - (oy + ((y1 + y2) / 2) * k) * zoom.s;
    aplicarZoom();
  };
  visor.addEventListener("wheel", (e) => {
    e.preventDefault();
    zoom.seguir = false;
    const r = visor.getBoundingClientRect();
    acercar(e.deltaY < 0 ? 1.18 : 1 / 1.18, e.clientX - r.left, e.clientY - r.top);
  }, { passive: false });
  let arrastre = null;
  visor.addEventListener("pointerdown", (e) => {
    if (zoom.s <= 1) return;
    arrastre = { x: e.clientX - zoom.x, y: e.clientY - zoom.y };
    zoom.seguir = false;
    visor.classList.add("arrastrando");
    visor.setPointerCapture(e.pointerId);
  });
  visor.addEventListener("pointermove", (e) => {
    if (!arrastre) return;
    zoom.x = e.clientX - arrastre.x;
    zoom.y = e.clientY - arrastre.y;
    aplicarZoom();
  });
  const soltar = () => { arrastre = null; visor.classList.remove("arrastrando"); };
  visor.addEventListener("pointerup", soltar);
  visor.addEventListener("pointercancel", soltar);
  visor.addEventListener("dblclick", (e) => {
    const r = visor.getBoundingClientRect();
    if (zoom.s > 1) { zoom.s = 1; zoom.x = zoom.y = 0; aplicarZoom(); } else acercar(3, e.clientX - r.left, e.clientY - r.top);
  });
  $$("[data-zoom]").forEach((b) => b.addEventListener("click", () => {
    const accion = b.dataset.zoom;
    if (accion === "mas") acercar(1.5);
    if (accion === "menos") { zoom.seguir = false; acercar(1 / 1.5); }
    if (accion === "ajustar") { zoom.seguir = false; zoom.s = 1; zoom.x = zoom.y = 0; aplicarZoom(); }
    if (accion === "seguir") { zoom.seguir = !zoom.seguir; if (zoom.seguir && vivo.tele) seguirPatente(vivo.tele); else aplicarZoom(); }
  }));
  // Si cambia el tamaño de la ventana (o el zoom del navegador), el video se vuelve a encuadrar.
  const alCambiarTamano = () => { limitar(); aplicarZoom(); pedirDibujo(); };
  window.addEventListener("resize", alCambiarTamano);

  // --- Reproducción y comparación ---
  const transporte = {
    inicio: () => controlar(id, "ir", { cuadro: 0 }),
    anterior: () => controlar(id, "paso", { cuadros: -1 }),
    siguiente: () => controlar(id, "paso", { cuadros: 1 }),
    reproducir: () => controlar(id, camaraPorId(id)?.pausado ? "reanudar" : "pausa"),
  };
  const alternarComparar = () => controlar(id, "comparar", { activo: !camaraPorId(id)?.comparando });
  $$("[data-control]").forEach((b) => b.addEventListener("click", () => transporte[b.dataset.control]()));
  $$("[data-velocidad]").forEach((b) => b.addEventListener("click", () => controlar(id, "velocidad", { velocidad: Number(b.dataset.velocidad) })));
  $("#comparar").addEventListener("click", alternarComparar);
  const teclas = (e) => {
    if (e.target.closest("input, select, textarea, dialog") || e.metaKey || e.ctrlKey || e.altKey) return;
    const acciones = {
      " ": transporte.reproducir, ArrowLeft: transporte.anterior, ArrowRight: transporte.siguiente, Home: transporte.inicio,
      "+": () => acercar(1.5), "=": () => acercar(1.5), "-": () => acercar(1 / 1.5), c: alternarComparar,
      0: () => $('[data-zoom="ajustar"]').click(), f: () => $('[data-zoom="seguir"]').click(), Escape: () => { location.hash = "#/sala"; },
    };
    const accion = acciones[e.key];
    if (accion) { e.preventDefault(); accion(); }
  };
  document.addEventListener("keydown", teclas);
  conectarTraza($("#linea-tiempo"), id, { grande: true });

  // --- Pestañas del panel (solo se ven con la ventana baja) ---
  const ficha = $("#ficha");
  $(".pestanas", ficha).addEventListener("click", (e) => {
    const pestana = e.target.closest("[data-pestana]")?.dataset.pestana;
    if (!pestana) return;
    ficha.dataset.pestana = pestana;
    $$(".pestanas [role=tab]", ficha).forEach((b) => b.setAttribute("aria-selected", String(b.dataset.pestana === pestana)));
  });

  // --- Modelo de la cámara ---
  const fast = $("#modelo-fast"), umbral = $("#umbral");
  $("#modelos-vivo").addEventListener("click", (e) => {
    const fila = e.target.closest("[data-usar]");
    if (fila && !fila.classList.contains("propio")) cambiarCamara(id, { detector: fila.dataset.usar, umbral: null });
  });
  $("#ocr").addEventListener("click", (e) => {
    const boton = e.target.closest("[data-ocr]");
    if (boton) cambiarCamara(id, { ocr: boton.dataset.ocr });
  });
  fast.addEventListener("change", () => cambiarCamara(id, { modelo_fast: fast.value }));
  umbral.addEventListener("input", () => {
    const valor = Number(umbral.value);
    vivo.umbralLocal = valor;
    $("#valor-umbral").textContent = numero(valor);
    enviarUmbral(id, valor);
    pedirDibujo();
  });
  umbral.addEventListener("change", () => setTimeout(() => { vivo.umbralLocal = null; }, 1200));
  $("#umbral-validacion").addEventListener("click", (e) => { if (e.target.closest("button")) cambiarCamara(id, { umbral: null }); });
  $("#nombre-camara").addEventListener("change", (e) => cambiarCamara(id, { nombre: e.target.value }));
  $("#nombre-camara").addEventListener("keydown", (e) => { if (e.key === "Enter") e.target.blur(); });
  let confirmar = 0;
  $("#quitar-camara").addEventListener("click", async (e) => {
    if (Date.now() - confirmar > 3000) {
      confirmar = Date.now();
      e.target.textContent = "Confirmá: quitar";
      setTimeout(() => { if ($("#quitar-camara")) $("#quitar-camara").textContent = "Quitar cámara"; }, 3000);
      return;
    }
    try {
      await api(`/api/camaras/${encodeURIComponent(id)}`, { metodo: "DELETE" });
      avisar("Se quitó la cámara. El video sigue en la carpeta videos.");
      location.hash = "#/sala";
    } catch (error) { avisar(error.message, "mal"); }
  });

  // --- Lo que se repinta ---
  let firmaCamaras = null, claveValidacion = null;
  const pintarFicha = () => {
    const c = camaraPorId(id);
    if (!c) return;
    const firma = app.camaras.map((o) => o.id).join();
    if (firma !== firmaCamaras) {
      firmaCamaras = firma;
      $("#otras-camaras").innerHTML = app.camaras.map((o, i) =>
        `<a class="boton" href="#/sala/${encodeURIComponent(o.id)}" title="${esc(o.nombre)}" ${o.id === id ? 'aria-current="page"' : ""}>${i + 1}</a>`).join("");
    }
    if (document.activeElement !== $("#nombre-camara")) $("#nombre-camara").value = c.nombre;
    const video = $('[data-campo="video"]');
    video.textContent = `${c.video}, ${numero(c.info.segundos, 1)} s`;
    video.title = c.video;
    const reproducir = $("#reproducir");
    reproducir.innerHTML = c.pausado ? ICONOS.reproducir : ICONOS.pausa;
    reproducir.title = c.pausado ? "Seguir (barra espaciadora)" : "Pausar (barra espaciadora)";
    reproducir.setAttribute("aria-label", c.pausado ? "Seguir" : "Pausar");
    $$("[data-velocidad]").forEach((b) => b.setAttribute("aria-pressed", String(Number(b.dataset.velocidad) === c.velocidad)));
    $("#comparar").setAttribute("aria-pressed", String(!!c.comparando));
    const tele = vivo.tele;
    const cuadro = tele?.c ?? c.cuadro;
    $('[data-campo="tiempo"]').innerHTML = `${tiempoVideo(cuadro, c.info.fps)} <small>cuadro ${entero(Math.max(0, cuadro))} de ${entero(c.total)}${c.pausado ? "" : `, ${numero(c.fps, 1)} por segundo`}</small>`;
    const mensaje = $('[data-campo="mensaje"]');
    mensaje.textContent = c.mensaje;
    mensaje.style.setProperty("--c", COLOR_ESTADO[c.estado] ?? "var(--texto-3)");
    $$("[data-ocr]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.ocr === c.ocr)));
    // El menú se actualiza solo cuando cambia el valor en el servidor: así no pisa lo que se está eligiendo.
    if (fast.dataset.servidor !== c.modelo_fast) { fast.dataset.servidor = c.modelo_fast; fast.value = c.modelo_fast; }
    fast.hidden = c.ocr !== "fast_plate";
    if (vivo.umbralLocal == null) {
      umbral.value = c.modelo.umbral;
      $("#valor-umbral").textContent = numero(c.modelo.umbral);
    }
    umbral.setAttribute("aria-label", `Umbral de ${CORTO[c.modelo.detector] ?? c.modelo.detector}`);
    const deValidacion = c.umbral == null;
    const clave = `${deValidacion}|${c.modelo.umbral_validacion}`;
    if (clave !== claveValidacion) {
      claveValidacion = clave;
      $("#umbral-validacion").innerHTML = deValidacion
        ? `<span class="muy-tenue">El elegido con validación</span>`
        : `<button class="boton chico" title="El umbral elegido con validación para este detector">Volver a ${numero(c.modelo.umbral_validacion)}</button>`;
    }
  };

  // Una fila por detector: su confianza más alta en este cuadro contra su umbral, y cuánto tardó. La fila de la
  // cámara usa su umbral; las otras, el de validación de cada una. Sin comparar, solo corre el de la cámara.
  const pintarModelos = () => {
    const c = camaraPorId(id);
    if (!c) return;
    const tele = vivo.tele;
    const datos = {};
    if (tele) {
      datos[tele.m] = { conf: maxima(tele.d), umbral: tele.m === c.modelo.detector ? umbralDe(c) : tele.u, ms: tele.ms[0] };
      for (const [clave, x] of Object.entries(tele.x ?? {})) datos[clave] = { conf: maxima(x.d), umbral: x.u, ms: x.ms };
    }
    const comparando = !!(c.comparando && tele?.x);
    $('[data-campo="comparando"]').textContent = comparando ? "Los tres, en vivo" : "Tecla C para comparar";
    for (const fila of $$(".modelo-fila")) {
      const clave = fila.dataset.usar, d = datos[clave], propio = clave === c.modelo.detector;
      const opcion = app.opciones.detectores.find((o) => o.clave === clave);
      fila.classList.toggle("propio", propio);
      fila.classList.toggle("apagado", !d);
      fila.setAttribute("aria-pressed", String(propio));
      fila.title = propio ? "El detector de esta cámara" : opcion?.disponible ? `Usar ${CORTO[clave]} en esta cámara` : "Faltan sus pesos: los genera su notebook";
      $(".valor", fila).textContent = d ? numero(d.conf) : "—";
      $(".valor", fila).classList.toggle("pasa", !!d && d.conf >= d.umbral);
      $(".ms", fila).textContent = d ? `${entero(Math.round(d.ms))} ms` : "";
      $(".etiqueta", fila).textContent = !opcion?.disponible ? "Sin pesos" : propio ? "En uso" : "Usar";
      $(".medidor b", fila).style.width = `${d ? Math.round(d.conf * 100) : 0}%`;
      const u = d?.umbral ?? (propio ? umbralDe(c) : opcion?.umbral_validacion);
      $(".medidor u", fila).style.left = `${Math.round((u ?? 0) * 100)}%`;
      $(".medidor u", fila).hidden = u == null;
    }
  };

  const pintarLectura = () => {
    const tele = vivo.tele, o = vivo.ocr, v = tele?.v;
    const anchoMinimo = app.ajustes?.ancho_minimo ?? 40;
    const cuadroOcr = $('[data-campo="cuadro-ocr"]');
    if (o) {
      const minima = app.ajustes?.confianza_minima ?? 0.5;
      const vota = o.texto ? (o.c >= minima ? "Vota." : `No vota: la mínima es ${numero(minima)}.`) : "No tiene formato argentino: no vota.";
      cuadroOcr.textContent = o.cuadro === tele?.c ? `cuadro ${entero(o.cuadro)}` : `última, cuadro ${entero(o.cuadro)}`;
      $("#lupa").innerHTML = `<img src="${esc(o.img)}" alt="Recorte que recibe el OCR">`;
      $("#lectura-ocr").innerHTML = `${o.texto ? chapa(o.texto, o.formato, "chica") : chapa(null, null, "chica")}
        <div><strong class="numeros">${esc(o.crudo || "nada")}</strong> con ${numero(o.c)}<small>${vota} Recorte de ${entero(o.w)} × ${entero(o.h)} px.</small></div>`;
    } else {
      cuadroOcr.textContent = "";
      $("#lupa").innerHTML = v && v.ancho < anchoMinimo
        ? `<p>La patente mide ${entero(v.ancho)} px de ancho. Hasta los ${entero(anchoMinimo)} px no se lee: la cámara pide que se acerque.</p>`
        : `<p>Cuando el OCR lea una patente, acá se ve el recorte tal como lo recibe.</p>`;
      $("#lectura-ocr").innerHTML = "";
    }
    if (v && Object.keys(v.votos).length) {
      const lideres = Object.entries(v.votos).sort((a, b) => b[1] - a[1]).slice(0, 3);
      $("#votos").innerHTML = lideres.map(([texto, n]) => `
        <div class="voto">${chapa(texto, null, "chica")}<span class="barra-voto"><i style="width:${Math.min(100, (100 * n) / v.vm)}%"></i></span><span class="numeros">${n} de ${v.vm}</span></div>`).join("") +
        `<p class="nota">${["permitido", "denegado"].includes(v.e) ? `Decidido: ${ESTADOS[v.e].toLowerCase()}. El OCR ya no se corre para este vehículo.` : `Se decide con ${v.vm} lecturas iguales.`}</p>`;
    } else {
      $("#votos").innerHTML = `<p class="nota">${v ? "Todavía no votó ninguna lectura." : "No hay un vehículo en escena."}</p>`;
    }
  };

  pintarFicha();
  pintarModelos();
  pintarLectura();
  aplicarZoom();
  return {
    alEstado: () => { if (!camaraPorId(id)) { location.hash = "#/sala"; return; } pintarFicha(); pintarModelos(); },
    alCuadro: (idCamara, tele) => {
      if (idCamara !== id) return;
      if (zoom.seguir) seguirPatente(tele); else redibujar();
      pintarLectura();
      pintarModelos();
      pintarFicha();
    },
    dibujar: () => { const c = camaraPorId(id); if (c) dibujarTraza($("#linea-tiempo"), c, true); },
    desmontar: () => { document.removeEventListener("keydown", teclas); window.removeEventListener("resize", alCambiarTamano); },
  };
}

// ---------- Lo que pasó ----------

function pasoHTML(e, nuevo = false) {
  const registro = app.listaAutorizados?.find((r) => r.patente === e.patente);
  const quien = e.titular ? esc(e.titular) : e.estado === "denegado" ? "No está autorizada" : "Sin lectura confiable";
  let accion = "";
  if (e.estado === "denegado" && e.patente && !registro) accion = `<button class="boton chico" data-autorizar>Autorizar ${esc(e.patente)}</button>`;
  if (e.estado === "denegado" && registro && !registro.activo) accion = `<button class="boton chico" data-reactivar>Reactivar ${esc(e.patente)}</button>`;
  return `
    <li class="paso ${nuevo ? "nuevo" : ""}" data-patente="${esc(e.patente)}">
      ${e.recorte ? `<img class="recorte" src="${esc(e.recorte)}" alt="">` : `<span class="recorte"></span>`}
      <div>
        <div class="fila">${chapa(e.patente, e.formato, "chica")}<span class="decision" style="--c:${COLOR_ESTADO[e.estado]}">${ESTADOS[e.estado]}</span></div>
        <small>${quien}</small>
        <small title="${esc(e.camara)}">${numeroDe(e.camara_id, e.camara) ? `Cámara ${numeroDe(e.camara_id, e.camara)}` : esc(e.camara)}, ${hora(e.fecha_hora)}</small>
        ${accion}
      </div>
    </li>`;
}

// ---------- La sala ----------

function montarSala(contenido, [idInspeccion] = []) {
  contenido.innerHTML = `
    <div class="sala ${idInspeccion ? "inspeccionando" : ""}">
      <section id="principal" aria-label="Cámaras"></section>
      <aside class="lateral">
        <section class="bloque pasaron">
          <header><h2>Pasaron hoy</h2><p id="totales"></p></header>
          <ol id="pasaron"></ol>
        </section>
        <section class="bloque autorizados">
          <header><h2>Autorizados</h2><p id="cuenta-autorizados"></p></header>
          <form class="alta" id="alta" autocomplete="off">
            <input class="entrada patente" name="patente" maxlength="10" placeholder="AB123CD" aria-label="Patente" required>
            <input class="entrada" name="titular" maxlength="80" placeholder="Titular" aria-label="Titular" required>
            <button class="boton principal" type="submit">Agregar</button>
          </form>
          <div class="previa" id="previa">Se valida el formato argentino mientras escribís.</div>
          <div class="buscar" id="caja-buscar" hidden><input class="entrada" id="buscar" placeholder="Buscar patente o titular" aria-label="Buscar en los autorizados"></div>
          <ul id="lista-autorizados"></ul>
        </section>
      </aside>
    </div>
    <dialog id="dialogo"></dialog>`;

  const principal = $("#principal");
  let inspector = null;
  if (idInspeccion) inspector = montarInspector(principal, idInspeccion);

  // --- Muro ---
  let firma = null;
  const pintarMuro = () => {
    const actual = app.camaras.map((c) => `${c.id}:${c.nombre}`).join();
    if (actual !== firma) {
      firma = actual;
      principal.innerHTML = `<div class="muro">${app.camaras.map(tarjetaHTML).join("")}
        <button class="agregar" id="agregar">Agregar la cámara ${app.camaras.length + 1}<span>Elegí un video de la carpeta videos o subí uno nuevo.</span></button></div>`;
      $$(".camara", principal).forEach((t) => conectarTraza($("[data-traza]", t), t.dataset.id, { alTocar: () => abrir(t.dataset.id) }));
    }
    for (const c of app.camaras) {
      const tarjeta = $(`.camara[data-id="${CSS.escape(c.id)}"]`, principal);
      if (tarjeta) pintarTarjeta(tarjeta, c);
    }
  };
  const abrir = (id) => { location.hash = `#/sala/${encodeURIComponent(id)}`; };
  principal.addEventListener("click", (e) => {
    if (inspector) return;
    if (e.target.closest("#agregar")) return abrirDialogoCamara();
    const tarjeta = e.target.closest(".camara");
    if (!tarjeta) return;
    const accion = e.target.closest("[data-accion]")?.dataset.accion;
    if (accion === "pausa") controlar(tarjeta.dataset.id, camaraPorId(tarjeta.dataset.id)?.pausado ? "reanudar" : "pausa");
    if (accion === "abrir") abrir(tarjeta.dataset.id);
  });
  if (!inspector) pintarMuro();

  // --- Pasaron hoy ---
  const pintarTotales = () => {
    const t = app.totales;
    $("#totales").textContent = `${entero(t.ingresos + t.egresos)} permitidos, ${entero(t.denegados)} denegados y ${entero(t.dudosas)} sin lectura confiable.`;
  };
  const pintarPasaron = () => {
    $("#pasaron").innerHTML = app.eventos.length ? app.eventos.slice(0, 40).map((e) => pasoHTML(e)).join("") : `<li class="vacio">Todavía no pasó ningún vehículo.</li>`;
  };
  $("#pasaron").addEventListener("click", async (e) => {
    const reactivar = e.target.closest("[data-reactivar]");
    if (reactivar) {
      const patente = reactivar.closest(".paso").dataset.patente;
      try {
        await api(`/api/registrados/${encodeURIComponent(patente)}`, { metodo: "PATCH", json: { activo: true } });
        avisar(`${patente} vuelve a tener acceso.`);
      } catch (error) { avisar(error.message, "mal"); }
      return cargarAutorizados();
    }
    const boton = e.target.closest("[data-autorizar]");
    if (!boton) return;
    const item = boton.closest(".paso");
    const patente = item.dataset.patente;
    boton.outerHTML = `<form class="autorizar"><input class="entrada" name="titular" placeholder="Titular de ${esc(patente)}" aria-label="Titular" required><button class="boton principal">Autorizar</button></form>`;
    const form = $("form", item);
    $("input", form).focus();
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      await agregarAutorizado(patente, form.titular.value);
    });
  });

  // --- Autorizados ---
  let editando = null, quitando = null;
  const pintarAutorizados = () => {
    const lista = app.listaAutorizados ?? [];
    const activos = lista.filter((r) => r.activo).length;
    $("#cuenta-autorizados").textContent = lista.length ? `${entero(activos)} con acceso${lista.length > activos ? `, ${entero(lista.length - activos)} suspendidos` : ""}.` : "Nadie tiene acceso todavía.";
    $("#caja-buscar").hidden = lista.length < 7;
    const filtro = $("#buscar").value.trim().toUpperCase();
    const visibles = lista.filter((r) => !filtro || `${r.patente} ${r.titular} ${r.vehiculo}`.toUpperCase().includes(filtro));
    $("#lista-autorizados").innerHTML = visibles.map((r) => {
      if (editando === r.patente) {
        return `<li class="autorizado" data-patente="${esc(r.patente)}">${chapa(r.patente, r.formato, "chica")}
          <form class="editar" data-form="editar"><input class="entrada" name="titular" value="${esc(r.titular)}" aria-label="Titular" required>
          <input class="entrada" name="vehiculo" value="${esc(r.vehiculo)}" placeholder="Vehículo (opcional)" aria-label="Vehículo">
          <div style="display:flex;gap:6px"><button class="boton principal chico">Guardar</button><button class="boton chico" type="button" data-accion="cancelar">Cancelar</button></div></form></li>`;
      }
      return `<li class="autorizado ${r.activo ? "" : "suspendido"}" data-patente="${esc(r.patente)}">
        ${chapa(r.patente, r.formato, "chica")}
        <div class="datos">
          <button class="nombre" data-accion="editar" title="Editar el titular y el vehículo"><strong>${esc(r.titular)}</strong><small>${esc(r.vehiculo || (r.activo ? "Con acceso" : "Acceso suspendido"))}</small></button>
          <span class="acciones">${quitando === r.patente
            ? `<span class="tenue">¿Quitar ${esc(r.patente)}?</span><button class="boton chico peligro" data-accion="quitar-si">Sí, quitar</button><button class="boton chico" data-accion="cancelar">No</button>`
            : `<button class="boton chico" data-accion="editar">Editar</button><button class="boton chico" data-accion="activo">${r.activo ? "Suspender" : "Reactivar"}</button><button class="boton chico peligro" data-accion="quitar">Quitar</button>`}</span>
        </div>
      </li>`;
    }).join("") || `<li class="vacio">${lista.length ? "Nadie coincide con la búsqueda." : "Agregá la primera patente arriba."}</li>`;
    $("input[name=titular]", $("#lista-autorizados"))?.focus();
  };
  const cargarAutorizados = async () => {
    try { app.listaAutorizados = await api("/api/registrados"); } catch (error) { avisar(error.message, "mal"); }
    pintarAutorizados();
    pintarPasaron();
  };
  const agregarAutorizado = async (patente, titular) => {
    try {
      const nuevo = await api("/api/registrados", { metodo: "POST", json: { patente, titular } });
      avisar(`${nuevo.patente} tiene acceso desde ahora.`);
      await cargarAutorizados();
      return true;
    } catch (error) { avisar(error.message, "mal"); return false; }
  };
  const alta = $("#alta");
  alta.patente.addEventListener("input", () => {
    const p = limpiarPatente(alta.patente.value), f = formatoDe(p), previa = $("#previa");
    previa.className = `previa ${p ? (f ? "bien" : "mal") : ""}`;
    previa.textContent = !p ? "Se valida el formato argentino mientras escribís." : f ? `Patente de ${FORMATOS[f]}.` : "Todavía no es una patente argentina: ABC123, AB123CD, A123BCD o 123ABC.";
  });
  alta.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (await agregarAutorizado(alta.patente.value, alta.titular.value)) {
      alta.reset();
      alta.patente.dispatchEvent(new Event("input"));
      alta.patente.focus();
    }
  });
  $("#buscar").addEventListener("input", pintarAutorizados);
  const lista = $("#lista-autorizados");
  lista.addEventListener("click", async (e) => {
    const item = e.target.closest("[data-patente]");
    const accion = e.target.closest("[data-accion]")?.dataset.accion;
    if (!item || !accion) return;
    const patente = item.dataset.patente;
    const ruta = `/api/registrados/${encodeURIComponent(patente)}`;
    if (accion === "editar") { editando = patente; quitando = null; return pintarAutorizados(); }
    if (accion === "cancelar") { editando = quitando = null; return pintarAutorizados(); }
    if (accion === "quitar") { quitando = patente; return pintarAutorizados(); }
    try {
      if (accion === "activo") {
        const registro = app.listaAutorizados.find((r) => r.patente === patente);
        await api(ruta, { metodo: "PATCH", json: { activo: !registro.activo } });
        avisar(registro.activo ? `${patente} queda suspendida.` : `${patente} vuelve a tener acceso.`);
      }
      if (accion === "quitar-si") {
        await api(ruta, { metodo: "DELETE" });
        avisar(`${patente} ya no tiene acceso.`);
        quitando = null;
      }
    } catch (error) { avisar(error.message, "mal"); }
    cargarAutorizados();
  });
  lista.addEventListener("submit", async (e) => {
    e.preventDefault();
    const patente = e.target.closest("[data-patente]").dataset.patente;
    try {
      await api(`/api/registrados/${encodeURIComponent(patente)}`, { metodo: "PATCH", json: { titular: e.target.titular.value, vehiculo: e.target.vehiculo.value } });
      editando = null;
      cargarAutorizados();
    } catch (error) { avisar(error.message, "mal"); }
  });
  lista.addEventListener("keydown", (e) => { if (e.key === "Escape" && editando) { editando = null; pintarAutorizados(); } });

  pintarTotales();
  pintarPasaron();
  cargarAutorizados();

  return {
    alEstado: () => { pintarTotales(); if (inspector) inspector.alEstado(); else pintarMuro(); },
    alCuadro: (id, tele) => {
      if (inspector) return inspector.alCuadro(id, tele);
      const tarjeta = $(`.camara[data-id="${CSS.escape(id)}"]`, principal);
      if (tarjeta) dibujarCajas($("[data-cajas]", tarjeta), tele);
    },
    alEvento: (evento) => {
      if (!evento.final) return;
      const ol = $("#pasaron");
      $(".vacio", ol)?.remove();
      ol.insertAdjacentHTML("afterbegin", pasoHTML(evento, true));
      while (ol.children.length > 40) ol.lastElementChild.remove();
    },
    dibujar: () => {
      if (inspector) return inspector.dibujar();
      for (const c of app.camaras) {
        const canvas = $(`.camara[data-id="${CSS.escape(c.id)}"] [data-traza]`, principal);
        if (canvas) dibujarTraza(canvas, c);
      }
    },
    desmontar: () => inspector?.desmontar(),
  };
}

// ---------- Agregar una cámara: elegir un video de la carpeta o subir uno ----------

async function abrirDialogoCamara() {
  const dialogo = $("#dialogo");
  dialogo.innerHTML = `
    <form class="dialogo" method="dialog" id="form-camara">
      <h2>Agregar una cámara</h2>
      <p>La cámara reproduce en loop un video de la carpeta <span class="numeros">prototipo/videos</span>. Lo que subas acá queda guardado en esa carpeta.</p>
      <div class="videos soltar" id="videos"><p class="muy-tenue">Buscando los videos de la carpeta</p></div>
      <div class="subidas" id="subidas"></div>
      <div class="pie">
        <label class="boton"><input type="file" id="archivos" accept="video/*,.mp4,.mov,.avi,.mkv,.m4v,.webm" multiple hidden>Subir videos a la carpeta</label>
        <span class="muy-tenue" style="font-size:13px">También podés arrastrarlos a la lista.</span>
      </div>
      <div class="pie">
        <label class="campo"><span>Nombre de la cámara</span><input class="entrada" name="nombre" maxlength="40" placeholder="Por ejemplo, Entrada Paseo Colón"></label>
      </div>
      <div class="pie" style="justify-content:flex-end">
        <button class="boton" value="cancelar" formnovalidate>Cancelar</button>
        <button class="boton principal" id="confirmar-camara" value="agregar">Agregar cámara</button>
      </div>
    </form>`;
  dialogo.showModal();

  const pintarVideos = async (elegido = null) => {
    let videos = [];
    try { videos = await api("/api/videos"); } catch (error) { avisar(error.message, "mal"); }
    const actual = elegido ?? $("input[name=video]:checked", dialogo)?.value;
    $("#videos").innerHTML = videos.length ? videos.map((v, i) => `
      <label class="video">
        <input type="radio" name="video" value="${esc(v.archivo)}" ${(actual ? v.archivo === actual : i === 0) ? "checked" : ""}>
        <img src="/api/videos/${encodeURIComponent(v.archivo)}/miniatura.jpg" alt="" loading="lazy">
        <strong>${esc(v.archivo)}</strong>
        <small>${numero(v.segundos, 1)} s, ${entero(v.ancho)} × ${entero(v.alto)}</small>
        <small>${v.camaras.length ? `Lo usa ${esc(v.camaras.join(", "))}` : `<button class="boton chico peligro" type="button" data-borrar="${esc(v.archivo)}">Borrar de la carpeta</button>`}</small>
      </label>`).join("") : `<p class="muy-tenue">La carpeta está vacía. Subí un video para empezar.</p>`;
    $("#confirmar-camara").disabled = !videos.length;
  };

  const subir = (archivo) => new Promise((listo) => {
    const fila = document.createElement("div");
    fila.className = "subida";
    fila.innerHTML = `<span>${esc(archivo.name)}</span><span class="muy-tenue" data-estado>Subiendo</span><span class="progreso"><i></i></span>`;
    $("#subidas").append(fila);
    const form = new FormData();
    form.append("archivo", archivo);
    const xhr = new XMLHttpRequest(); // fetch no informa el progreso de la subida
    xhr.open("POST", "/api/videos");
    xhr.upload.onprogress = (e) => { if (e.lengthComputable) $("i", fila).style.width = `${(100 * e.loaded) / e.total}%`; };
    xhr.onload = () => {
      let datos = {};
      try { datos = JSON.parse(xhr.responseText); } catch { /* sin cuerpo */ }
      if (xhr.status === 201) { fila.remove(); listo(datos.archivo); return; }
      $("[data-estado]", fila).textContent = datos.error ?? "No se pudo subir";
      $("[data-estado]", fila).style.color = "var(--denegado)";
      listo(null);
    };
    xhr.onerror = () => { $("[data-estado]", fila).textContent = "Se cortó la conexión"; listo(null); };
    xhr.send(form);
  });
  const subirTodos = async (archivos) => {
    let ultimo = null;
    for (const archivo of archivos) ultimo = (await subir(archivo)) ?? ultimo;
    if (ultimo) await pintarVideos(ultimo);
  };
  $("#archivos").addEventListener("change", (e) => { subirTodos([...e.target.files]); e.target.value = ""; });
  const zona = $("#videos");
  zona.addEventListener("dragover", (e) => { e.preventDefault(); zona.classList.add("encima"); });
  zona.addEventListener("dragleave", () => zona.classList.remove("encima"));
  zona.addEventListener("drop", (e) => { e.preventDefault(); zona.classList.remove("encima"); subirTodos([...e.dataTransfer.files]); });
  zona.addEventListener("click", async (e) => {
    const boton = e.target.closest("[data-borrar]");
    if (!boton) return;
    e.preventDefault();
    try {
      await api(`/api/videos/${encodeURIComponent(boton.dataset.borrar)}`, { metodo: "DELETE" });
      avisar("Se borró el video de la carpeta.");
      pintarVideos();
    } catch (error) { avisar(error.message, "mal"); }
  });

  $("#form-camara").addEventListener("submit", async (e) => {
    if (e.submitter?.value !== "agregar") return;
    e.preventDefault();
    const video = $("input[name=video]:checked", dialogo)?.value;
    if (!video) return avisar("Elegí un video de la lista.", "mal");
    try {
      const camara = await api("/api/camaras", { metodo: "POST", json: { video, nombre: e.target.nombre.value } });
      dialogo.close();
      avisar(`${camara.nombre} ya está transmitiendo.`);
    } catch (error) { avisar(error.message, "mal"); }
  });
  pintarVideos();
}
