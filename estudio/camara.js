// El encuadre inicial usa metros relativos a la zona seleccionada y el mismo motor que el MP4.
function crearEditorCamara() {
  const id = (nombre) => document.getElementById(nombre);
  const dialogo = id('editor-camara'),
    marco = id('camara-previa');
  let guardada,
    claveGuardada,
    version = 0,
    animacion,
    origenEnsayo;
  const movimientos = {edificios:'fija', edificios3d:'recorrido'};
  let modulo;
  function clave() {
    return JSON.stringify([id('ciudad').value.trim(), selectorZona.valor(), id('orientacion').value]);
  }
  function valor() {
    return {
      zoom: id('zoom-camara').value,
      barrido: id('barrido').value,
      trayectoria: id('trayectoria').value,
      cierre_cenital: id('cierre-cenital').checked,
      cierre_municipal: id('cierre-cenital').checked && id('cierre-municipal').checked,
      inicio: activa?.id === 'edificios' ? editorPlano.inicio() : claveGuardada === clave() ? guardada : null,
    };
  }
  function actualizar() {
    if (!activa || activa.id === 'clima') return;
    const plano = activa.id === 'edificios', movimientosUI = id('trayectoria');
    if (modulo !== activa.id) {
      modulo = activa.id;
      for (const opcion of movimientosUI.options) {
        opcion.hidden = opcion.disabled = plano && opcion.value.startsWith('orbita-');
      }
      movimientosUI.value = movimientos[modulo];
    }
    id('nombre-cierre').textContent = t(plano ? 'Terminar con una vista general (+4 s)' : 'Terminar en vista cenital (+4 s)');
    const c = valor();
    id('ayuda-cenital').hidden = plano || !c.cierre_cenital || c.cierre_municipal;
    id('opcion-municipal').hidden = !c.cierre_cenital;
    id('opcion-terreno').hidden = plano;
    id('opcion-tono-terreno').hidden = plano || !id('terreno').checked;
    id('ver-cenital').hidden = plano || !c.cierre_cenital;
    id('grupo-zoom').hidden = c.trayectoria === 'fija';
    id('grupo-barrido').hidden = c.trayectoria !== 'recorrido';
    id('editar-camara').textContent = t(
      plano ? (c.inicio ? 'Editar vista inicial en 2D' : 'Elegir vista inicial en 2D')
            : (c.inicio ? 'Editar vista inicial en 3D' : 'Elegir vista inicial en 3D'),
    );
    id('quitar-camara').hidden = !c.inicio;
  }
  const visor = () => marco.contentWindow?.editorCamara;
  function detener() {
    cancelAnimationFrame(animacion);
    if (origenEnsayo && visor()) visor().situar(origenEnsayo);
    origenEnsayo = null;
    marco.inert = false;
    id('ensayar').textContent = t('Probar movimiento');
  }
  function herramienta(modo) {
    detener();
    visor().herramienta(modo);
    id('girar-camara').setAttribute('aria-pressed', String(modo === 'girar'));
    id('mover-camara').setAttribute('aria-pressed', String(modo === 'mover'));
  }
  id('editar-camara').onclick = async () => {
    if (!id('ciudad').reportValidity()) return;
    if (activa.id === 'edificios') { await editorPlano.abrir(); return; }
    const token = ++version;
    id('camara-controles').hidden = true;
    id('camara-estado').textContent = t('Preparando la vista 3D del municipio…');
    id('marco-camara').style.setProperty(
      '--proporcion',
      id('orientacion').value === 'horizontal' ? 16 / 9 : 9 / 16,
    );
    dialogo.showModal();
    try {
      const anio = (k) => (id(k).value === '' ? null : Number(id(k).value));
      const data = await consultar('/api/edificios3d/previsualizar', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ciudad: id('ciudad').value.trim(),
          zona: selectorZona.valor(),
          idioma,
          desde: anio('desde'),
          hasta: anio('hasta'),
          orientacion: id('orientacion').value,
          paleta: paletaActual,
          mapaBase: baseActual(),
          terreno: id('terreno').checked,
          ...(id('terreno').checked ? {tonoTerreno: id('tono-terreno').value} : {}),
          acumulativo: id('acumulativo').checked,
          camara: valor(),
        }),
      });
      if (token !== version) return;
      // El iframe necesita sus dimensiones definitivas para componer la escena.
      id('camara-controles').hidden = false;
      id('camara-controles').inert = true;
      marco.srcdoc = data.html.replace('<body>', '<body data-editor>');
    } catch (e) {
      if (token === version) id('camara-estado').textContent = e.message;
    }
  };
  window.addEventListener('message', (e) => {
    if (!dialogo.open || e.source !== marco.contentWindow) return;
    if (e.data === 'atlas-camara-error') {
      id('camara-controles').hidden = true;
      id('camara-estado').textContent = t('La vista previa necesita WebGL 2.');
    } else if (e.data === 'atlas-camara-lista' && visor()) {
      id('camara-estado').textContent = '';
      id('camara-controles').inert = false;
      herramienta('girar');
    }
  });
  id('girar-camara').onclick = () => herramienta('girar');
  id('mover-camara').onclick = () => herramienta('mover');
  id('acercar-camara').onclick = () => {
    detener();
    visor().zoom(1.2);
  };
  id('alejar-camara').onclick = () => {
    detener();
    visor().zoom(1 / 1.2);
  };
  id('ensayar').onclick = () => {
    if (origenEnsayo) {
      detener();
      return;
    }
    const v = visor(),
      inicio = performance.now();
    origenEnsayo = v.leer();
    marco.inert = true;
    id('ensayar').textContent = t('Volver al inicio');
    function avanzar(ahora) {
      const t = Math.min(1, (ahora - inicio) / (1000 * v.duracionEnsayo));
      v.recorrer(t, origenEnsayo);
      if (t < 1) animacion = requestAnimationFrame(avanzar);
    }
    animacion = requestAnimationFrame(avanzar);
  };
  id('guardar-camara').onclick = () => {
    detener();
    guardada = visor().leer();
    claveGuardada = clave();
    actualizar();
    dialogo.close();
  };
  id('ver-cenital').onclick = () => {
    detener();
    const v = visor();
    origenEnsayo = v.leer();
    marco.inert = true;
    v.recorrer(1, origenEnsayo);
    id('ensayar').textContent = t('Volver al inicio');
  };
  id('quitar-camara').onclick = () => {
    if (activa.id === 'edificios') editorPlano.quitar();
    else guardada = claveGuardada = null;
    actualizar();
  };
  id('cerrar-camara').onclick = () => dialogo.close();
  dialogo.addEventListener('close', () => {
    ++version;
    detener();
    marco.removeAttribute('srcdoc');
  });
  id('trayectoria').addEventListener('change', () => {
    movimientos[modulo] = id('trayectoria').value;
    actualizar();
  });
  id('orientacion').addEventListener('change', actualizar);
  id('cierre-cenital').addEventListener('change', actualizar);
  id('cierre-municipal').addEventListener('change', actualizar);
  id('terreno').addEventListener('change', actualizar);
  id('ciudad').addEventListener('input', actualizar);
  id('selector').addEventListener('close', actualizar);
  id('quitar-zona').addEventListener('click', actualizar);
  return { valor, actualizar };
}
