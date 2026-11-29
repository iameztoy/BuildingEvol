// El encuadre inicial usa metros relativos a la zona seleccionada y el mismo motor que el MP4.
function crearEditorCamara() {
  const id = (nombre) => document.getElementById(nombre);
  const dialogo = id('editor-camara'),
    marco = id('camara-previa');
  let guardada,
    claveGuardada,
    version = 0,
    animacion,
    origenEnsayo, editandoFinal = false, consultaRecuento, temporizadorRecuento, referenciaFinal;
  let peticion, reloj, datosAvance, inicioEspera, urlEscena;
  const finales = new Map();
  const movimientos = {edificios:'fija', edificios3d:'recorrido'};
  let modulo;
  function clave() {
    return JSON.stringify([id('ciudad').value.trim(), selectorZona.valor(), id('orientacion').value]);
  }
  function valor() {
    const cenital = id('cierre-cenital').checked, municipal = cenital && id('cierre-municipal').checked;
    return {
      zoom: id('zoom-camara').value,
      barrido: id('barrido').value,
      trayectoria: id('trayectoria').value,
      cierre_cenital: cenital,
      cierre_municipal: municipal,
      ...(activa?.id === 'edificios3d' && cenital && {encuadre_final: finales.get(claveFinal()) || null}),
      inicio: activa?.id === 'edificios' ? editorPlano.inicio() : claveGuardada === clave() ? guardada : null,
    };
  }
  function claveFinal() { return JSON.stringify([clave(), id('cierre-municipal').checked]); }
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
    id('ambito').options[0].textContent = ambitoCompleto();
    const municipal = id('ambito').value === 'municipio';
    const distrito = esDistritoNYC();
    id('ayuda-ambito').textContent = t(municipal
      ? (esDistritoNYC() ? 'El contador y los gráficos incluyen todo el distrito, incluso al acercar la cámara.' : 'El contador y los gráficos incluyen todo el municipio, incluso al acercar la cámara.')
      : c.cierre_cenital && !plano ? 'El contador y los gráficos usan el encuadre cenital final durante todo el vídeo.'
      : c.cierre_municipal ? (distrito ? 'El último plano abarca todo el distrito.' : 'El último plano abarca todo el municipio.')
      : 'El contador y los gráficos usan la zona elegida en el mapa durante todo el vídeo.');
    id('ayuda-cenital').hidden = municipal || plano || !c.cierre_cenital || c.cierre_municipal;
    id('opcion-municipal').hidden = !c.cierre_cenital;
    id('nombre-municipal').textContent = t(plano ? (distrito ? 'Segundo alejamiento al distrito completo (+4 s)' : 'Segundo alejamiento al municipio completo (+4 s)') : 'Segundo plano cenital (+4 s)');
    id('ayuda-municipal').textContent = distrito
      ? t(plano ? 'Pausa de 0,5 s entre planos. El contador y los gráficos abarcan todo el distrito desde el primer año.'
        : 'Tras una pausa de 0,5 s, el cierre automático muestra todo el distrito. Puedes ajustar el encuadre y su zoom.')
      : t(plano
      ? 'Pausa de 0,5 s entre planos. Al activarlo, el contador y los gráficos abarcan todo el municipio desde el primer año.'
      : 'Después de una pausa de 0,5 s, el cierre automático muestra todo el municipio. Puedes ajustar el último encuadre y su zoom.');
    id('opcion-terreno').hidden = plano;
    id('opcion-tono-terreno').hidden = plano || !id('terreno').checked;
    id('ver-cenital').hidden = plano || !c.cierre_cenital;
    id('opcion-encuadre-final').hidden = plano || !c.cierre_cenital;
    id('quitar-final').hidden = !c.encuadre_final;
    id('editar-final').textContent = t(c.encuadre_final ? 'Editar encuadre final' : 'Elegir encuadre final');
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
  function opcionesVista(extra) {
    const anio = (k) => (id(k).value === '' ? null : Number(id(k).value));
    return {
      ciudad: id('ciudad').value.trim(), zona: selectorZona.valor(), idioma,
      desde: anio('desde'), hasta: anio('hasta'), orientacion: id('orientacion').value,
      paleta: paletaActual, mapaBase: baseActual(), terreno: id('terreno').checked, atmosfera: atmosferaActual(),
      ...(id('terreno').checked ? {tonoTerreno: id('tono-terreno').value} : {}),
      acumulativo: id('acumulativo').checked, ambito: id('ambito').value, camara: valor(), ...extra,
    };
  }
  function pintarAvance() {
    const {fase, hechos, total, inicio, partida} = datosAvance;
    const barra = id('camara-barra'), detalles = [];
    if (total > 0) {
      const pct = Math.min(100, Math.floor(100 * hechos / total));
      barra.value = pct;
      detalles.push(pct + ' %');
    } else barra.removeAttribute('value');
    if (fase === 'malla' && total > 0) {
      const fmt = new Intl.NumberFormat(locale());
      detalles.push(fmt.format(hechos) + ' / ' + fmt.format(total) + ' ' + t('edificios'));
    } else if (['descarga', 'indice', 'alturas', 'entrega'].includes(fase) && (hechos || total)) {
      detalles.push(volumenCamara(hechos) + (total ? ' / ' + volumenCamara(total) : ''));
    }
    const ahora = performance.now(), segundos = (ahora - inicio) / 1000;
    if (segundos >= 2 && hechos > partida && total > hechos) {
      detalles.push(t('Restante en esta fase') + ' ≈ ' + duracion(Math.ceil((total-hechos)*segundos/(hechos-partida))));
    }
    detalles.push(t('Tiempo transcurrido') + ' ' + duracion(Math.floor((ahora-inicioEspera)/1000)));
    id('camara-detalle').textContent = detalles.join(' · ');
  }
  function avance(fase, hechos = 0, total = null) {
    if (fase !== datosAvance?.fase) {
      datosAvance = {fase, inicio: performance.now(), partida: hechos};
      id('camara-estado').textContent = t(fasesCamara[fase]);
    }
    Object.assign(datosAvance, {hechos, total});
    pintarAvance();
  }
  function iniciarEspera(fase) {
    clearInterval(reloj);
    inicioEspera = performance.now();
    datosAvance = null;
    id('camara-progreso').hidden = false;
    avance(fase);
    reloj = setInterval(pintarAvance, 1000);
  }
  function finEspera() {
    clearInterval(reloj);
    id('camara-progreso').hidden = true;
  }
  function contarFinal(ancla) {
    const clave = JSON.stringify(ancla);
    if (consultaRecuento?.clave === clave) return consultaRecuento.resultado;
    const anterior = consultaRecuento?.resultado, {signal} = peticion;
    const opciones = opcionesVista({soloRecuentoFinal: true, referenciaFinal, camara: {...valor(), encuadre_final: ancla}});
    const consulta = {clave};
    consultaRecuento = consulta;
    consulta.resultado = (async () => {
      // Al arrastrar, deja terminar la petición en curso y cuenta solo el último encuadre pendiente.
      if (anterior) await anterior.catch(() => {});
      if (signal.aborted || consultaRecuento !== consulta) return;
      return consultar('/api/edificios3d/previsualizar', {
        method: 'POST', signal, headers: {'Content-Type': 'application/json'}, body: JSON.stringify(opciones),
      });
    })();
    return consulta.resultado;
  }
  function esperarRecuento() {
    if (datosAvance?.fase !== 'recuento' || id('camara-progreso').hidden) iniciarEspera('recuento');
  }
  function actualizarRecuento() {
    clearTimeout(temporizadorRecuento);
    const zoom = visor().leerZoomFinal();
    id('zoom-final').value = Math.log2(zoom);
    id('aumento-final').value = new Intl.NumberFormat(locale(), {maximumFractionDigits: 2}).format(zoom) + '×';
    id('zoom-final').setAttribute('aria-valuetext', id('aumento-final').value);
    id('alejar-final').disabled = zoom <= .25;
    id('acercar-final').disabled = zoom >= 32;
    const token = version, ancla = visor().leerFinal();
    esperarRecuento();
    temporizadorRecuento = setTimeout(async () => {
      const vigente = () => dialogo.open && version === token && visor()?.leerFinal() === ancla;
      try {
        const resultado = await contarFinal(ancla);
        if (!vigente() || !resultado) return;
        const {fechados, recuento, hasta} = resultado;
        id('camara-estado').textContent = new Intl.NumberFormat(locale()).format(fechados)
          + ' ' + t('edificios en el plano final hasta') + ' ' + hasta
          + (id('ambito').value === 'municipio' ? ' · ' + ambitoCompleto() + ' · ' + new Intl.NumberFormat(locale()).format(recuento) : '');
      } catch (error) {
        if (vigente()) { id('camara-estado').textContent = error.message; consultaRecuento = null; }
      } finally {
        if (vigente()) finEspera();
      }
    }, 240);
  }
  async function abrir(final) {
    if (!id('ciudad').reportValidity()) return;
    if (activa.id === 'edificios') { await editorPlano.abrir(); return; }
    const token = ++version;
    editandoFinal = final;
    consultaRecuento = null;
    dialogo.classList.remove('recontando-final');
    id('camara-titulo').textContent = t(final ? 'Encuadre del último plano' : 'Vista inicial de la cámara');
    id('acciones-inicio').hidden = final;
    id('acciones-final').hidden = !final;
    id('alcance-final').textContent = t(id('ambito').value === 'municipio'
      ? (esDistritoNYC() ? 'El contador y los gráficos incluyen todo el distrito, incluso al acercar la cámara.' : 'El contador y los gráficos incluyen todo el municipio, incluso al acercar la cámara.')
      : valor().cierre_municipal
      ? 'El primer alejamiento es automático. Los gráficos cuentan los edificios del municipio visibles en el último encuadre.'
      : 'El contador y los gráficos se recalculan para el encuadre que guardes.');
    id('camara-controles').hidden = true;
    id('camara-prevision').hidden = true;
    id('marco-camara').style.setProperty(
      '--proporcion',
      id('orientacion').value === 'horizontal' ? 16 / 9 : 9 / 16,
    );
    dialogo.showModal();
    const opciones = opcionesVista({editarFinal: final});
    peticion = new AbortController();
    const {signal} = peticion;
    iniciarEspera('prevision');
    let info;
    try {
      info = await consultar('/api/edificios3d/prevision', {method: 'POST', signal,
        headers: {'Content-Type': 'application/json'}, body: JSON.stringify(opciones)});
    } catch (e) {
      if (token !== version || signal.aborted) return;
      info = {};
      id('camara-estado').textContent = e.message;
    }
    if (token !== version || signal.aborted) return;
    finEspera();
    if ('descargaBytes' in info) id('camara-estado').textContent = '';
    mostrarPrevisionCamara(info, opciones);
    id('camara-prevision').hidden = false;
    id('preparar-camara').onclick = async () => {
      id('camara-prevision').hidden = true;
      iniciarEspera('catalogo');
      try {
        const data = await recibirEscenaCamara(opciones, signal, (fase, hechos, total) => {
          if (token === version) avance(fase, hechos, total);
        });
        if (token !== version || signal.aborted) return;
        referenciaFinal = data.referenciaFinal;
        avance('webgl');
        id('camara-controles').hidden = false;
        id('camara-controles').inert = true;
        urlEscena = URL.createObjectURL(data.documento);
        marco.src = urlEscena;
      } catch (e) {
        if (token === version && !signal.aborted) {
          finEspera();
          id('camara-estado').textContent = e.message;
          id('camara-prevision').hidden = false;
        }
      }
    };
  }
  id('editar-camara').onclick = () => abrir(false);
  id('editar-final').onclick = () => abrir(true);
  window.addEventListener('message', (e) => {
    if (!dialogo.open || e.source !== marco.contentWindow) return;
    if (e.data === 'atlas-camara-error') {
      finEspera();
      id('camara-controles').hidden = true;
      id('camara-estado').textContent = t('La vista previa necesita WebGL 2.');
    } else if (e.data === 'atlas-camara-lista' && visor()) {
      finEspera();
      id('camara-estado').textContent = '';
      id('camara-controles').inert = false;
      if (editandoFinal) {
        dialogo.classList.add('recontando-final');
        visor().editarFinal(valor().encuadre_final);
        actualizarRecuento();
      } else herramienta('girar');
    } else if (e.data === 'atlas-final-movido' && editandoFinal && visor()) {
      actualizarRecuento();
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
  id('centrar-final').onclick = () => { visor().editarFinal(null); actualizarRecuento(); };
  id('zoom-final').oninput = (e) => visor().zoomFinal(2 ** Number(e.target.value));
  id('acercar-final').onclick = () => visor().zoomFinal(visor().leerZoomFinal() * 1.2);
  id('alejar-final').onclick = () => visor().zoomFinal(visor().leerZoomFinal() / 1.2);
  id('quitar-final').onclick = () => { finales.delete(claveFinal()); actualizar(); };
  id('guardar-final').onclick = async () => {
    const token = version, ancla = visor().leerFinal();
    clearTimeout(temporizadorRecuento);
    id('camara-controles').inert = true;
    esperarRecuento();
    try {
      const resultado = await contarFinal(ancla);
      if (!resultado || token !== version || visor()?.leerFinal() !== ancla) return;
    } catch (error) {
      if (token === version) { id('camara-estado').textContent = error.message; consultaRecuento = null; }
      return;
    } finally {
      if (token === version) {
        if (visor()?.leerFinal() === ancla) finEspera();
        id('camara-controles').inert = false;
      }
    }
    if (ancla) finales.set(claveFinal(), ancla);
    else finales.delete(claveFinal());
    actualizar();
    dialogo.close();
  };
  dialogo.addEventListener('close', () => {
    ++version;
    clearTimeout(temporizadorRecuento);
    detener();
    peticion?.abort();
    finEspera();
    marco.removeAttribute('src');
    if (urlEscena) URL.revokeObjectURL(urlEscena);
    urlEscena = null;
  });
  id('trayectoria').addEventListener('change', () => {
    movimientos[modulo] = id('trayectoria').value;
    actualizar();
  });
  id('orientacion').addEventListener('change', actualizar);
  id('ambito').addEventListener('change', actualizar);
  id('cierre-cenital').addEventListener('change', actualizar);
  id('cierre-municipal').addEventListener('change', actualizar);
  id('terreno').addEventListener('change', actualizar);
  id('ciudad').addEventListener('input', actualizar);
  id('selector').addEventListener('close', actualizar);
  id('quitar-zona').addEventListener('click', actualizar);
  return { valor, actualizar };
}
