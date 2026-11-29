// El centro se expresa como fracción del plano municipal, con el norte arriba.
function crearSelectorZona() {
  const id = nombre => document.getElementById(nombre);
  const dialogo = id('selector'), mapa = id('mapa-ventana'), usar = id('usar-zona');
  const inicio = {x: 0.5, y: 0.5, zoom: 1};
  const numero = (v, digitos = 1) => v.toLocaleString(locale(), {maximumFractionDigits: digitos, useGrouping:"always"});
  const distancia = m => m >= 1000 ? numero(m / 1000, 2) + ' km' : numero(m, 0) + ' m';
  const limitar = (v, min, max) => Math.max(min, Math.min(v, max));
  let ciudad, ref, seleccion, camara = inicio, detalle, calles, arrastre, temporizador;
  let carga, consultando = false, callejero = false, falloCalles = false;
  const enviar = (url, cuerpo) => consultar('/api/edificios/' + url, {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({...cuerpo, idioma, paleta:paletaActual, mapaBase:baseActual()})
  });
  const ancho = () => ref.limites[2] - ref.limites[0];
  const maxZoom = () => Math.max(1, ancho() / 50);
  const zona = vista => ({referencia: ref.referencia, ...vista});
  const conCierre = () => activa.id === 'edificios3d' && id('cierre-cenital').checked;

  function resumen() {
    id('zona-actual').textContent = seleccion ? distancia(ancho() / seleccion.zoom) + ' ' + t('de ancho') : ambitoCompleto();
    id('elegir-zona').textContent = seleccion ? t('Editar zona en el mapa') : t('Elegir zona en el mapa');
    id('quitar-zona').hidden = !seleccion;
  }

  function leyenda() {
    id('mapa-leyenda').replaceChildren(...Object.entries(ref.leyenda).map(([epoca, color]) => {
      const item = document.createElement('li');
      item.style.setProperty('--periodo', color);
      item.textContent = t(epoca);
      return item;
    }));
  }

  function situar(img, vista) {
    img.style.width = 100 * camara.zoom / vista.zoom + '%';
    img.style.left = (50 + 100 * (vista.x - camara.x) * camara.zoom) + '%';
    img.style.top = (50 + 100 * (vista.y - camara.y) * camara.zoom) + '%';
  }

  function pintar() {
    situar(id('mapa-base'), inicio);
    if (detalle) situar(id('mapa-detalle'), detalle.camara);
    id('mapa-detalle').hidden = !detalle || camara.zoom === 1;
    if (calles) situar(id('mapa-calles'), calles);
    id('mapa-calles').hidden = !callejero || !calles;
    id('mapa-credito').textContent = callejero && calles ? (ref.nyc ? 'USGS · The National Map' : t('Callejero © Sistema Cartográfico Nacional · CC BY 4.0')) : [ref.credito, ref.creditoAgua].filter(Boolean).join(' · ');
    id('capa-calles').setAttribute('aria-pressed', String(callejero));
    id('mapa-leyenda').hidden = callejero && !!calles;
    id('capa-huellas').setAttribute('aria-pressed', String(!callejero));
    const metros = ancho() / camara.zoom;
    id('mapa-medida').textContent = distancia(metros) + ' ' + t('de ancho');
    let paso = 10 ** Math.floor(Math.log10(metros / 5));
    if (paso * 5 <= metros / 5) paso *= 5;
    else if (paso * 2 <= metros / 5) paso *= 2;
    id('escala-mapa').textContent = distancia(paso);
    id('escala-mapa').style.width = (100 * paso / metros) + '%';
    id('mapa-mas').disabled = camara.zoom >= maxZoom();
    id('mapa-menos').disabled = camara.zoom <= 1;
    const cantidad = camara.zoom === 1 ? ref.fechados : detalle?.camara === camara ? detalle.fechados : null;
    const final = conCierre() && camara.zoom > 1 && detalle?.camara === camara ? detalle.cenital : null;
    const municipal = id('cierre-cenital').checked && id('cierre-municipal').checked;
    usar.disabled = !(municipal ? ref.fechados : final ? final.fechados : cantidad);
    let estado = cantidad === null ? t('Actualizando huellas…') : cantidad === 0
      ? t('Esta zona no contiene edificios fechados. Mueve el mapa o aléjate.')
      : numero(cantidad, 0) + ' ' + t('edificios con fecha en la edición actual.');
    if (final) estado = t('Plano cenital automático') + ' · ' + distancia(final.ancho) + ' ' + t('de ancho')
      + ' · ' + numero(final.fechados, 0) + ' ' + t('edificios con fecha en la edición actual.');
    if (municipal) estado = (activa.id === 'edificios3d' ? t('Plano cenital automático') + ' · ' : '')
      + ambitoCompleto() + ' · ' + numero(ref.fechados, 0) + ' ' + t('edificios con fecha en la edición actual.');
    else if (camara.zoom > 1 && cantidad !== null && id('ambito').value === 'municipio') {
      estado += ' · ' + ambitoCompleto() + ' · ' + numero(ref.fechados, 0) + ' ' + t('edificios con fecha en la edición actual.');
    }
    if (falloCalles) estado += ' ' + t('El callejero no está disponible.');
    id('mapa-estado').textContent = estado;
  }

  function cargarCalles() {
    if (!callejero || !ref || !dialogo.open) return;
    const vista = camara, anterior = ref;
    const [oeste, sur, este, norte] = ref.limites;
    const cx = oeste + (este - oeste) * vista.x, cy = norte - (norte - sur) * vista.y;
    const dx = (este - oeste) / (2 * vista.zoom), dy = (norte - sur) / (2 * vista.zoom);
    const url = new URL(ref.nyc ? 'https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer/export' : 'https://www.ign.es/wms-inspire/ign-base');
    const escala = Math.max(3, Math.round(mapa.clientWidth / 108));
    url.search = new URLSearchParams(ref.nyc ? {
      bbox:[cx-dx, cy-dy, cx+dx, cy+dy].join(','), bboxSR:ref.epsg, imageSR:ref.epsg,
      size:[108*escala, 85*escala].join(','), format:'jpg', f:'image'
    } : {
      SERVICE:'WMS', VERSION:'1.3.0', REQUEST:'GetMap', LAYERS:'IGNBaseTodo', STYLES:'',
      CRS:'EPSG:' + ref.epsg, BBOX:[cx-dx, cy-dy, cx+dx, cy+dy].join(','),
      WIDTH:108 * escala, HEIGHT:85 * escala, FORMAT:'image/jpeg'
    });
    const img = new Image();
    const vigente = () => dialogo.open && callejero && ref === anterior && vista === camara;
    img.onload = () => {
      if (!vigente()) return;
      id('mapa-calles').src = img.src;
      calles = vista;
      pintar();
    };
    img.onerror = () => {
      if (!vigente()) return;
      callejero = false;
      falloCalles = true;
      pintar();
    };
    img.src = url.href;
  }

  async function actualizarDetalle() {
    if (consultando || !dialogo.open || !ref || camara.zoom === 1 || detalle?.camara === camara) return;
    const vista = camara, anterior = ref;
    consultando = true;
    try {
      const r = await enviar('vista', {ciudad, zona: zona(vista), cenital: conCierre(), orientacion: id('orientacion').value});
      if (dialogo.open && ref === anterior && camara === vista) {
        id('mapa-detalle').src = r.imagen;
        detalle = {camara: vista, fechados: r.fechados, cenital: r.cenital};
        pintar();
      }
    } catch (error) {
      if (dialogo.open && ref === anterior && camara === vista) {
        id('mapa-estado').textContent = error.message;
        id('reintentar-mapa').hidden = false;
      }
    } finally {
      consultando = false;
      if (dialogo.open && (camara !== vista || ref !== anterior)) actualizarDetalle();
    }
  }

  function actualizar() {
    clearTimeout(temporizador);
    temporizador = setTimeout(() => { actualizarDetalle(); cargarCalles(); }, 180);
  }

  function mover(x, y, zoom) {
    zoom = limitar(zoom, 1, maxZoom());
    const borde = 0.5 / zoom;
    camara = {x: limitar(x, borde, 1-borde), y: limitar(y, borde, 1-borde), zoom};
    pintar();
    actualizar();
  }

  function acercar(factor, px = 0.5, py = 0.5) {
    const zoom = limitar(camara.zoom * factor, 1, maxZoom());
    const salto = 1 / camara.zoom - 1 / zoom;
    mover(camara.x + (px-0.5)*salto, camara.y + (py-0.5)*salto, zoom);
  }

  async function abrir() {
    if (!id('ciudad').reportValidity()) return;
    const nombre = id('ciudad').value.trim();
    if (!nombre) { id('ciudad').focus(); return; }
    if (!dialogo.open) dialogo.showModal();
    id('mapa-titulo').textContent = nombre;
    id('mapa-editor').hidden = true;
    id('reintentar-mapa').hidden = true;
    id('mapa-carga').textContent = t('Cargando las huellas del municipio…');
    try {
      const estilo = [paletaActual, baseActual()].join('/');
      const vigente = () => dialogo.open && nombre === id('ciudad').value.trim() && estilo === [paletaActual, baseActual()].join('/');
      if (!ref || ciudad !== nombre) {
        if (!carga || carga.ciudad !== nombre || carga.estilo !== estilo) {
          carga = {ciudad:nombre, estilo, promesa:enviar('referencia', {ciudad:nombre})};
        }
        const r = await carga.promesa;
        if (!vigente()) return;
        ciudad = nombre;
        ref = {...r, estilo};
      } else if (ref.estilo !== estilo) {
        const anterior = ref;
        const r = await enviar('vista', {ciudad, zona:zona(inicio)});
        if (!vigente() || ref !== anterior) return;
        ref = {...ref, ...r, estilo};
      }
      id('mapa-base').src = ref.imagen;
      leyenda();
      id('mapa-titulo').textContent = ref.nombre;
      id('mapa-carga').textContent = '';
      id('mapa-editor').hidden = false;
      detalle = calles = null;
      callejero = falloCalles = false;
      camara = seleccion || inicio;
      pintar();
      actualizar();
      mapa.focus();
    } catch (error) {
      carga = null;
      if (dialogo.open) {
        id('mapa-carga').textContent = error.message;
        id('reintentar-mapa').hidden = false;
      }
    }
  }

  id('elegir-zona').onclick = abrir;
  id('reintentar-mapa').onclick = () => { ref = seleccion = carga = null; resumen(); abrir(); };
  id('cerrar-mapa').onclick = id('cancelar-zona').onclick = () => dialogo.close();
  id('quitar-zona').onclick = () => { seleccion = null; resumen(); };
  usar.onclick = () => { seleccion = camara.zoom > 1 ? camara : null; resumen(); dialogo.close(); };
  dialogo.addEventListener('close', () => { clearTimeout(temporizador); arrastre = null; });
  id('mapa-mas').onclick = () => acercar(2);
  id('mapa-menos').onclick = () => acercar(0.5);
  id('mapa-todo').onclick = () => mover(0.5, 0.5, 1);
  id('capa-huellas').onclick = () => { callejero = falloCalles = false; pintar(); };
  id('capa-calles').onclick = () => { callejero = true; falloCalles = false; pintar(); cargarCalles(); };
  mapa.addEventListener('pointerdown', e => {
    if (e.target.closest('button') || !e.isPrimary || e.button !== 0) return;
    arrastre = {id:e.pointerId, x:e.clientX, y:e.clientY, vista:camara};
    mapa.setPointerCapture(e.pointerId);
  });
  mapa.addEventListener('pointermove', e => {
    if (!arrastre || e.pointerId !== arrastre.id) return;
    const {x, y, vista} = arrastre;
    mover(vista.x - (e.clientX-x)/mapa.clientWidth/vista.zoom, vista.y - (e.clientY-y)/mapa.clientHeight/vista.zoom, vista.zoom);
  });
  mapa.addEventListener('lostpointercapture', () => { arrastre = null; });
  function zoomEnPunto(e, factor) {
    const rect = mapa.getBoundingClientRect();
    acercar(factor, (e.clientX-rect.left)/rect.width, (e.clientY-rect.top)/rect.height);
  }
  mapa.addEventListener('dblclick', e => { if (!e.target.closest('button')) zoomEnPunto(e, 2); });
  mapa.addEventListener('wheel', e => {
    if (!e.deltaY) return;
    e.preventDefault();
    zoomEnPunto(e, Math.exp(-limitar(e.deltaY, -160, 160)*0.004));
  }, {passive:false});
  mapa.addEventListener('keydown', e => {
    if (e.target !== mapa) return;
    const pasos = {ArrowLeft:[-1,0], ArrowRight:[1,0], ArrowUp:[0,-1], ArrowDown:[0,1]};
    if (pasos[e.key]) {
      const [x,y] = pasos[e.key];
      mover(camara.x+x*0.1/camara.zoom, camara.y+y*0.1/camara.zoom, camara.zoom);
    } else if (e.key === '+' || e.key === '=') acercar(2);
    else if (e.key === '-') acercar(0.5);
    else if (e.key === 'Home') mover(0.5, 0.5, 1);
    else return;
    e.preventDefault();
  });
  id('ciudad').addEventListener('input', () => {
    if (id('ciudad').value.trim() !== ciudad) { ref = carga = seleccion = null; resumen(); }
  });
  return {
    traducir() { resumen(); if (ref) leyenda(); },
    activar(edificios) { id('zona-form').hidden = !edificios; },
    valor() { return seleccion && ciudad === id('ciudad').value.trim() ? zona(seleccion) : null; }
  };
}
