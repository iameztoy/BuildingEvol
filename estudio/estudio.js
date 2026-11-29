const el = id => document.getElementById(id);
let idioma = 'es';
let ingles = {};
const t = texto => idioma === 'en' ? (ingles[texto] ?? texto) : texto;
const locale = () => idioma === 'en' ? 'en-GB' : 'es-ES';
const ejemploLocal = ejemplo => idioma === 'en' ? ejemplo.en : ejemplo;
const archivos = {'timelapse.mp4':'Vídeo MP4', 'portada.jpg':'Portada', 'publicacion.txt':'Texto', 'datos.json':'Ficha de datos', 'fuente.json':'Serie original', 'escena.html':'Explorar en 3D'};
const selectorZona = crearSelectorZona();
const editorPlano = crearEditorPlano();
const editorCamara = crearEditorCamara();
const catalogo = new Map();
const ediciones = new Map();
let activa;
let estiloActual;
let muestraActual;
let fpsInicial;
let ocupado = false;
let viendoEjemplo = true;
let urbanas, termicas, paletaActual, epocas, mapasBase, creditoBase;
const grupoPaleta = () => activa.id === 'clima' ? termicas : urbanas;
const baseActual = () => el('mapa-base-estilo').value;
const efectos = {rasante:'Luz rasante de tarde', bruma:'Bruma suave a distancia', reflejo:'Reflejo tenue en el agua'};
function atmosferaActual() {
  return {rasante:el('rasante').checked, bruma:el('bruma').checked,
    reflejo:baseActual() !== 'clasico' && el('reflejo').checked};
}
function actualizarReflejo() {
  const sinAgua = baseActual() === 'clasico';
  el('reflejo').disabled = ocupado || sinAgua;
  el('ayuda-reflejo').hidden = !sinAgua;
  if (sinAgua) el('reflejo').checked = false;
}
const nombreDiseno = diseno => t(diseno === 'superpuesto' ? 'Superpuestos al mapa' : 'Lámina clásica');

function opcionesBase() {
  const seleccion = localStorage.getItem('atlas-mapa-base');
  el('mapa-base-estilo').replaceChildren(...Object.entries(mapasBase).map(([id, nombre]) => new Option(t(nombre), id)));
  if (Object.hasOwn(mapasBase, seleccion)) el('mapa-base-estilo').value = seleccion;
  actualizarReflejo();
}
el('mapa-base-estilo').addEventListener('change', () => {
  localStorage.setItem('atlas-mapa-base', baseActual());
  actualizarReflejo();
  mostrarMetodo();
  mostrarMuestraPaleta();
});

function mostrarMetodo() {
  const agua = activa.id !== 'clima' && baseActual() !== 'clasico';
  el('metodo').textContent = t(activa.metodo) + (agua ? ' ' + t('El agua representa la cartografía actual durante todo el recorrido.') : '');
}

function mostrarMuestraPaleta() {
  if (!activa) return;
  const modulo = estiloActual?.id || activa.id;
  el('ver-paleta').querySelector('summary').textContent = t(activa.id === 'clima' ? 'Vista previa de la paleta' : 'Vista previa del mapa y la paleta');
  if (!el('ver-paleta').open) return;
  const sufijo = activa.id !== 'clima' && baseActual() !== 'clasico' ? '-' + baseActual() : '';
  el('imagen-paleta').src = '/paletas/' + modulo + '/' + paletaActual + sufijo + '.webp';
  const clima = activa.id === 'clima', paleta = grupoPaleta().opciones.get(paletaActual);
  const lugar = clima ? t('Sevilla · Anomalía mensual') : t('Bilbao · Año de construcción');
  el('pie-paleta').textContent = lugar + ' · ' + t(paleta.nombre) + (clima ? '' : ' · ' + t(mapasBase[baseActual()]));
  el('credito-muestra').textContent = sufijo ? creditoBase : '';
  const leyenda = el('leyenda-paleta');
  leyenda.classList.toggle('continua', clima);
  const tonos = clima ? paleta.anomalias : paleta.epocas;
  leyenda.style.setProperty('--escala', 'linear-gradient(90deg,' + tonos.join(',') + ')');
  leyenda.replaceChildren(...(clima ? ['≤ −3 °C','0 °C','≥ +3 °C'] : epocas.map(t)).map((texto,i) => {
    const item = document.createElement('li');
    item.style.setProperty('--periodo', tonos[i]);
    item.textContent = texto;
    return item;
  }));
}

function mostrarOpcionesPaleta() {
  const clima = activa.id === 'clima';
  const grupo = grupoPaleta(), guardada = localStorage.getItem(grupo.clave);
  paletaActual = grupo.opciones.has(guardada) ? guardada : grupo.inicial;
  el('paleta-form').querySelector('legend').textContent = t(clima ? 'Paleta de temperatura' : 'Paleta de colores');
  el('paletas').classList.toggle('termicas', clima);
  el('paletas').replaceChildren(...Array.from(grupo.opciones.values(), p => {
    const etiqueta = document.createElement('label'), radio = document.createElement('input');
    radio.type = 'radio'; radio.name = 'paleta'; radio.value = p.id; radio.checked = p.id === paletaActual;
    radio.addEventListener('change', () => {
      paletaActual = p.id;
      localStorage.setItem(grupo.clave, p.id);
      mostrarMuestraPaleta();
    });
    const escala = document.createElement('span');
    escala.setAttribute('aria-hidden', 'true');
    const colores = clima ? p.anomalias : p.epocas;
    const paradas = clima ? colores : colores.map((c, i) => c + ' ' +
      (100 * i / colores.length) + '% ' + (100 * (i + 1) / colores.length) + '%');
    escala.style.background = 'linear-gradient(90deg,' + paradas.join(',') + ')';
    etiqueta.append(radio, escala, t(p.nombre));
    return etiqueta;
  }));
  mostrarMuestraPaleta();
}

el('ver-paleta').addEventListener('toggle', mostrarMuestraPaleta);

// La primera variante conserva la clave de las ediciones guardadas antes del selector.
function claveEdicion(app, estilo, lengua = idioma) {
  const base = estilo && estilo !== app.estilos[0]?.id ? app.id + '-' + estilo : app.id;
  return lengua === 'en' ? base + '-en' : base;
}

function esDistritoNYC() {
  const nombre = el('ciudad').value.split(',')[0].trim().toLowerCase();
  return ['brooklyn','manhattan','queens','bronx','the bronx','staten island'].includes(nombre);
}
function ambitoCompleto() { return t(esDistritoNYC() ? 'Distrito completo' : 'Municipio completo'); }

function ejemploActual() {
  return ejemploLocal(muestraActual || estiloActual?.ejemplo || activa.ejemplo);
}

async function consultar(url, opciones) {
  const r = await fetch(url, {cache:'no-store', ...opciones, headers:{'Accept-Language':idioma, ...opciones?.headers}});
  const data = await r.json();
  if (!r.ok) throw new Error(t(data.error || 'El estudio no ha podido completar la consulta.'));
  return data;
}

function archivoEdicion(edicion, nombre) {
  const url = edicion.base + nombre;
  return edicion.revisionColor ? url + '?color=' + encodeURIComponent(edicion.revisionColor) : url;
}

function mostrar(edicion, ejemplo) {
  viendoEjemplo = ejemplo;
  const cierreAnterior = edicion.cierreCenital && !edicion.cierrePantallaCompleta;
  el('reeditar-color').hidden = ejemplo || activa.id !== 'edificios3d' ||
    (!cierreAnterior && edicion.revisionColor === activa.ejemplo.revisionColor);
  const url = new URL(location.href);
  if (muestraActual && ejemplo) url.searchParams.set('muestra', muestraActual.carpeta);
  else url.searchParams.delete('muestra');
  history.replaceState(null, '', url);
  if (muestraActual) el('muestra').value = ejemplo ? muestraActual.carpeta : '';
  el('fuente').href = edicion.fuente || activa.fuente;
  el('alternar').hidden = !ediciones.has(claveEdicion(activa, estiloActual?.id));
  el('alternar').textContent = ejemplo ? t('Volver a mi vídeo') : t('Ver el ejemplo de') + ' ' + ejemploActual().nombre;
  const v = el('video');
  v.pause();
  v.parentElement.classList.toggle('apaisado', edicion.orientacion === 'horizontal');
  v.poster = archivoEdicion(edicion, 'portada.jpg');
  v.src = archivoEdicion(edicion, 'timelapse.mp4');
  v.setAttribute('aria-label', t(estiloActual?.nombre || activa.titulo) + ' · ' + edicion.nombre);
  el('nombre').textContent = edicion.nombre;
  let periodo = edicion.desde + '–' + edicion.hasta;
  if (activa.id === 'clima') {
    const fecha = new Date(edicion.hasta, (edicion.hastaMes ?? 12) - 1, 1);
    const fin = fecha.toLocaleDateString(locale(), {month:'long', year:'numeric'});
    const enero = new Date(edicion.desde, 0, 1).toLocaleDateString(locale(), {month:'long'});
    periodo = edicion.desde === edicion.hasta ? (edicion.hastaMes === 1 ? fin : enero + '–' + fin) : edicion.desde + ' – ' + fin;
    if (edicion.mesEnCurso) periodo += ' (' + t('mes en curso') + ')';
  }
  el('periodo').textContent = (ejemplo ? t('Ejemplo') + ' · ' : '') + periodo + ' · ' + edicion.segundos + ' s · ' + (edicion.fps ?? fpsInicial) + ' fps';
  if (edicion.orientacion === 'horizontal') el('periodo').textContent += ' · ' + t('Apaisado · 16:9');
  if (activa.id === 'edificios') el('periodo').textContent += ' · ' + nombreDiseno(edicion.diseno);
  if (estiloActual) el('periodo').textContent += ' · ' + t(estiloActual.nombre);
  if (edicion.cierreMunicipal && !edicion.anchoCenitalKm) el('periodo').textContent += ' · ' + t(edicion.distrito ? 'Distrito completo' : 'Municipio completo');
  else if (edicion.anchoCenitalKm) el('periodo').textContent += ' · ' + t('Plano cenital final') + ' · ' + edicion.anchoCenitalKm.toLocaleString(locale(), {maximumFractionDigits:2}) + ' km';
  else if (edicion.anchoKm) el('periodo').textContent += ' · ' + t('Zona de') + ' ' + edicion.anchoKm.toLocaleString(locale(), {maximumFractionDigits:2}) + ' km';
  if (edicion.acumulativo) el('periodo').textContent += ' · ' + t('Con curva acumulada');
  if (edicion.ambitoRecuento) el('periodo').textContent += ' · ' + t(edicion.ambitoRecuento === 'municipio_completo'
    ? (edicion.distrito ? 'Recuentos del distrito completo' : 'Recuentos del municipio completo') : 'Recuentos del área seleccionada');
  for (const [id, etiqueta] of Object.entries(efectos)) {
    if (edicion.atmosfera?.[id]) el('periodo').textContent += ' · ' + t(etiqueta);
  }
  if (edicion.cierreCenital) el('periodo').textContent += ' · ' + t(activa.id === 'edificios' ? 'Cierre con vista general' : 'Cierre cenital');
  if (activa.id !== 'clima') el('periodo').textContent += ' · ' + t(mapasBase[edicion.mapaBase || 'clasico']);
  if (edicion.terreno) el('periodo').textContent += ' · ' + t('Relieve del terreno') +
    (edicion.tonoTerreno ? ' · ' + t(edicion.tonoTerreno === 'grafito' ? 'Grafito oscuro' : 'Mineral claro') : '');
  const grupo = grupoPaleta();
  // Las primeras ediciones de Clima también ofrecían las paletas urbanas.
  const publicada = grupo.opciones.get(edicion.paleta || grupo.inicial) || urbanas.opciones.get(edicion.paleta);
  if (publicada) el('periodo').textContent += ' · ' + t('Paleta') + ' ' + t(publicada.nombre);
  el('archivos').replaceChildren(...edicion.archivos.map(f => {
    const a = document.createElement('a');
    a.href = archivoEdicion(edicion, f); a.download = idioma === 'en' ? ({'portada.jpg':'cover.jpg','publicacion.txt':'caption.txt','datos.json':'data.json','fuente.json':'source.json'}[f] || f) : f; a.textContent = t(archivos[f] || f);
    if (f === 'vuelo.mp4') a.textContent = t('Ver el vuelo en {anio}').replace('{anio}', edicion.hasta);
    if (f === 'escena.html' || f === 'vuelo.mp4') {
      a.removeAttribute('download'); a.target = '_blank'; a.rel = 'noopener';
    }
    if (edicion.bytes?.[f]) a.append(' · ' + volumenCamara(edicion.bytes[f]));
    return a;
  }));
}

function seleccionarEstilo(estilo) {
  estiloActual = activa.estilos.find(e => e.id === estilo) || activa.estilos[0];
  mostrarOpcionesPaleta();
  document.querySelectorAll('[name="estilo"]').forEach(r => r.checked = r.value === estiloActual?.id);
  const ultima = ediciones.get(claveEdicion(activa, estiloActual?.id));
  const url = new URL(location.href);
  const pideEjemplo = muestraActual && url.searchParams.get('vista') === activa.id &&
    url.searchParams.get('muestra') === muestraActual.carpeta;
  url.searchParams.set('vista', activa.id);
  url.searchParams.set('idioma', idioma);
  if (estiloActual) {
    localStorage.setItem('atlas-estilo-' + activa.id, estiloActual.id);
    url.searchParams.set('estilo', estiloActual.id);
  } else {
    url.searchParams.delete('estilo');
  }
  history.replaceState(null, '', url);
  mostrar(pideEjemplo || !ultima ? ejemploActual() : ultima, pideEjemplo || !ultima);
  el('progreso-video').hidden = true;
  el('estado').textContent = '';
}

function opcion(grupo, id, nombre, ejemplo, cambiar) {
  const label = document.createElement('label');
  label.className = 'opcion';
  const radio = document.createElement('input');
  radio.type = 'radio'; radio.name = grupo; radio.value = id;
  radio.addEventListener('change', () => cambiar(id));
  const mini = document.createElement('i'); mini.setAttribute('aria-hidden','true');
  mini.style.backgroundImage = 'url(' + archivoEdicion(ejemploLocal(ejemplo), 'portada.jpg') + ')';
  label.append(radio,mini,t(nombre));
  return label;
}

function seleccionar(id, estilo, conservarPeriodo = false) {
  conservarPeriodo ||= !!activa && activa.id !== 'clima' && id !== 'clima';
  activa = catalogo.get(id);
  if (id === 'clima') el('ciudad').removeAttribute('list');
  else el('ciudad').setAttribute('list','lugares-edificios');
  el('ciudad').placeholder = t(id === 'clima' ? 'Ej. Valencia' : 'Ej. Bilbao, Nueva York o Brooklyn');
  const muestras = activa.muestras || [];
  const params = new URL(location.href).searchParams;
  const muestraUrl = params.get('vista') === id ? params.get('muestra') : null;
  muestraActual = muestras.find(e => e.carpeta === muestraUrl)
    || (id === 'edificios' && muestras.find(e => e.diseno === el('diseno').value)) || muestras[0];
  if (id === 'edificios' && muestraActual?.carpeta === muestraUrl) el('diseno').value = muestraActual.diseno;
  el('muestras-form').hidden = !muestras.length;
  if (muestras.length) {
    const vacia = new Option(t('Elegir ejemplo'), ''); vacia.hidden = true;
    el('muestra').replaceChildren(vacia, ...muestras.map(e =>
      new Option(id === 'edificios' ? e.nombre + ' · ' + e.desde + '–' + e.hasta + ' · ' + nombreDiseno(e.diseno) : e.nombre, e.carpeta)));
  }
  el('base-form').hidden = id === 'clima';
  el('diseno-form').hidden = id !== 'edificios';
  selectorZona.activar(id === 'edificios' || id === 'edificios3d');
  el('camara-form').hidden = id === 'clima';
  el('atmosfera').hidden = id !== 'edificios3d';
  el('opcion-acumulado').hidden = id === 'clima';
  editorCamara.actualizar();
  el('estilo-form').hidden = !activa.estilos.length;
  el('estilos').replaceChildren(...activa.estilos.map(e => opcion('estilo', e.id, e.nombre, e.ejemplo, seleccionarEstilo)));
  document.querySelectorAll('[name="visualizacion"]').forEach(r => r.checked = r.value === id);
  el('titulo').textContent = t(activa.titulo);
  el('descripcion').textContent = t(activa.descripcion);
  mostrarMetodo();
  for (const k of ['desde','hasta']) { el(k).min = activa.anioMin; if (!conservarPeriodo) el(k).value = ''; }
  seleccionarEstilo(estilo || localStorage.getItem('atlas-estilo-' + id));
}

function bloquear(valor) {
  ocupado = valor;
  el('generar').disabled = valor;
  el('idioma').disabled = valor;
  el('muestra').disabled = valor;
  el('reeditar-color').disabled = valor;
  document.querySelectorAll('form input, form select, #zona-form button, #camara-form button, [name="visualizacion"]').forEach(e => e.disabled = valor);
  el('form').setAttribute('aria-busy', String(valor));
  actualizarReflejo();
  el('estado').dataset.activo = String(valor);
}

function duracion(segundos) {
  const h = Math.floor(segundos / 3600), m = Math.floor(segundos / 60) % 60, s = segundos % 60;
  if (h) return h + ' h ' + m + ' min';
  return m ? m + ' min ' + s + ' s' : s + ' s';
}

function mostrarProgreso(trabajo) {
  const barra = el('barra-video'), listo = trabajo.estado === 'listo';
  const fase = listo ? 'finalizacion' : trabajo.fase;
  el('progreso-video').hidden = false;
  for (const paso of el('fases-video').children) {
    if (paso.dataset.fase === fase) paso.setAttribute('aria-current', 'step');
    else paso.removeAttribute('aria-current');
  }
  const porcentaje = listo ? 100 : fase === 'renderizado' ?
    Math.floor(100 * trabajo.fotogramas / trabajo.totalFotogramas) : null;
  if (porcentaje === null) barra.removeAttribute('value');
  else barra.value = porcentaje;
  el('porcentaje-video').textContent = porcentaje === null ? '' : porcentaje.toLocaleString(locale()) + ' %';
  const detalle = [];
  if (trabajo.totalFotogramas) detalle.push(t('{hechos}/{total} fotogramas')
    .replace('{hechos}', trabajo.fotogramas.toLocaleString(locale())).replace('{total}', trabajo.totalFotogramas.toLocaleString(locale())));
  if (trabajo.restanteSegundos != null) detalle.push(t('Tiempo de renderizado restante') + ' ≈ ' + duracion(trabajo.restanteSegundos));
  if (trabajo.transcurridoSegundos != null) detalle.push(t('Tiempo transcurrido') + ' ' + duracion(trabajo.transcurridoSegundos));
  el('detalle-video').textContent = detalle.join(' · ');
}

async function seguir(id) {
  let trabajo;
  while (true) {
    trabajo = await consultar('/api/trabajos/' + encodeURIComponent(id));
    if (trabajo.estado === 'error') throw new Error(trabajo.mensaje);
    mostrarProgreso(trabajo);
    if (trabajo.estado !== 'activo') break;
    if (el('estado').textContent !== trabajo.mensaje) el('estado').textContent = trabajo.mensaje;
    await new Promise(resolve => setTimeout(resolve, 800));
  }
  const clave = claveEdicion(activa, trabajo.resultado.estilo, trabajo.resultado.idioma || 'es');
  ediciones.set(clave, trabajo.resultado);
  localStorage.setItem('atlas-ultima-' + clave, JSON.stringify(trabajo.resultado));
  mostrar(trabajo.resultado, false);
  el('estado').textContent = t('Vídeo listo. Guardado en') + ' salidas/' + activa.id + '/' + trabajo.resultado.carpeta + '.';
}

async function producir(pendiente) {
  bloquear(true);
  mostrarProgreso({fase:'preparacion'});
  try {
    let id = pendiente?.id;
    if (!id) {
      el('estado').textContent = t('Preparando la edición…');
      if (!pendiente) {
        const anio = k => el(k).value === '' ? null : Number(el(k).value);
        const ciudad = el('ciudad').value;
        const estilo = estiloActual?.id;
        const solicitud = {visualizacion:activa.id, ciudad, estilo, idioma, paleta:paletaActual, fps:Number(el('fps').value), orientacion:el('orientacion').value,
          desde:anio('desde'), hasta:anio('hasta'), acumulativo:activa.id !== 'clima' && el('acumulativo').checked,
          zona:activa.id === 'clima' ? null : selectorZona.valor()};
        if (activa.id !== 'clima') {
          solicitud.mapaBase = baseActual();
          solicitud.ambito = el('ambito').value;
        }
        if (activa.id === 'edificios') solicitud.diseno = el('diseno').value;
        if (activa.id !== 'clima') solicitud.camara = editorCamara.valor();
        if (activa.id === 'edificios3d') {
          solicitud.terreno = el('terreno').checked;
          solicitud.atmosfera = atmosferaActual();
          if (solicitud.terreno) solicitud.tonoTerreno = el('tono-terreno').value;
        }
        pendiente = {app:activa.id, ciudad, estilo, idioma, solicitud, clave:crypto.randomUUID().replaceAll('-', '')};
      }
      sessionStorage.setItem('atlas-trabajo', JSON.stringify(pendiente));
      const data = await consultar('/api/trabajos', {method:'POST',
        headers:{'Content-Type':'application/json', 'Idempotency-Key':pendiente.clave}, body:JSON.stringify(pendiente.solicitud)});
      id = data.id;
      sessionStorage.setItem('atlas-trabajo', JSON.stringify({id, app:pendiente.app, ciudad:pendiente.ciudad, estilo:pendiente.estilo, idioma:pendiente.idioma}));
    }
    await seguir(id);
  } catch (e) {
    el('progreso-video').hidden = true;
    el('estado').textContent = e.message;
  }
  finally { sessionStorage.removeItem('atlas-trabajo'); bloquear(false); }
}

el('form').addEventListener('submit', e => {
  e.preventDefault();
  if (ocupado || !activa) return;
  if (el('desde').value && el('hasta').value && +el('desde').value > +el('hasta').value) {
    el('estado').textContent = t('El año inicial debe ser anterior o igual al final.'); return;
  }
  producir();
});

el('muestra').addEventListener('change', () => {
  muestraActual = activa.muestras.find(e => e.carpeta === el('muestra').value);
  if (activa.id === 'edificios' && muestraActual) el('diseno').value = muestraActual.diseno;
  mostrar(ejemploActual(), true);
});

el('diseno').addEventListener('change', () => {
  if (!viendoEjemplo || activa.id !== 'edificios') return;
  const disponibles = activa.muestras.filter(e => e.diseno === el('diseno').value);
  muestraActual = disponibles.find(e => e.nombre === muestraActual?.nombre && e.desde === muestraActual.desde
    && e.hasta === muestraActual.hasta && e.anchoKm === muestraActual.anchoKm)
    || disponibles.find(e => e.nombre === muestraActual?.nombre) || disponibles[0];
  mostrar(ejemploActual(), true);
});

el('alternar').addEventListener('click', () => {
  const siguiente = viendoEjemplo ? ediciones.get(claveEdicion(activa, estiloActual?.id)) : ejemploActual();
  if (siguiente) mostrar(siguiente, !viendoEjemplo);
});

el('reeditar-color').addEventListener('click', () => {
  if (ocupado || viendoEjemplo || activa.id !== 'edificios3d') return;
  const anterior = ediciones.get(claveEdicion(activa));
  const solicitud = {visualizacion:activa.id, ciudad:anterior.nombre, idioma, paleta:paletaActual, mapaBase:baseActual(), reeditar:anterior.carpeta};
  if (anterior.terreno && el('terreno').checked) solicitud.tonoTerreno = el('tono-terreno').value;
  solicitud.atmosfera = atmosferaActual();
  solicitud.ambito = el('ambito').value;
  producir({app:activa.id, ciudad:anterior.nombre, idioma, solicitud, clave:crypto.randomUUID().replaceAll('-', '')});
});

async function restaurar(app, estilo, lengua) {
  const id = claveEdicion(app, estilo, lengua);
  const clave = 'atlas-ultima-' + id;
  try {
    const edicion = JSON.parse(localStorage.getItem(clave));
    if (!edicion || (edicion.idioma || 'es') !== lengua || !/^[a-z0-9][a-z0-9_-]{0,127}$/.test(edicion.carpeta)) return;
    edicion.base = '/ediciones/' + app.id + '/' + edicion.carpeta + '/';
    const es3D = app.id === 'edificios3d';
    const r = await fetch(edicion.base + 'datos.json', {cache:'no-store', headers:es3D ? {} : {Range:'bytes=0-1'}});
    if (r.ok) {
      if (es3D) {
        const meta = await r.json();
        edicion.revisionColor = meta.revision_color;
        edicion.terreno = !!meta.terreno;
        edicion.atmosfera = meta.atmosfera;
        edicion.tonoTerreno = meta.terreno?.tono;
        edicion.cierrePantallaCompleta = meta.composicion_cierre === 'fotograma_completo';
        edicion.cierreCenital = !!meta.camara?.cierre_cenital;
        edicion.cierreMunicipal = !!meta.camara?.cierre_municipal;
        edicion.ambitoRecuento = meta.ambito_recuento && meta.ambito_recuento !== 'seleccion'
          ? meta.ambito_recuento : meta.opciones?.ancho_km ? 'seleccion' : 'municipio_completo';
        edicion.anchoCenitalKm = meta.ancho_cenital_km ?? (meta.ambito_recuento === 'vista_cenital_final' ? (meta.bbox_m[2] - meta.bbox_m[0]) / 1000 : null);
        edicion.mapaBase = meta.mapa_base || 'clasico';
        const tonos = Object.values(meta.leyenda || {});
        edicion.paleta = meta.paleta || Array.from(urbanas.opciones.values()).find(p =>
          p.epocas.every((color,i) => color === tonos[i]))?.id;
      }
      ediciones.set(id, edicion);
    }
    else localStorage.removeItem(clave);
  } catch { localStorage.removeItem(clave); }
}

async function iniciar() {
  const {aplicaciones, fps, ingles:catalogoIngles, paletas, paletaInicial, paletasTermicas, paletaTermicaInicial, epocas:etiquetas, mapasBase:bases, mapaBaseInicial, creditoBase:credito} = await consultar('/api/estudio');
  mapasBase = bases;
  creditoBase = credito;
  if (!Object.hasOwn(bases, localStorage.getItem('atlas-mapa-base'))) localStorage.setItem('atlas-mapa-base', mapaBaseInicial);
  epocas = etiquetas;
  const grupo = (lista, inicial, clave) => ({opciones: new Map(lista.map(p => [p.id, p])), inicial, clave});
  urbanas = grupo(paletas, paletaInicial, 'atlas-paleta');
  termicas = grupo(paletasTermicas, paletaTermicaInicial, 'atlas-paleta-clima');
  ingles = catalogoIngles;
  const pendiente = JSON.parse(sessionStorage.getItem('atlas-trabajo') || 'null');
  const params = new URLSearchParams(location.search);
  const preferido = pendiente ? (pendiente.idioma || 'es') : (params.get('idioma') || localStorage.getItem('atlas-idioma'));
  idioma = preferido === 'en' ? 'en' : 'es';
  // Guardar los nodos de la plantilla antes de insertar nombres de lugares o resultados.
  const plantilla = [];
  const walker = document.createTreeWalker(document.documentElement, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const nodo = walker.currentNode, original = nodo.data, clave = original.trim();
    if (Object.hasOwn(ingles, clave)) plantilla.push(() => { nodo.data = original.replace(clave, t(clave)); });
  }
  for (const elem of document.querySelectorAll('[placeholder], [aria-label], [title]')) {
    for (const attr of ['placeholder','aria-label','title']) {
      const original = elem.getAttribute(attr);
      if (original && Object.hasOwn(ingles, original)) plantilla.push(() => elem.setAttribute(attr, t(original)));
    }
  }
  function traducirFormulario() {
    document.documentElement.lang = idioma;
    el('idioma').value = idioma;
    plantilla.forEach(aplicar => aplicar());
    opcionesBase();
    selectorZona.traducir();
    el('opciones').replaceChildren(...aplicaciones.map(app => opcion('visualizacion', app.id, app.etiqueta, app.ejemplo, seleccionar)));
  }
  fpsInicial = fps.inicial;
  const campo = el('fps');
  campo.min = fps.min; campo.max = fps.max;
  const guardado = Number(localStorage.getItem('atlas-fps'));
  campo.value = Number.isInteger(guardado) && guardado >= fps.min && guardado <= fps.max ? guardado : fps.inicial;
  campo.addEventListener('change', () => {
    if (campo.validity.valid) localStorage.setItem('atlas-fps', campo.value);
  });
  for (const app of aplicaciones) {
    catalogo.set(app.id,app);
  }
  traducirFormulario();
  el('idioma').addEventListener('change', e => {
    idioma = e.target.value;
    localStorage.setItem('atlas-idioma', idioma);
    traducirFormulario();
    seleccionar(activa.id, estiloActual?.id, true);
  });
  await Promise.all(aplicaciones.flatMap(app => (app.estilos.length ? app.estilos.map(e => e.id) : [null])
    .flatMap(estilo => ['es','en'].map(lengua => restaurar(app, estilo, lengua)))));
  const id = pendiente?.app || params.get('vista');
  seleccionar(catalogo.has(id) ? id : aplicaciones[0].id, pendiente?.estilo || params.get('estilo'));
  bloquear(false);
  if (pendiente) { el('ciudad').value = pendiente.ciudad; await producir(pendiente); }
}
iniciar().catch(e => el('estado').textContent = e.message);
