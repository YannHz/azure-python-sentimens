let ultimo_diagnostico = null;
let ultimos_datos = null;

function extraer_x_pagina() {
  const dominio = location.hostname.toLowerCase();
  if (!["x.com", "www.x.com", "twitter.com", "www.twitter.com"].includes(dominio)) {
    return { error: "Abre una publicación de X con respuestas visibles." };
  }
  const origen = location.pathname.match(/\/status\/(\d+)/)?.[1];
  if (!origen) return { error: "La URL no identifica una publicación de X." };
  const raiz = document.querySelector("main") || document.body;
  const respuestas = new Map();
  for (const articulo of raiz.querySelectorAll('article')) {
    const enlace = [...articulo.querySelectorAll('a[href]')]
      .map(elemento => elemento.getAttribute('href') || '')
      .find(ruta => /^\/[^/]+\/status\/\d+(?:\/|$)/.test(ruta));
    const identificador = enlace?.match(/\/status\/(\d+)/)?.[1];
    if (!identificador || identificador === origen) continue;
    const lineas = (articulo.innerText || '').split('\n').map(linea => linea.trim()).filter(Boolean);
    const indice_autor = lineas.findIndex(linea => /^@[A-Za-z0-9_]+$/.test(linea));
    if (indice_autor < 0) continue;
    let inicio_texto = indice_autor + 1;
    if (/^\d+\s*(s|m|h|d|sem|w)$/i.test(lineas[inicio_texto] || '')) inicio_texto += 1;
    const contenido = lineas.slice(inicio_texto);
    while (contenido.length && /^\d+(?:[.,]\d+)*$/.test(contenido.at(-1))) contenido.pop();
    const texto = contenido.join('\n').trim();
    if (!texto) continue;
    respuestas.set(identificador, {
      comment_id: identificador, autor: lineas[indice_autor], texto, fecha: null
    });
  }
  return {
    plataforma: 'X', url: location.href, fecha_extraccion: new Date().toISOString(),
    cantidad: respuestas.size, comentarios: [...respuestas.values()].slice(0, 200)
  };
}

function extraer_instagram_pagina() {
  const dominio = location.hostname.toLowerCase();
  if (dominio !== "instagram.com" && !dominio.endsWith(".instagram.com")) {
    return { error: "Abre un reel o publicación de Instagram con comentarios visibles." };
  }
  const dialogos = [...document.querySelectorAll('[role="dialog"]')].filter(elemento => {
    const rectangulo = elemento.getBoundingClientRect();
    return rectangulo.width > 0 && rectangulo.height > 0;
  });
  const raiz = dialogos.at(-1) || document.querySelector("main") || document.body;
  const comentarios = new Map();
  for (const tiempo of raiz.querySelectorAll("time[datetime]")) {
    const enlace = tiempo.closest("a[href]");
    const ruta = enlace?.getAttribute("href") || "";
    const coincidencia = ruta.match(/\/c\/(\d+)\/?/);
    if (!coincidencia) continue;
    let contenedor = tiempo;
    for (let nivel = 0; nivel < 4 && contenedor.parentElement; nivel += 1) {
      contenedor = contenedor.parentElement;
    }
    const lineas = (contenedor.innerText || "").split("\n").map(linea => linea.trim()).filter(Boolean);
    const autor = lineas[0] || "";
    const indice_fecha = lineas.findIndex(linea => linea.includes((tiempo.innerText || "").trim()));
    const texto = lineas.slice(indice_fecha + 1).join("\n").trim();
    if (!autor || !texto || indice_fecha < 0) continue;
    comentarios.set(coincidencia[1], {
      comment_id: coincidencia[1], autor, texto,
      fecha: tiempo.getAttribute("datetime")
    });
  }
  return {
    plataforma: "Instagram", url: location.href,
    fecha_extraccion: new Date().toISOString(), cantidad: comentarios.size,
    comentarios: [...comentarios.values()]
  };
}

async function extraer_comentarios_pagina() {
  const dominio = location.hostname.toLowerCase();
  if (dominio !== "facebook.com" && !dominio.endsWith(".facebook.com")) {
    return { error: "Abre una publicación de Facebook antes de extraer comentarios." };
  }

  const dialogos = [...document.querySelectorAll('[role="dialog"]')].filter(elemento => {
    const rectangulo = elemento.getBoundingClientRect();
    return rectangulo.width > 0 && rectangulo.height > 0;
  });
  const raiz = dialogos.at(-1) || document.body;
  const comentarios = new Map();
  const inicio = Date.now();
  let vueltas_sin_nuevos = 0;
  let vueltas = 0;

  function leer_articulos() {
    const articulos = [...raiz.querySelectorAll('[role="article"][aria-label]')]
      .filter(elemento => /^(Comentario de |Comment by )/i.test(elemento.getAttribute("aria-label") || ""));
    let nuevos = 0;
    for (const articulo of articulos) {
      const lineas = (articulo.innerText || "").split("\n").map(linea => linea.trim()).filter(Boolean);
      const autor = lineas[0] || "";
      const indice_responder = lineas.findIndex(linea => /^(Responder|Reply)$/i.test(linea));
      const indice_hora = lineas.findIndex(linea => /^\d+\s*(min|h|d|sem|s|m|w|y)$/i.test(linea));
      const indice_fecha = lineas.findIndex(linea => /\b(?:de|at|las)\b.*\b\d{1,2}:\d{2}\b/i.test(linea));
      const inicio_texto = indice_hora >= 0 ? indice_hora + 1 : indice_fecha >= 0 ? indice_fecha + 1 : 1;
      const fin_texto = indice_responder >= 0 ? indice_responder : lineas.length;
      const texto = lineas.slice(inicio_texto, fin_texto)
        .filter(linea => !/^(Seguir|Follow)$/i.test(linea)).join("\n").trim();
      if (!autor || !texto) continue;

      const enlace_id = [...articulo.querySelectorAll("a[href]")]
        .map(enlace => enlace.href)
        .find(url => /[?&]comment_id=\d+/.test(url));
      const identificador = enlace_id ? new URL(enlace_id).searchParams.get("comment_id") : null;
      const fecha = indice_fecha >= 0 ? lineas[indice_fecha] : null;
      const clave = identificador || `${autor}\u0000${fecha || ""}\u0000${texto}`;
      if (!comentarios.has(clave)) {
        comentarios.set(clave, { comment_id: identificador, autor, texto, fecha });
        nuevos += 1;
      }
    }
    return { nuevos, articulos };
  }

  while (comentarios.size < 200 && vueltas_sin_nuevos < 3 && Date.now() - inicio < 90_000) {
    const { nuevos, articulos } = leer_articulos();
    if (!articulos.length) break;
    vueltas_sin_nuevos = nuevos ? 0 : vueltas_sin_nuevos + 1;
    if (comentarios.size >= 200 || vueltas_sin_nuevos >= 3) break;

    const ultimo = articulos.at(-1);
    let contenedor = ultimo;
    while (contenedor && contenedor !== document.body) {
      const estilo = getComputedStyle(contenedor);
      if (/(auto|scroll)/.test(estilo.overflowY) && contenedor.scrollHeight > contenedor.clientHeight + 20) break;
      contenedor = contenedor.parentElement;
    }
    if (contenedor && contenedor !== document.body) {
      contenedor.scrollBy(0, Math.max(350, contenedor.clientHeight * 0.8));
    } else {
      ultimo.scrollIntoView({ block: "end" });
      raiz.scrollBy(0, Math.max(350, raiz.clientHeight * 0.8));
    }
    vueltas += 1;
    await new Promise(resolver => setTimeout(resolver, 1500));
  }
  leer_articulos();

  return {
    url: location.href,
    fecha_extraccion: new Date().toISOString(),
    cantidad: comentarios.size,
    vueltas,
    comentarios: [...comentarios.values()].slice(0, 200)
  };
}

function inspeccionar_pagina() {
  const dominio = location.hostname.toLowerCase();
  if (["x.com", "www.x.com", "twitter.com", "www.twitter.com"].includes(dominio)) {
    const raiz = document.querySelector('main') || document.body;
    const publicaciones = [...raiz.querySelectorAll('article[data-testid="tweet"], article')];
    return {
      plataforma: "X",
      url: location.href,
      fecha_inspeccion: new Date().toISOString(),
      cantidad_publicaciones: publicaciones.length,
      candidatos_publicaciones: publicaciones.slice(0, 30).map((articulo, indice) => ({
        indice,
        texto: (articulo.innerText || "").trim().slice(0, 1000),
        contenido: [...articulo.querySelectorAll('[data-testid="tweetText"]')]
          .map(elemento => (elemento.innerText || "").trim()),
        tiempos: [...articulo.querySelectorAll('time[datetime]')].map(elemento => ({
          datetime: elemento.getAttribute("datetime"),
          enlace: elemento.closest('a[href]')?.getAttribute('href') || ""
        })),
        enlaces: [...articulo.querySelectorAll('a[href]')].slice(0, 8)
          .map(enlace => enlace.getAttribute('href'))
      }))
    };
  }
  if (dominio === "instagram.com" || dominio.endsWith(".instagram.com")) {
    const es_visible = elemento => {
      const rectangulo = elemento.getBoundingClientRect();
      return rectangulo.width > 0 && rectangulo.height > 0;
    };
    const dialogos = [...document.querySelectorAll('[role="dialog"]')].filter(es_visible);
    const raiz = dialogos.at(-1) || document.querySelector("main") || document.body;
    const elementos_lista = [...raiz.querySelectorAll('li, [role="listitem"]')]
      .filter(es_visible)
      .filter(elemento => (elemento.innerText || "").trim().length >= 4);
    const tiempos = [...raiz.querySelectorAll("time")].filter(es_visible);
    return {
      plataforma: "Instagram",
      url: location.href,
      fecha_inspeccion: new Date().toISOString(),
      dialogo_visible: dialogos.length > 0,
      cantidad_elementos_lista: elementos_lista.length,
      cantidad_tiempos: tiempos.length,
      candidatos_lista: elementos_lista.slice(0, 40).map((elemento, indice) => ({
        indice,
        etiqueta_html: elemento.tagName.toLowerCase(),
        rol: elemento.getAttribute("role") || "",
        texto: (elemento.innerText || "").trim().slice(0, 700),
        enlaces: [...elemento.querySelectorAll("a[href]")].slice(0, 5).map(enlace => ({
          texto: (enlace.innerText || "").trim().slice(0, 80),
          href: enlace.getAttribute("href") || ""
        })),
        tiempos: [...elemento.querySelectorAll("time")].slice(0, 3).map(tiempo => ({
          texto: (tiempo.innerText || "").trim(),
          datetime: tiempo.getAttribute("datetime") || "",
          title: tiempo.getAttribute("title") || ""
        }))
      })),
      candidatos_tiempo: tiempos.slice(0, 30).map((tiempo, indice) => {
        const ancestros = [];
        let actual = tiempo;
        for (let profundidad = 0; profundidad < 9 && actual && actual !== document.body; profundidad += 1) {
          ancestros.push({
            profundidad,
            etiqueta_html: actual.tagName.toLowerCase(),
            rol: actual.getAttribute("role") || "",
            etiqueta: actual.getAttribute("aria-label") || "",
            texto: (actual.innerText || "").trim().slice(0, 800),
            enlaces: [...actual.querySelectorAll("a[href]")].slice(0, 5).map(enlace => ({
              texto: (enlace.innerText || "").trim().slice(0, 80),
              href: enlace.getAttribute("href") || ""
            }))
          });
          actual = actual.parentElement;
        }
        return {
          indice,
          datetime: tiempo.getAttribute("datetime") || "",
          ancestros
        };
      })
    };
  }
  if (dominio !== "facebook.com" && !dominio.endsWith(".facebook.com")) {
    return { error: "Abre una publicación de Facebook, Instagram o X antes de inspeccionarla." };
  }

  const es_visible = elemento => {
    const rectangulo = elemento.getBoundingClientRect();
    return rectangulo.width > 0 && rectangulo.height > 0;
  };
  const texto_corto = elemento => (elemento.innerText || "").trim().slice(0, 900);
  const dialogos = [...document.querySelectorAll('[role="dialog"]')].filter(es_visible);
  const raiz = dialogos.at(-1) || document.body;
  const articulos = [...raiz.querySelectorAll('[role="article"]')].filter(es_visible);
  const controles_responder = [...raiz.querySelectorAll('button, [role="button"]')]
    .filter(es_visible)
    .filter(elemento => /^(responder|reply)$/i.test((elemento.innerText || "").trim()));

  const candidatos_articulo = articulos.slice(0, 30).map((elemento, indice) => ({
    indice,
    etiqueta: elemento.getAttribute("aria-label") || "",
    texto: texto_corto(elemento)
  }));

  const candidatos_respuesta = controles_responder.slice(0, 30).map((elemento, indice) => {
    const ancestros = [];
    let actual = elemento;
    for (let profundidad = 0; profundidad < 6 && actual; profundidad += 1, actual = actual.parentElement) {
      const texto = texto_corto(actual);
      ancestros.push({
        profundidad,
        etiqueta_html: actual.tagName.toLowerCase(),
        rol: actual.getAttribute("role") || "",
        etiqueta: actual.getAttribute("aria-label") || "",
        texto
      });
    }
    return { indice, ancestros };
  });

  return {
    plataforma: "Facebook",
    url: location.href,
    fecha_inspeccion: new Date().toISOString(),
    dialogo_visible: dialogos.length > 0,
    cantidad_articulos: articulos.length,
    cantidad_controles_responder: controles_responder.length,
    candidatos_articulo,
    candidatos_respuesta
  };
}

document.getElementById("inspeccionar").addEventListener("click", async () => {
  const estado = document.getElementById("estado");
  const resultado = document.getElementById("resultado");
  const descargar = document.getElementById("descargar");
  estado.textContent = "Inspeccionando…";
  descargar.disabled = true;
  try {
    const [pestana] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!pestana?.id) throw new Error("No se encontró la pestaña activa.");
    const [ejecucion] = await chrome.scripting.executeScript({
      target: { tabId: pestana.id },
      func: inspeccionar_pagina
    });
    ultimo_diagnostico = ejecucion.result;
    if (ultimo_diagnostico.error) {
      estado.textContent = ultimo_diagnostico.error;
      resultado.textContent = "";
      return;
    }
    estado.textContent = ultimo_diagnostico.plataforma === "X"
      ? `${ultimo_diagnostico.cantidad_publicaciones} publicaciones detectadas en X.`
      : ultimo_diagnostico.plataforma === "Instagram"
      ? `${ultimo_diagnostico.cantidad_elementos_lista} elementos de lista y ${ultimo_diagnostico.cantidad_tiempos} fechas detectados.`
      : `${ultimo_diagnostico.cantidad_articulos} artículos y ${ultimo_diagnostico.cantidad_controles_responder} controles «Responder» detectados.`;
    resultado.textContent = JSON.stringify(ultimo_diagnostico, null, 2);
    ultimos_datos = ultimo_diagnostico;
    descargar.disabled = false;
  } catch (error) {
    ultimo_diagnostico = null;
    estado.textContent = `No se pudo inspeccionar la pestaña: ${error.message}`;
    resultado.textContent = "";
  }
});

document.getElementById("extraer").addEventListener("click", async () => {
  const estado = document.getElementById("estado");
  const resultado = document.getElementById("resultado");
  const descargar = document.getElementById("descargar");
  estado.textContent = "Extrayendo comentarios; el panel puede desplazarse hasta 90 segundos…";
  descargar.disabled = true;
  try {
    const [pestana] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!pestana?.id) throw new Error("No se encontró la pestaña activa.");
    const [ejecucion] = await chrome.scripting.executeScript({
      target: { tabId: pestana.id },
      func: extraer_comentarios_pagina
    });
    ultimos_datos = ejecucion.result;
    if (ultimos_datos.error) {
      estado.textContent = ultimos_datos.error;
      resultado.textContent = "";
      return;
    }
    estado.textContent = `${ultimos_datos.cantidad} comentarios extraídos en ${ultimos_datos.vueltas} desplazamientos.`;
    resultado.textContent = JSON.stringify(ultimos_datos.comentarios.slice(0, 10), null, 2);
    descargar.disabled = ultimos_datos.cantidad === 0;
  } catch (error) {
    ultimos_datos = null;
    estado.textContent = `No se pudo extraer: ${error.message}`;
    resultado.textContent = "";
  }
});

document.getElementById("extraer-instagram").addEventListener("click", async () => {
  const estado = document.getElementById("estado");
  const resultado = document.getElementById("resultado");
  const descargar = document.getElementById("descargar");
  descargar.disabled = true;
  try {
    const [pestana] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!pestana?.id) throw new Error("No se encontró la pestaña activa.");
    const [ejecucion] = await chrome.scripting.executeScript({target: {tabId: pestana.id}, func: extraer_instagram_pagina});
    ultimos_datos = ejecucion.result;
    if (ultimos_datos.error) {
      estado.textContent = ultimos_datos.error;
      resultado.textContent = "";
      return;
    }
    estado.textContent = `${ultimos_datos.cantidad} comentarios visibles de Instagram extraídos.`;
    resultado.textContent = JSON.stringify(ultimos_datos.comentarios.slice(0, 10), null, 2);
    descargar.disabled = ultimos_datos.cantidad === 0;
  } catch (error) {
    estado.textContent = `No se pudo extraer: ${error.message}`;
    resultado.textContent = "";
  }
});

document.getElementById("extraer-x").addEventListener("click", async () => {
  const estado = document.getElementById("estado");
  const resultado = document.getElementById("resultado");
  const descargar = document.getElementById("descargar");
  descargar.disabled = true;
  try {
    const [pestana] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!pestana?.id) throw new Error("No se encontró la pestaña activa.");
    const [ejecucion] = await chrome.scripting.executeScript({target: {tabId: pestana.id}, func: extraer_x_pagina});
    ultimos_datos = ejecucion.result;
    if (ultimos_datos.error) {
      estado.textContent = ultimos_datos.error;
      resultado.textContent = "";
      return;
    }
    estado.textContent = `${ultimos_datos.cantidad} respuestas visibles de X extraídas.`;
    resultado.textContent = JSON.stringify(ultimos_datos.comentarios.slice(0, 10), null, 2);
    descargar.disabled = ultimos_datos.cantidad === 0;
  } catch (error) {
    estado.textContent = `No se pudo extraer: ${error.message}`;
    resultado.textContent = "";
  }
});

document.getElementById("descargar").addEventListener("click", () => {
  if (!ultimos_datos) return;
  const archivo = new Blob([JSON.stringify(ultimos_datos, null, 2)], { type: "application/json" });
  const enlace = document.createElement("a");
  enlace.href = URL.createObjectURL(archivo);
  enlace.download = ultimos_datos.plataforma === "Instagram"
    ? ultimos_datos.comentarios ? "comentarios_instagram.json" : "diagnostico_comentarios_instagram.json"
    : ultimos_datos.plataforma === "X"
      ? ultimos_datos.comentarios ? "respuestas_x.json" : "diagnostico_respuestas_x.json"
    : ultimos_datos.comentarios ? "comentarios_facebook.json" : "diagnostico_comentarios_facebook.json";
  enlace.click();
  setTimeout(() => URL.revokeObjectURL(enlace.href), 1000);
});
