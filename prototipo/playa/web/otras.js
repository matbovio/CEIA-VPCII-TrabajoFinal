/* Garita: el registro de decisiones y el laboratorio (ajustes generales y prueba con fotos). */
"use strict";

// ---------- Registro (PI10) ----------

function montarRegistro(contenido) {
  contenido.innerHTML = `
    <div class="filtros">
      <label class="campo"><span>Decisión</span>
        <select class="entrada" id="f-estado"><option value="">Todas</option>
          ${["permitido", "denegado", "no_confiable", "leyendo", "reposicionarse"].map((e) => `<option value="${e}">${ESTADOS[e]}</option>`).join("")}
        </select></label>
      <label class="campo"><span>Cámara</span><select class="entrada" id="f-camara"><option value="">Todas</option></select></label>
      <label class="campo"><span>Patente o titular</span><input class="entrada" id="f-texto" autocomplete="off"></label>
      <label class="campo"><span>Mostrar</span><select class="entrada" id="f-cambios"><option value="1">Solo las decisiones</option><option value="0">También cada cambio de estado</option></select></label>
      <a class="boton empuje" href="/api/eventos.csv" download>Descargar el registro en CSV</a>
    </div>
    <div class="tabla">
      <table>
        <thead><tr><th>Fecha y hora</th><th>Cámara</th><th>Vehículo</th><th>Patente</th><th>Titular</th><th>Estado</th><th>Votos</th><th>Confianza</th></tr></thead>
        <tbody id="filas"><tr><td colspan="8" class="tenue">Cargando el registro</td></tr></tbody>
      </table>
    </div>
    <p class="pie-tabla" id="pie"></p>`;
  let filas = [];
  const filtrar = () => {
    const estado = $("#f-estado").value, camara = $("#f-camara").value, texto = $("#f-texto").value.trim().toUpperCase();
    const visibles = filas.filter((f) => (!estado || f.estado === estado) && (!camara || f.camara === camara) &&
      (!texto || `${f.patente} ${f.titular}`.toUpperCase().includes(texto)));
    const mostradas = visibles.slice(0, 500);
    $("#filas").innerHTML = mostradas.length ? mostradas.map((f) => `
      <tr>
        <td class="numeros">${fechaHora(f.fecha_hora)}</td>
        <td>${esc(f.camara)}</td>
        <td class="numeros muy-tenue">${esc(f.vehiculo)}</td>
        <td>${chapa(f.patente, f.formato, "chica")}</td>
        <td>${f.titular ? esc(f.titular) : `<span class="muy-tenue">${f.estado === "denegado" ? "No está autorizada" : ""}</span>`}</td>
        <td class="estado" style="--c:${COLOR_ESTADO[f.estado]}">${esc(f.final ? ESTADOS[f.estado] : f.mensaje)}</td>
        <td class="numeros">${esc(f.votos)}</td>
        <td class="numeros">${f.confianza != null && f.confianza !== "" ? numero(f.confianza) : ""}</td>
      </tr>`).join("") : `<tr><td colspan="8" class="vacio">Ningún paso coincide con estos filtros.</td></tr>`;
    $("#pie").textContent = visibles.length > mostradas.length
      ? `Se ven los ${entero(mostradas.length)} más recientes de ${entero(visibles.length)}. El CSV los tiene todos.`
      : `${entero(visibles.length)} ${visibles.length === 1 ? "fila" : "filas"}.`;
  };
  const cargar = async () => {
    try { filas = await api(`/api/eventos?finales=${$("#f-cambios").value}&limite=5000`); } catch (error) { avisar(error.message, "mal"); return; }
    const camaras = [...new Set(filas.map((f) => f.camara))].sort();
    const elegida = $("#f-camara").value;
    $("#f-camara").innerHTML = `<option value="">Todas</option>` + camaras.map((c) => `<option ${c === elegida ? "selected" : ""}>${esc(c)}</option>`).join("");
    filtrar();
  };
  ["#f-estado", "#f-camara"].forEach((s) => $(s).addEventListener("change", filtrar));
  $("#f-texto").addEventListener("input", filtrar);
  $("#f-cambios").addEventListener("change", cargar);
  cargar();
  return {
    alEvento: (evento) => {
      if (!evento.final && $("#f-cambios").value === "1") return;
      filas.unshift(evento);
      filtrar();
    },
  };
}

// ---------- Laboratorio ----------

function montarLaboratorio(contenido) {
  contenido.innerHTML = `
    <div class="laboratorio">
      <form class="ficha" id="form-ajustes"><p class="tenue">Cargando los ajustes</p></form>
      <section class="ficha">
        <section>
          <h3>Probar con fotos</h3>
          <p>Cada etapa del pipeline sobre una foto, como en la app anterior: detección, recorte, lectura y decisión. Usa el modelo de las cámaras nuevas y no queda en el registro de la playa.</p>
        </section>
        <form id="form-prueba" style="display:grid;gap:10px;padding:0 14px 14px">
          <input class="entrada" type="file" name="fotos" accept="image/*" multiple required style="padding-top:4px" aria-label="Fotos">
          <label style="display:flex;gap:8px;align-items:center;font-size:13.5px"><input type="checkbox" name="recortada" value="1">La foto ya es la patente recortada: saltear el detector</label>
          <div><button class="boton principal" type="submit">Procesar las fotos</button></div>
        </form>
      </section>
    </div>
    <div id="resultados" style="display:grid;gap:14px;margin-top:14px"></div>`;

  let datos = null;
  const rango = (clave, titulo, min, max, paso, ayuda, unidad = "") => `
    <label class="campo">
      <div class="fila"><span class="tenue">${titulo}</span><output data-para="${clave}">${numero(datos.ajustes[clave], paso < 1 ? 2 : 0)}${unidad}</output></div>
      <input type="range" name="${clave}" min="${min}" max="${max}" step="${paso}" value="${datos.ajustes[clave]}" data-decimales="${paso < 1 ? 2 : 0}" data-unidad="${unidad}">
      <small>${ayuda}</small>
    </label>`;
  const pintar = () => {
    const a = datos.ajustes, o = datos.opciones;
    const validacion = o.detectores.find((d) => d.clave === a.detector)?.umbral_validacion;
    $("#form-ajustes").innerHTML = `
      <section>
        <h3>Modelo de las cámaras nuevas</h3>
        <p>Cada cámara después puede elegir el suyo desde su inspector, en la sala.</p>
        <label class="campo"><span>Detector</span><select class="entrada" name="detector">${o.detectores.map((d) => `<option value="${d.clave}" ${d.clave === a.detector ? "selected" : ""} ${d.disponible ? "" : "disabled"}>${esc(d.nombre)}${d.disponible ? "" : ", faltan los pesos"}</option>`).join("")}</select></label>
        <label style="display:flex;gap:8px;align-items:center;font-size:13.5px"><input type="checkbox" name="de_validacion" ${a.umbral == null ? "checked" : ""}>Usar el umbral elegido con validación${validacion != null ? ` (${numero(validacion)})` : ""}</label>
        <label class="campo">
          <div class="fila"><span class="tenue">Umbral propio</span><output data-para="umbral">${numero(a.umbral ?? validacion ?? 0.4)}</output></div>
          <input type="range" name="umbral" min="0.10" max="0.95" step="0.01" value="${a.umbral ?? validacion ?? 0.4}" data-decimales="2" ${a.umbral == null ? "disabled" : ""}>
        </label>
        <label class="campo"><span>OCR</span><select class="entrada" name="ocr">${o.ocrs.map((m) => `<option value="${m.clave}" ${m.clave === a.ocr ? "selected" : ""}>${esc(m.nombre)}</option>`).join("")}</select></label>
        <label class="campo"><span>Modelo de fast-plate-ocr</span><select class="entrada" name="modelo_fast" ${a.ocr === "fast_plate" ? "" : "disabled"}>${o.modelos_fast.map((m) => `<option ${m === a.modelo_fast ? "selected" : ""}>${esc(m)}</option>`).join("")}</select>
          <small>Los dos argentinian se entrenaron con patentes argentinas.</small></label>
      </section>
      <section>
        <h3>Lectura en video, para todas las cámaras</h3>
        ${rango("votos_minimos", "Lecturas iguales para decidir", 1, 10, 1, "Cuántas veces tiene que leer lo mismo antes de abrir o no la barrera.")}
        ${rango("confianza_minima", "Confianza mínima para votar", 0, 1, 0.05, "Las lecturas del OCR con menos confianza no cuentan.")}
        ${rango("ancho_minimo", "Ancho mínimo de la patente", 0, 200, 5, "Más chica que esto, la cámara pide que se acerque y no corre el OCR.", " px")}
        ${rango("cuadros_maximos", "Cuadros leyendo sin decidir", 5, 150, 5, "Después de esto, la cámara pide que se detenga el vehículo.")}
        ${rango("segundos_barrera", "Barrera abierta", 2, 30, 1, "Segundos que queda abierta después de un permitido.", " s")}
      </section>
      <section style="display:flex;gap:8px;flex-wrap:wrap">
        <button class="boton principal" value="guardar">Guardar</button>
        <button class="boton" value="a_todas">Guardar y usar este modelo en todas las cámaras</button>
        <button class="boton" value="defecto" type="submit" formnovalidate>Volver a los valores por defecto</button>
      </section>`;
  };
  const form = $("#form-ajustes");
  form.addEventListener("input", (e) => {
    const salida = $(`output[data-para="${e.target.name}"]`, form);
    if (salida) salida.textContent = `${numero(e.target.value, Number(e.target.dataset.decimales ?? 2))}${e.target.dataset.unidad ?? ""}`;
  });
  form.addEventListener("change", (e) => {
    if (e.target.name === "ocr") form.modelo_fast.disabled = e.target.value !== "fast_plate";
    if (e.target.name === "de_validacion") form.umbral.disabled = e.target.checked;
  });
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const accion = e.submitter?.value ?? "guardar";
    const cuerpo = accion === "defecto" ? { ...datos.por_defecto } : {
      detector: form.detector.value,
      umbral: form.de_validacion.checked ? null : Number(form.umbral.value),
      ocr: form.ocr.value,
      modelo_fast: form.modelo_fast.value,
      votos_minimos: Number(form.votos_minimos.value),
      confianza_minima: Number(form.confianza_minima.value),
      ancho_minimo: Number(form.ancho_minimo.value),
      cuadros_maximos: Number(form.cuadros_maximos.value),
      segundos_barrera: Number(form.segundos_barrera.value),
    };
    try {
      datos = await api("/api/ajustes", { metodo: "PUT", json: { ...cuerpo, a_todas: accion === "a_todas" } });
      app.ajustes = datos.ajustes;
      avisar(accion === "a_todas" ? "Guardado. Todas las cámaras usan este modelo." : "Guardado.");
      pintar();
    } catch (error) { avisar(error.message, "mal"); }
  });
  api("/api/ajustes").then((d) => { datos = d; pintar(); }).catch((error) => avisar(error.message, "mal"));

  $("#form-prueba").addEventListener("submit", async (e) => {
    e.preventDefault();
    const boton = $("button", e.target);
    boton.disabled = true;
    $("#resultados").innerHTML = `<p class="tenue">Procesando las fotos</p>`;
    try {
      const resultados = await api("/api/prueba", { metodo: "POST", form: new FormData(e.target) });
      $("#resultados").innerHTML = resultados.map((r) => r.error ? `<section class="ficha"><h3>${esc(r.nombre)}</h3><p>${esc(r.error)}</p></section>` : `
        <section class="ficha">
          <div class="fila"><h3>${esc(r.nombre)}</h3><span class="tenue numeros">${r.recortada ? "Sin detector" : esc(r.modelo.nombre_detector)} y ${esc(r.modelo.nombre_ocr)}: detección ${entero(r.ms_deteccion)} ms, OCR ${entero(r.ms_ocr)} ms</span></div>
          <div class="resultado-foto">
            <img src="${esc(r.imagen)}" alt="La foto con las patentes encontradas">
            <div style="display:grid;gap:12px;align-content:start">${r.patentes.length ? r.patentes.map((p) => `
              <div style="display:grid;gap:8px">
                <div class="lupa"><img src="${esc(p.recorte)}" alt="Recorte de la patente"></div>
                <dl class="lectura-ocr">
                  <dt>Recorte</dt><dd class="numeros">${entero(p.ancho)} × ${entero(p.alto)} px</dd>
                  <dt>Leyó</dt><dd class="numeros">${esc(p.texto_crudo || "nada")}</dd>
                  <dt>Patente</dt><dd>${p.texto ? `${chapa(p.texto, p.formato, "chica")} ${esc(FORMATOS[p.formato])}` : "No tiene formato argentino"}</dd>
                  <dt>Confianza</dt><dd class="numeros">OCR ${numero(p.confianza_ocr)}, detector ${numero(p.confianza_detector)}</dd>
                  <dt>Decisión</dt><dd style="color:${COLOR_ESTADO[p.estado]};font-weight:600">${p.estado === "no_confiable" ? "Pediría que se acerque" : ESTADOS[p.estado]}</dd>
                </dl>
              </div>`).join("") : `<p class="vacio">El detector no encontró ninguna patente.</p>`}</div>
          </div>
        </section>`).join("");
    } catch (error) {
      $("#resultados").innerHTML = "";
      avisar(error.message, "mal");
    }
    boton.disabled = false;
  });
  return {};
}

arrancar();
