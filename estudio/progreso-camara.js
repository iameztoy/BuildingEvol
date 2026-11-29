// Estado de la vista previa, desde el catálogo hasta que WebGL acepta la cámara.
const fasesCamara = {
  prevision: 'Consultando el catálogo y la caché…',
  cola: 'Esperando a que termine la otra vista del mapa…',
  catalogo: 'Localizando el inventario oficial…',
  paginas: 'Descargando las huellas de Nueva York…',
  descarga: 'Descargando el inventario de edificios…',
  inventario: 'Leyendo las huellas y los años de construcción…',
  indice: 'Indexando las huellas del archivo local…',
  encuadre: 'Calculando el encuadre y el ámbito de los gráficos…',
  agua: 'Preparando la hidrografía del mapa…',
  terreno: 'Preparando el relieve del terreno…',
  alturas: 'Leyendo las alturas del archivo local…',
  malla: 'Construyendo cubiertas y fachadas…',
  empaquetado: 'Empaquetando la escena 3D…',
  entrega: 'Pasando la escena del estudio al navegador…',
  webgl: 'Abriendo la vista 3D en el navegador…',
  recuento: 'Comprobando los edificios del encuadre…',
};

function volumenCamara(bytes) {
  const formato = new Intl.NumberFormat(locale(), {maximumFractionDigits: 1});
  return bytes > 0 && bytes < 100000 ? formato.format(bytes / 1000) + ' kB' : formato.format(bytes / 1e6) + ' MB';
}

function mostrarPrevisionCamara(info, opciones) {
  const archivo = info.descargaBytes === 0
    ? t('En caché') + ' (' + volumenCamara(info.archivoBytes) + ') · 0 MB ' + t('por descargar')
    : info.descargaBytes == null ? t('El proveedor no indica el tamaño pendiente.')
    : '≈ ' + volumenCamara(info.descargaBytes) + ' ' + t('por descargar');
  const disco = info.discoBytes == null ? '' : ' · ' + t('Inventario e índice en disco') + ' ' +
    (info.discoEstimado ? '≈ ' : '') + volumenCamara(info.discoBytes);
  el('camara-descarga').textContent = archivo + (info.provincial ? ' · ' + t('Archivo provincial') : '') + disco;
  let tiempo = t('Disponible al avanzar la preparación.');
  if (info.anteriorSegundos != null) {
    tiempo = '≈ ' + duracion(Math.max(1, Math.round(info.anteriorSegundos))) + ' · ' + t('medición anterior en este equipo');
  } else if (info.archivoBytes != null && !info.provincial) {
    // Primera orientación por tamaño del archivo municipal. No incluye la conexión del usuario.
    const mb = info.archivoBytes / 1e6;
    if (info.partes && mb >= 20) {
      // Orden de magnitud para los ZIP de la DGC. En Madrid medimos ~20 s en un recorte
      // y ~173 s con las 124.155 huellas y relieve para un ZIP de 116,8 MB.
      const segundos = mb * (info.zonaLocal ? .18 : 1.5);
      const margen = n => n < 60 ? Math.max(5, 5 * Math.round(n / 5)) + ' s' : Math.round(n / 60) + ' min';
      tiempo = '≈ ' + margen(segundos * .65) + ' – ' + margen(segundos * 2.8) + ' · ' + t('orientación por tamaño y encuadre');
    } else if (mb < 2) tiempo = t('De unos segundos a un minuto.');
    else if (info.zonaLocal || mb < 20) tiempo = t('De unos segundos a varios minutos.');
    else tiempo = t('Varios minutos. El municipio completo y el relieve pueden alargar la espera.');
  }
  el('camara-estimacion').textContent = tiempo;
  el('camara-capas').textContent = [
    t('La descarga indicada corresponde al inventario. Las alturas y fachadas se calculan en tu equipo.'),
    (opciones.terreno || opciones.mapaBase !== 'clasico') ? t('Las teselas de mapa o relieve que falten se descargan aparte según el encuadre.') : '',
  ].filter(Boolean).join(' ');
}

// Cada línea contiene un evento o un fragmento acotado. La escena se carga como documento local.
async function recibirEscenaCamara(opciones, signal, avance) {
  const r = await fetch('/api/edificios3d/previsualizar', {
    method: 'POST', cache: 'no-store', signal,
    headers: {'Content-Type': 'application/json', Accept: 'application/x-ndjson', 'Accept-Language': idioma},
    body: JSON.stringify(opciones),
  });
  if (!r.ok) throw new Error(t((await r.json()).error));
  const reader = r.body.getReader(), decoder = new TextDecoder();
  const partes = [];
  let cola = '', total = null, bytes = 0, referenciaFinal, fin = false;
  function evento(linea) {
    const e = JSON.parse(linea);
    if (e.tipo === 'error') throw new Error(e.error);
    if (e.tipo === 'progreso') avance(e.fase, e.hechos, e.total);
    if (e.tipo === 'escena') {
      total = e.total;
      referenciaFinal = e.referenciaFinal;
      avance('entrega', 0, total);
    }
    if (e.tipo === 'html') {
      partes.push(e.texto);
      bytes += e.bytes;
      avance('entrega', bytes, total);
    }
    if (e.tipo === 'fin') fin = true;
  }
  try {
    while (true) {
      const {done, value} = await reader.read();
      if (done) break;
      const lineas = (cola + decoder.decode(value, {stream: true})).split('\n');
      cola = lineas.pop();
      for (const linea of lineas) evento(linea);
    }
  } catch (error) {
    await reader.cancel().catch(() => {});
    throw error;
  } finally {
    reader.releaseLock();
  }
  const documento = new Blob(partes, {type: 'text/html;charset=utf-8'});
  if (!fin || !total || documento.size !== total) throw new Error(t('La entrega de la escena se ha interrumpido.'));
  return {documento, referenciaFinal};
}
