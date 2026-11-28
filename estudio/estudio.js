const el = id => document.getElementById(id);
const archivos = {'timelapse.mp4':'Vídeo MP4', 'portada.jpg':'Portada', 'publicacion.txt':'Texto', 'datos.json':'Ficha de datos', 'fuente.json':'Serie original'};
const selectorZona = crearSelectorZona();
const catalogo = new Map();
const ediciones = new Map();
let activa;
let estiloActual;
let fpsInicial;
let ocupado = false;
let viendoEjemplo = true;

// La primera variante conserva la clave de las ediciones guardadas antes del selector.
function claveEdicion(app, estilo) {
  return estilo && estilo !== app.estilos[0]?.id ? app.id + '-' + estilo : app.id;
}

function ejemploActual() {
  return estiloActual?.ejemplo || activa.ejemplo;
}

async function consultar(url, opciones) {
  const r = await fetch(url, {cache:'no-store', ...opciones});
  const data = await r.json();
  if (!r.ok) throw new Error(data.error || 'El estudio no ha podido completar la consulta.');
  return data;
}

function mostrar(edicion, ejemplo) {
  viendoEjemplo = ejemplo;
  el('fuente').href = edicion.fuente || activa.fuente;
  el('alternar').hidden = !ediciones.has(claveEdicion(activa, estiloActual?.id));
  el('alternar').textContent = ejemplo ? 'Volver a mi vídeo' : 'Ver el ejemplo de ' + ejemploActual().nombre;
  const v = el('video');
  v.pause();
  v.poster = edicion.base + 'portada.jpg';
  v.src = edicion.base + 'timelapse.mp4';
  v.setAttribute('aria-label', (estiloActual?.nombre || activa.titulo) + ' · ' + edicion.nombre);
  el('nombre').textContent = edicion.nombre;
  let periodo = edicion.desde + '–' + edicion.hasta;
  if (activa.id === 'clima') {
    const mes = new Date(edicion.hasta, (edicion.hastaMes ?? 12) - 1, 1).toLocaleString('es-ES', {month:'long'});
    periodo = edicion.desde === edicion.hasta ? 'enero–' + mes + ' de ' + edicion.hasta : edicion.desde + ' – ' + mes + ' de ' + edicion.hasta;
    if (edicion.desde === edicion.hasta && edicion.hastaMes === 1) periodo = 'enero de ' + edicion.hasta;
    if (edicion.mesEnCurso) periodo += ' (mes en curso)';
  }
  el('periodo').textContent = (ejemplo ? 'Ejemplo · ' : '') + periodo + ' · ' + edicion.segundos + ' s · ' + (edicion.fps ?? fpsInicial) + ' fps';
  if (estiloActual) el('periodo').textContent += ' · ' + estiloActual.nombre;
  if (edicion.anchoKm) el('periodo').textContent += ' · Zona de ' + edicion.anchoKm.toLocaleString('es-ES', {maximumFractionDigits:2}) + ' km';
  if (edicion.acumulativo) el('periodo').textContent += ' · Con curva acumulada';
  el('archivos').replaceChildren(...edicion.archivos.map(f => {
    const a = document.createElement('a');
    a.href = edicion.base + f; a.download = f; a.textContent = archivos[f] || f;
    return a;
  }));
}

function seleccionarEstilo(estilo) {
  estiloActual = activa.estilos.find(e => e.id === estilo) || activa.estilos[0];
  document.querySelectorAll('[name="estilo"]').forEach(r => r.checked = r.value === estiloActual?.id);
  const ultima = ediciones.get(claveEdicion(activa, estiloActual?.id));
  mostrar(ultima || ejemploActual(), !ultima);
  const url = new URL(location.href);
  url.searchParams.set('vista', activa.id);
  if (estiloActual) {
    localStorage.setItem('atlas-estilo-' + activa.id, estiloActual.id);
    url.searchParams.set('estilo', estiloActual.id);
  } else {
    url.searchParams.delete('estilo');
  }
  history.replaceState(null, '', url);
  el('estado').textContent = '';
}

function opcion(grupo, id, nombre, ejemplo, cambiar) {
  const label = document.createElement('label');
  label.className = 'opcion';
  const radio = document.createElement('input');
  radio.type = 'radio'; radio.name = grupo; radio.value = id;
  radio.addEventListener('change', () => cambiar(id));
  const mini = document.createElement('i'); mini.setAttribute('aria-hidden','true');
  mini.style.backgroundImage = 'url(' + ejemplo.base + 'portada.jpg)';
  label.append(radio,mini,nombre);
  return label;
}

function seleccionar(id, estilo) {
  activa = catalogo.get(id);
  selectorZona.activar(id === 'edificios');
  el('opcion-acumulado').hidden = id !== 'edificios';
  el('estilo-form').hidden = !activa.estilos.length;
  el('estilos').replaceChildren(...activa.estilos.map(e => opcion('estilo', e.id, e.nombre, e.ejemplo, seleccionarEstilo)));
  document.querySelectorAll('[name="visualizacion"]').forEach(r => r.checked = r.value === id);
  el('titulo').textContent = activa.titulo;
  el('descripcion').textContent = activa.descripcion;
  el('metodo').textContent = activa.metodo;
  for (const k of ['desde','hasta']) { el(k).min = activa.anioMin; el(k).value = ''; }
  seleccionarEstilo(estilo || localStorage.getItem('atlas-estilo-' + id));
}

function bloquear(valor) {
  ocupado = valor;
  el('generar').disabled = valor;
  document.querySelectorAll('form input, #zona-form button, [name="visualizacion"]').forEach(e => e.disabled = valor);
  el('form').setAttribute('aria-busy', String(valor));
  el('estado').dataset.activo = String(valor);
}

async function seguir(id) {
  let trabajo;
  while (true) {
    trabajo = await consultar('/api/trabajos/' + encodeURIComponent(id));
    if (trabajo.estado !== 'activo') break;
    el('estado').textContent = trabajo.mensaje;
    await new Promise(resolve => setTimeout(resolve, 800));
  }
  if (trabajo.estado === 'error') throw new Error(trabajo.mensaje);
  const clave = claveEdicion(activa, trabajo.resultado.estilo);
  ediciones.set(clave, trabajo.resultado);
  localStorage.setItem('atlas-ultima-' + clave, JSON.stringify(trabajo.resultado));
  mostrar(trabajo.resultado, false);
  el('estado').textContent = 'Vídeo listo. Guardado en salidas/' + activa.id + '/' + trabajo.resultado.carpeta + '.';
}

async function producir(pendiente) {
  bloquear(true);
  try {
    let id = pendiente?.id;
    if (!id) {
      el('estado').textContent = 'Preparando la edición…';
      if (!pendiente) {
        const anio = k => el(k).value === '' ? null : Number(el(k).value);
        const ciudad = el('ciudad').value;
        const estilo = estiloActual?.id;
        const solicitud = {visualizacion:activa.id, ciudad, estilo, fps:Number(el('fps').value),
          desde:anio('desde'), hasta:anio('hasta'), acumulativo:activa.id === 'edificios' && el('acumulativo').checked,
          zona:activa.id === 'edificios' ? selectorZona.valor() : null};
        pendiente = {app:activa.id, ciudad, estilo, solicitud, clave:crypto.randomUUID().replaceAll('-', '')};
        sessionStorage.setItem('atlas-trabajo', JSON.stringify(pendiente));
      }
      const data = await consultar('/api/trabajos', {method:'POST',
        headers:{'Content-Type':'application/json', 'Idempotency-Key':pendiente.clave}, body:JSON.stringify(pendiente.solicitud)});
      id = data.id;
      sessionStorage.setItem('atlas-trabajo', JSON.stringify({id, app:pendiente.app, ciudad:pendiente.ciudad, estilo:pendiente.estilo}));
    }
    await seguir(id);
  } catch (e) { el('estado').textContent = e.message; }
  finally { sessionStorage.removeItem('atlas-trabajo'); bloquear(false); }
}

el('form').addEventListener('submit', e => {
  e.preventDefault();
  if (ocupado || !activa) return;
  if (el('desde').value && el('hasta').value && +el('desde').value > +el('hasta').value) {
    el('estado').textContent = 'El año inicial debe ser anterior o igual al final.'; return;
  }
  producir();
});

el('alternar').addEventListener('click', () => {
  const siguiente = viendoEjemplo ? ediciones.get(claveEdicion(activa, estiloActual?.id)) : ejemploActual();
  if (siguiente) mostrar(siguiente, !viendoEjemplo);
});

async function restaurar(app, estilo) {
  const id = claveEdicion(app, estilo);
  const clave = 'atlas-ultima-' + id;
  try {
    const edicion = JSON.parse(localStorage.getItem(clave));
    if (!edicion || !/^[a-z0-9][a-z0-9_-]{0,127}$/.test(edicion.carpeta)) return;
    edicion.base = '/ediciones/' + app.id + '/' + edicion.carpeta + '/';
    const r = await fetch(edicion.base + 'datos.json', {headers:{Range:'bytes=0-1'}});
    if (r.ok) ediciones.set(id, edicion);
    else localStorage.removeItem(clave);
  } catch { localStorage.removeItem(clave); }
}

async function iniciar() {
  const {aplicaciones, fps} = await consultar('/api/estudio');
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
    el('opciones').append(opcion('visualizacion', app.id, app.etiqueta, app.ejemplo, seleccionar));
  }
  await Promise.all(aplicaciones.flatMap(app => app.estilos.length
    ? app.estilos.map(e => restaurar(app, e.id)) : [restaurar(app)]));
  const pendiente = JSON.parse(sessionStorage.getItem('atlas-trabajo') || 'null');
  const params = new URLSearchParams(location.search);
  const id = pendiente?.app || params.get('vista');
  seleccionar(catalogo.has(id) ? id : aplicaciones[0].id, pendiente?.estilo || params.get('estilo'));
  bloquear(false);
  if (pendiente) { el('ciudad').value = pendiente.ciudad; await producir(pendiente); }
}
iniciar().catch(e => el('estado').textContent = e.message);
