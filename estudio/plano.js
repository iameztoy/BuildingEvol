// La posición inicial se expresa en fracciones del mapa de partida.
function crearEditorPlano() {
  const dialogo = el('editor-plano'), mapa = el('mira-plano'), imagen = el('imagen-plano'), marco = el('marco-plano');
  const clave = () => JSON.stringify([el('ciudad').value.trim(), selectorZona.valor()]);
  let guardada, zonaGuardada, seleccion, inicial, animacion, mapaLocal, municipal, mostrandoMunicipio, version = 0;
  let area = [0,0,1,1];
  const inicio = () => zonaGuardada === clave() ? guardada : null;
  function consultarRecorrido(conMapa) {
    return consultar('/api/edificios/recorrido', {method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify({ciudad:el('ciudad').value.trim(), zona:selectorZona.valor(), paleta:paletaActual,
        mapaBase:baseActual(), diseno:el('diseno').value, orientacion:el('orientacion').value, ambito:el('ambito').value,
        hasta:el('hasta').value ? Number(el('hasta').value) : null, idioma,
        conMapa, camara:{...editorCamara.valor(), inicio:seleccion}})});
  }
  function encuadrar([x,y,der,inf]) {
    imagen.style.width = 100/(der-x) + '%';
    imagen.style.left = -100*x/(der-x) + '%';
    imagen.style.top = -100*y/(inf-y) + '%';
  }
  function enFotograma([izq,sup,der,inf]) {
    const ancho = der-izq, alto = inf-sup;
    const cx = area[0] + (izq+der)/2*(area[2]-area[0]), cy = area[1] + (sup+inf)/2*(area[3]-area[1]);
    return [cx-ancho/2,cy-alto/2,cx+ancho/2,cy+alto/2];
  }
  function dibujarInicio() {
    if (mostrandoMunicipio) imagen.src = mapaLocal;
    mostrandoMunicipio = false;
    encuadrar([0,0,1,1]);
    const zoom = Number(el('zoom-plano').value), lado = 1/zoom;
    const x = seleccion?.x ?? (inicial[0]+inicial[2])/2, y = seleccion?.y ?? (inicial[1]+inicial[3])/2;
    marco.hidden = false;
    marco.style.width = marco.style.height = 100*lado + '%';
    const izq = Math.max(0,Math.min(1-lado,x-lado/2)), sup = Math.max(0,Math.min(1-lado,y-lado/2));
    const [px,py] = enFotograma([izq,sup,izq+lado,sup+lado]);
    marco.style.left = 100*px + '%';
    marco.style.top = 100*py + '%';
    el('aumento-plano').textContent = ' ×' + zoom.toLocaleString(locale());
  }
  function detener() {
    ++version;
    cancelAnimationFrame(animacion);
    animacion = null;
    el('ensayar-plano').textContent = t('Probar movimiento');
    if (inicial) dibujarInicio();
  }
  function situar(x,y) {
    detener();
    seleccion = {x:Math.max(0,Math.min(1,x)),y:Math.max(0,Math.min(1,y)),aumento:Number(el('zoom-plano').value)};
    dibujarInicio();
  }
  mapa.onclick = e => {
    const r = mapa.getBoundingClientRect();
    situar(((e.clientX-r.left)/r.width-area[0])/(area[2]-area[0]), ((e.clientY-r.top)/r.height-area[1])/(area[3]-area[1]));
  };
  mapa.onkeydown = e => {
    const pasos = {ArrowLeft:[-.025,0],ArrowRight:[.025,0],ArrowUp:[0,-.025],ArrowDown:[0,.025]};
    if (!pasos[e.key]) return;
    e.preventDefault();
    situar((seleccion?.x ?? (inicial[0]+inicial[2])/2)+pasos[e.key][0], (seleccion?.y ?? (inicial[1]+inicial[3])/2)+pasos[e.key][1]);
  };
  el('zoom-plano').oninput = () => situar(seleccion?.x ?? (inicial[0]+inicial[2])/2, seleccion?.y ?? (inicial[1]+inicial[3])/2);
  el('ensayar-plano').onclick = async () => {
    if (animacion != null) { detener(); return; }
    const token = ++version;
    try {
      const {extremos:[a,b],segundosCierre} = await consultarRecorrido(false);
      if (token !== version || !dialogo.open) return;
      marco.hidden = true;
      el('ensayar-plano').textContent = t('Volver al inicio');
      const comienzo = performance.now();
      function paso(ahora) {
        const s = (ahora-comienzo)/1000, cierre = s > 3.2 && segundosCierre > 0;
        const t = Math.min(1,cierre ? (s-3.2)/(municipal?.primerCierre || segundosCierre) : s/3.2), k = t*t*(3-2*t);
        const desde = cierre ? b : a, hasta = cierre ? [0,0,1,1] : b;
        encuadrar(enFotograma(desde.map((u,i)=>(1-k)*u+k*hasta[i])));
        if (municipal && s > 3.2 + municipal.primerCierre + municipal.pausa) {
          const t2 = Math.min(1, (s-3.2-municipal.primerCierre-municipal.pausa)/municipal.movimiento);
          const k2 = t2*t2*(3-2*t2), [x,y,r,b] = municipal.barrio;
          const lado = (r-x)**(1-k2), pan = (lado-(r-x))/(1-(r-x));
          const cx = (1-pan)*(x+r)/2 + pan/2, cy = (1-pan)*(y+b)/2 + pan/2;
          if (!mostrandoMunicipio) {
            imagen.src = municipal.imagen;
            mostrandoMunicipio = true;
          }
          encuadrar([cx-lado/2,cy-lado/2,cx+lado/2,cy+lado/2]);
        }
        if (s < 3.2+segundosCierre) animacion = requestAnimationFrame(paso);
      }
      animacion = requestAnimationFrame(paso);
    } catch (e) { if (dialogo.open && token===version) el('estado-plano').textContent=e.message; }
  };
  el('guardar-plano').onclick = () => {
    guardada = seleccion;
    zonaGuardada = clave();
    dialogo.close();
    editorCamara.actualizar();
  };
  el('cerrar-plano').onclick = () => dialogo.close();
  dialogo.addEventListener('close', detener);
  async function abrir() {
    seleccion = inicio();
    inicial = null;
    el('controles-plano').hidden = true;
    el('estado-plano').textContent = t('Preparando la edición…');
    dialogo.showModal();
    const token = ++version;
    try {
      const r = await consultarRecorrido(true);
      if (token !== version || !dialogo.open) return;
      inicial = r.extremos[0];
      area = r.marcoSeleccion;
      mapa.style.setProperty('--proporcion', r.proporcion);
      imagen.src = mapaLocal = r.imagen;
      municipal = r.municipal;
      el('zoom-plano').value = seleccion?.aumento ?? 1/(inicial[2]-inicial[0]);
      dibujarInicio();
      el('estado-plano').textContent = '';
      el('controles-plano').hidden = false;
    } catch (e) { if (token === version && dialogo.open) el('estado-plano').textContent=e.message; }
  }
  return {abrir, inicio, quitar() { guardada = zonaGuardada = null; }};
}
