const el = id => document.getElementById(id);
const archivos = {'timelapse.mp4':'Vídeo MP4', 'portada.jpg':'Portada', 'publicacion.txt':'Texto', 'datos.json':'Ficha de datos', 'fuente.json':'Serie original'};
const selectorZona = crearSelectorZona();
const catalogo = new Map();
const ediciones = new Map();
let activa;
let fpsInicial;
let ocupado = false;
let viendoEjemplo = true;

async function consultar(url, opciones) {
  const r = await fetch(url, {cache:'no-store', ...opciones});
  const data = await r.json();
  if (!r.ok) throw new Error(data.error || 'El estudio no ha podido completar la consulta.');
  return data;
}

function mostrar(edicion, ejemplo) {
  viendoEjemplo = ejemplo;
  el('fuente').href = edicion.fuente || activa.fuente;
  el('alternar').hidden = !ediciones.has(activa.id);
  el('alternar').textContent = ejemplo ? 'Volver a mi vídeo' : 'Ver el ejemplo de ' + activa.ejemplo.nombre;
  const v = el('video');
  v.pause();
  v.poster = edicion.base + 'portada.jpg';
  v.src = edicion.base + 'timelapse.mp4';
  v.setAttribute('aria-label', activa.titulo + ' · ' + edicion.nombre);
  el('nombre').textContent = edicion.nombre;
  let periodo = edicion.desde + '–' + edicion.hasta;
  if (activa.id === 'clima') {
    const mes = new Date(edicion.hasta, (edicion.hastaMes ?? 12) - 1, 1).toLocaleString('es-ES', {month:'long'});
    periodo = edicion.desde === edicion.hasta ? 'enero–' + mes + ' de ' + edicion.hasta : edicion.desde + ' – ' + mes + ' de ' + edicion.hasta;
    if (edicion.desde === edicion.hasta && edicion.hastaMes === 1) periodo = 'enero de ' + edicion.hasta;
    if (edicion.mesEnCurso) periodo += ' (mes en curso)';
  }
  el('periodo').textContent = (ejemplo ? 'Ejemplo · ' : '') + periodo + ' · ' + edicion.segundos + ' s · ' + (edicion.fps ?? fpsInicial) + ' fps';
  if (edicion.anchoKm) el('periodo').textContent += ' · Zona de ' + edicion.anchoKm.toLocaleString('es-ES', {maximumFractionDigits:2}) + ' km';
  if (edicion.acumulativo) el('periodo').textContent += ' · Con curva acumulada';
  el('archivos').replaceChildren(...edicion.archivos.map(f => {
    const a = document.createElement('a');
    a.href = edicion.base + f; a.download = f; a.textContent = archivos[f] || f;
    return a;
  }));
}

function seleccionar(id) {
  activa = catalogo.get(id);
  selectorZona.activar(id === 'edificios');
  el('opcion-acumulado').hidden = id !== 'edificios';
  document.querySelectorAll('[name="visualizacion"]').forEach(r => r.checked = r.value === id);
  el('titulo').textContent = activa.titulo;
  el('descripcion').textContent = activa.descripcion;
  el('metodo').textContent = activa.metodo;
  for (const k of ['desde','hasta']) { el(k).min = activa.anioMin; el(k).value = ''; }
  const ultima = ediciones.get(id);
  mostrar(ultima || activa.ejemplo, !ultima);
  el('estado').textContent = '';
  const url = new URL(location.href); url.searchParams.set('vista', id); history.replaceState(null,'',url);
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
  ediciones.set(activa.id, trabajo.resultado);
  localStorage.setItem('atlas-ultima-' + activa.id, JSON.stringify(trabajo.resultado));
  mostrar(trabajo.resultado, false);
  el('estado').textContent = 'Vídeo listo. Guardado en salidas/' + activa.id + '/' + trabajo.resultado.carpeta + '.';
}

async function producir(pendiente) {
  bloquear(true);
  try {
    let id = pendiente;
    if (!id) {
      el('estado').textContent = 'Preparando la edición…';
      const anio = k => el(k).value === '' ? null : Number(el(k).value);
      const data = await consultar('/api/trabajos', {method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({visualizacion:activa.id, ciudad:el('ciudad').value, fps:Number(el('fps').value), desde:anio('desde'), hasta:anio('hasta'),
          acumulativo:activa.id === 'edificios' && el('acumulativo').checked,
          zona:activa.id === 'edificios' ? selectorZona.valor() : null})});
      id = data.id;
      sessionStorage.setItem('atlas-trabajo', JSON.stringify({id, app:activa.id, ciudad:el('ciudad').value}));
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
  const siguiente = viendoEjemplo ? ediciones.get(activa.id) : activa.ejemplo;
  if (siguiente) mostrar(siguiente, !viendoEjemplo);
});

async function restaurar(app) {
  const clave = 'atlas-ultima-' + app.id;
  try {
    const edicion = JSON.parse(localStorage.getItem(clave));
    if (!edicion || !/^[a-z0-9][a-z0-9_-]{0,127}$/.test(edicion.carpeta)) return;
    edicion.base = '/ediciones/' + app.id + '/' + edicion.carpeta + '/';
    const r = await fetch(edicion.base + 'datos.json', {headers:{Range:'bytes=0-1'}});
    if (r.ok) ediciones.set(app.id, edicion);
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
    const label = document.createElement('label');
    label.className = 'opcion';
    const radio = document.createElement('input');
    radio.type = 'radio'; radio.name = 'visualizacion'; radio.value = app.id;
    radio.addEventListener('change', () => seleccionar(app.id));
    const mini = document.createElement('i'); mini.setAttribute('aria-hidden','true');
    mini.style.backgroundImage = 'url(' + app.ejemplo.base + 'portada.jpg)';
    label.append(radio,mini,app.etiqueta);
    el('opciones').append(label);
  }
  await Promise.all(aplicaciones.map(restaurar));
  const pendiente = JSON.parse(sessionStorage.getItem('atlas-trabajo') || 'null');
  const id = pendiente?.app || new URLSearchParams(location.search).get('vista');
  seleccionar(catalogo.has(id) ? id : aplicaciones[0].id);
  bloquear(false);
  if (pendiente) { el('ciudad').value = pendiente.ciudad; await producir(pendiente.id); }
}
iniciar().catch(e => el('estado').textContent = e.message);
