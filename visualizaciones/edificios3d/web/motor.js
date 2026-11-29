/* The interactive view and the MP4 drive this same Three.js scene. World units are metres. */
const T = AtlasThree;
const el = (id) => document.getElementById(id);
const tr = (text) => cfg.textos[text] || text;
const editor = document.body.hasAttribute('data-editor');
const capture = location.hash === '#export' || editor;
document.body.classList.toggle('captura', capture);
document.body.classList.toggle('explorador', !capture);
document.querySelectorAll('[data-t]').forEach((e) => (e.textContent = tr(e.dataset.t)));
document.querySelectorAll('[data-aria]').forEach((e) => e.setAttribute('aria-label', tr(e.dataset.aria)));
const fmt = new Intl.NumberFormat(cfg.idioma === 'en' ? 'en-GB' : 'de-DE');
const radians = (degrees) => (degrees * Math.PI) / 180;
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const smooth = (t) => t * t * (3 - 2 * t);
function upperBound(list, x) {
  let l = 0,
    r = list.length;
  while (l < r) {
    const m = (l + r) >>> 1;
    if (list[m] <= x) l = m + 1;
    else r = m;
  }
  return l;
}
const errorText = 'La vista interactiva requiere WebGL 2. Puedes reproducir el vídeo en el estudio.';
async function leerPaquete(encoded) {
  const blocks = [];
  // Decode on base64 boundaries without expanding a whole city's binary packet into a JS array.
  for (let offset = 0; offset < encoded.length; offset += 65536) {
    const chunk = encoded.slice(offset, offset + 65536);
    if (Uint8Array.fromBase64) {
      blocks.push(Uint8Array.fromBase64(chunk));
      continue;
    }
    const str = atob(chunk),
      bytes = new Uint8Array(str.length);
    for (let i = 0; i < str.length; i++) bytes[i] = str.charCodeAt(i);
    blocks.push(bytes);
  }
  const stream = new Blob(blocks).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Response(stream).arrayBuffer();
}
async function iniciar() {
  const canvas = el('mapa'),
    frame = el('superficie');
  const renderer = new T.WebGLRenderer({
    canvas,
    antialias: true,
    alpha: false,
    powerPreference: 'high-performance',
  });
  renderer.outputColorSpace = T.SRGBColorSpace;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate = false;
  const scene = new T.Scene();
  scene.background = new T.Color(0x16232b);
  const grafito = cfg.terreno?.tono === 'grafito';
  scene.fog = new T.FogExp2(grafito ? 0x20262b : 0x33434b, 0.16 / cfg.ancho);
  const {rasante, bruma, reflejo} = cfg.atmosfera || {};
  const distanciaEnfoque = {value: 1}, vistaOblicua = {value: 0};
  // Distancia en el espacio de la cámara, compartida por el suelo, los volúmenes y sus aristas.
  function aplicarBruma(shader) {
    if (!bruma) return;
    shader.uniforms.distanciaEnfoque = distanciaEnfoque;
    shader.uniforms.vistaOblicua = vistaOblicua;
    shader.vertexShader = 'varying float profundidad;\n' + shader.vertexShader.replace(
      '#include <project_vertex>', '#include <project_vertex>\nprofundidad = -mvPosition.z;');
    shader.fragmentShader = 'varying float profundidad; uniform float distanciaEnfoque, vistaOblicua;\n' +
      shader.fragmentShader.replace('#include <fog_fragment>', `#include <fog_fragment>
        float velo = .34 * vistaOblicua * smoothstep(.66, 1.55, profundidad / distanciaEnfoque);
        gl_FragColor.rgb = mix(gl_FragColor.rgb, vec3(.52,.60,.64), velo);`);
  }
  const camera = new T.PerspectiveCamera(40, 1, 0.1, 1);
  const packet = el('malla'),
    encoded = packet.textContent.trim();
  packet.remove();
  const raw = cfg.bloques ? new ArrayBuffer(0) : await leerPaquete(encoded);
  const relieve = cfg.terreno ? await crearRelieve(cfg.terreno) : null;
  const stride = relieve ? 4 : 3;
  const floats = new Float32Array(raw),
    count = floats.length / stride;
  const points = new Float32Array(count * 3),
    colors = new Uint8Array(count * 3),
    tops = new Float32Array(count);
  const alturasLocales = relieve ? new Float32Array(count) : null;
  const palette = cfg.colores.map((code) => new T.Color(code).toArray().map((c) => Math.round(c * 255)));
  // La aparición y el color de cada superficie proceden del mismo año, también en el entorno.
  const cohortColors = cfg.anios.map((year) => palette[upperBound(cfg.limitesEpoca, year)]);
  // Las aristas reutilizan los vértices y colores de la pared que las contiene.
  const outline = new Uint32Array((count / 3) * 2),
    lineCounts = [];
  let maxHeight = 0,
    lineOffset = 0,
    cohort = 0;
  for (let i = 0; i < count; i += 3) {
    const z0 = floats[i * stride + 2],
      z1 = floats[(i+1) * stride + 2],
      z2 = floats[(i+2) * stride + 2];
    const top = Math.max(z0, z1, z2);
    maxHeight = Math.max(maxHeight, top);
    for (let j = i; j < i + 3; j++) {
      const k = j * 3, entrada = j * stride;
      points[k] = floats[entrada];
      points[k + 1] = floats[entrada + stride - 1];
      points[k + 2] = -floats[entrada + 1];
      if (relieve) alturasLocales[j] = floats[entrada + 2];
      colors.set(cohortColors[cohort], k);
      tops[j] = top;
    }
    if (top > 0 && z0 === 0 && z1 === top && z2 === top) {
      outline[lineOffset++] = i + 1;
      outline[lineOffset++] = i + 2;
    }
    if (i + 3 === cfg.vertices[cohort]) {
      lineCounts.push(lineOffset);
      cohort++;
    }
  }
  const geometry = new T.BufferGeometry();
  geometry.setAttribute('position', new T.BufferAttribute(points, 3));
  geometry.setAttribute('color', new T.BufferAttribute(colors, 3, true));
  geometry.setAttribute('roofHeight', new T.BufferAttribute(tops, 1));
  if (relieve) geometry.setAttribute('alturaLocal', new T.BufferAttribute(alturasLocales, 1));
  geometry.computeVertexNormals();
  const material = new T.MeshStandardMaterial({ vertexColors: true, roughness: 0.88, fog: false });
  // Material detailing is symbolic. Silhouettes and setbacks come exclusively from the inventory.
  material.onBeforeCompile = (s) => {
    aplicarBruma(s);
    s.vertexShader =
      'attribute float roofHeight; varying vec3 vMetric; varying vec3 vFace; varying float vTop;\n' +
      s.vertexShader;
    s.vertexShader = s.vertexShader.replace(
      '#include <begin_vertex>',
      '#include <begin_vertex>\nvMetric=position;vFace=normal;vTop=roofHeight;',
    );
    if (relieve) s.vertexShader = 'attribute float alturaLocal;\n' + s.vertexShader.replace('vMetric=position;', 'vMetric=position;vMetric.y=alturaLocal;');
    s.fragmentShader = 'varying vec3 vMetric; varying vec3 vFace; varying float vTop;\n' + s.fragmentShader;
    s.fragmentShader = s.fragmentShader.replace(
      '#include <color_fragment>',
      `#include <color_fragment>
      if (abs(vFace.y)<0.5){
        float z=vMetric.y;
        float tangent=dot(vMetric.xz,normalize(vec2(-vFace.z,vFace.x)));
        float detail=1.0-smoothstep(0.6,2.5,max(fwidth(tangent),fwidth(z)));
        float panel=abs(fract(tangent/3.2)-0.5), level=fract(z/3.1);
        float glazing=(1.0-smoothstep(.27,.38,panel))*smoothstep(.24,.37,level)*(1.0-smoothstep(.72,.86,level));
        float lip=1.0-smoothstep(.12,.6,abs(vTop-z-.34));
        diffuseColor.rgb*=mix(.70,1.,smoothstep(0.,min(14.,max(vTop,1.)),z));
        diffuseColor.rgb=mix(diffuseColor.rgb, diffuseColor.rgb*vec3(.54,.66,.76),glazing*detail*.48);
        diffuseColor.rgb*=1.+.17*lip*detail;
      }`,
    );
    // Relieve y sombras modulan la luminosidad. El tono sigue siendo el de la leyenda.
    s.fragmentShader = s.fragmentShader.replace(
      '#include <opaque_fragment>',
      `
      vec3 weights = vec3(0.2126, 0.7152, 0.0722);
      float lightRatio = dot(outgoingLight, weights) / max(dot(vColor, weights), 0.001);
      vec3 ink = sRGBTransferOETF(vec4(vColor, 1.0)).rgb;
      float peak = max(ink.r, max(ink.g, ink.b));
      float saturation = 1.0 - min(ink.r, min(ink.g, ink.b)) / peak;
      float gain = 1.0 + 0.65 * (1.0 - smoothstep(0.20, 0.55, saturation));
      ink = max(vec3(0.0), peak - (peak - ink) * gain);
      outgoingLight = sRGBTransferEOTF(vec4(ink, 1.0)).rgb * clamp(lightRatio, 0.32, 1.0);
      #include <opaque_fragment>`,
    );
  };
  const city = new T.Mesh(geometry, material);
  city.castShadow = true;
  city.receiveShadow = true;
  scene.add(city);
  const rimGeometry = new T.BufferGeometry();
  rimGeometry.setAttribute('position', geometry.getAttribute('position'));
  rimGeometry.setAttribute('color', geometry.getAttribute('color'));
  rimGeometry.setIndex(new T.BufferAttribute(outline.subarray(0, lineOffset), 1));
  const rims = new T.LineSegments(
    rimGeometry,
    new T.LineBasicMaterial({
      vertexColors: true,
      fog: false,
      transparent: true,
      opacity: 0.32,
      depthWrite: false,
    }),
  );
  rims.material.onBeforeCompile = aplicarBruma;
  scene.add(rims);
  const bloques = cfg.bloques ? await cargarBloques(encoded, cfg.bloques, scene, material, palette, relieve) : [];
  for (const {ficha} of bloques) maxHeight = Math.max(maxHeight, ficha.altura);
  const hemi = new T.HemisphereLight(0xe4f2ff, 0x7f8385, 1.13);
  scene.add(hemi);
  const sun = new T.DirectionalLight(rasante ? 0xffdbb6 : 0xffe2bb, rasante ? 2.65 : 2.15);
  const distanciaSol = cfg.ancho + (relieve ? relieve.max - relieve.min : 0);
  if (rasante) sun.position.set(-.86, .40, .36);
  else sun.position.set(-.75, 1.05, .58);
  sun.position.multiplyScalar(distanciaSol);
  sun.castShadow = true;
  const shadowSize = cfg.ancho * 1.2,
    shadow = sun.shadow;
  Object.assign(shadow.camera, {
    left: -shadowSize,
    right: shadowSize,
    top: shadowSize,
    bottom: -shadowSize,
    near: 0.01 * cfg.ancho,
    far: 4 * distanciaSol + maxHeight,
  });
  shadow.camera.updateProjectionMatrix();
  shadow.mapSize.set(2048, 2048);
  shadow.normalBias = Math.min(0.7, cfg.ancho * 0.00021);
  shadow.bias = -0.00007;
  scene.add(sun);
  const baseMapa = cfg.baseMapa;
  // Texturas locales con el norte arriba, compartidas por la cámara, el visor y el MP4.
  const mascaras = baseMapa ? await Promise.all(baseMapa.capas.map(c => new T.TextureLoader().loadAsync(c.imagen))) : [];
  const groundMat = new T.MeshStandardMaterial({
    color: cfg.terreno?.tierra ?? baseMapa?.tierra ?? 0x28353b,
    roughness: 1,
    polygonOffset: true,
    polygonOffsetFactor: 1,
    polygonOffsetUnits: 2,
  });
  groundMat.onBeforeCompile = (s) => {
    aplicarBruma(s);
    s.vertexShader = 'varying vec2 vGround;\n' + s.vertexShader;
    s.vertexShader = s.vertexShader.replace(
      '#include <begin_vertex>',
      '#include <begin_vertex>\nvGround=position.xy;',
    );
    s.fragmentShader = 'varying vec2 vGround;\n' + s.fragmentShader;
    s.uniforms.stepMeters = { value: Math.pow(10, Math.floor(Math.log10(cfg.ancho / 4))) };
    s.fragmentShader = 'uniform float stepMeters;\n' + s.fragmentShader;
    let pintarAgua = 'float agua = 0.;';
    if (baseMapa) {
      s.uniforms.cerca = {value: mascaras[0]};
      s.uniforms.lejos = {value: mascaras[1]};
      s.uniforms.anchoCerca = {value: baseMapa.capas[0].ancho};
      s.uniforms.anchoLejos = {value: baseMapa.capas[1].ancho};
      s.uniforms.colorAgua = {value: new T.Color(baseMapa.agua)};
      s.fragmentShader = 'uniform sampler2D cerca, lejos; uniform float anchoCerca, anchoLejos; uniform vec3 colorAgua;\n' + s.fragmentShader;
      pintarAgua = `
        vec2 uv = vGround / anchoCerca, uvLejos = vGround / anchoLejos;
        float detalle = 1.-smoothstep(.40,.49,max(abs(uv.x),abs(uv.y)));
        float horizonte = 1.-smoothstep(.44,.50,max(abs(uvLejos.x),abs(uvLejos.y)));
        float agua = mix(texture2D(lejos, uvLejos+.5).r,texture2D(cerca, uv+.5).r,detalle)*horizonte;
        diffuseColor.rgb = mix(diffuseColor.rgb,colorAgua,agua);`;
      if (reflejo) {
        s.uniforms.direccionSol = {value: sun.position.clone().normalize()};
        s.uniforms.anguloAgua = vistaOblicua;
        s.vertexShader = 'varying vec3 haciaCamara;\n' + s.vertexShader.replace(
          '#include <project_vertex>', '#include <project_vertex>\nhaciaCamara = cameraPosition - (modelMatrix * vec4(transformed,1.)).xyz;');
        s.fragmentShader = 'varying vec3 haciaCamara; uniform vec3 direccionSol; uniform float anguloAgua;\n' + s.fragmentShader;
        s.fragmentShader = s.fragmentShader.replace('#include <opaque_fragment>', `
          vec3 vistaAgua = normalize(haciaCamara);
          float fresnel = pow(1. - clamp(vistaAgua.y, 0., 1.), 2.);
          float destello = pow(max(dot(reflect(-direccionSol, vec3(0.,1.,0.)), vistaAgua), 0.), 12.);
          outgoingLight += agua * anguloAgua * fresnel * (vec3(.12,.17,.20) + vec3(.27,.23,.17)*destello);
          #include <opaque_fragment>`);
      }
    }
    s.fragmentShader = s.fragmentShader.replace(
      '#include <color_fragment>',
      `#include <color_fragment>
      ${pintarAgua}
      vec2 g=vGround/stepMeters; vec2 a=abs(fract(g-.5)-.5)/max(fwidth(g),vec2(.00001));
      float grid=1.-smoothstep(.0,1.,min(a.x,a.y)); diffuseColor.rgb*=1.+.11*grid*(1.-agua);`,
    );
    if (relieve) {
      // Modelado tonal de las laderas con luz del noroeste, sin exagerar las cotas.
      const direccionLadera = rasante ? 'normalize(vec2(-.86,-.36))' : 'vec2(-.78,.62)';
      s.vertexShader = 'varying float luzLadera;\n' + s.vertexShader.replace(
        'vGround=position.xy;', `vGround=position.xy; luzLadera=clamp(1.+2.6*dot(normal.xy,${direccionLadera}),.46,1.58);`,
      );
      s.fragmentShader = 'varying float luzLadera;\n' + s.fragmentShader.replace(
        '#include <roughnessmap_fragment>', 'diffuseColor.rgb*=mix(luzLadera,1.,agua);\n#include <roughnessmap_fragment>',
      );
    }
  };
  const municipio = cfg.mapaMunicipal;
  const baseFinal = municipio || cfg.mapaCenital;
  const aspectoSalida = cfg.aspectoSalida || frame.clientWidth / frame.clientHeight;
  const altoAutomatico = baseFinal && Math.max(baseFinal.alto, baseFinal.ancho / aspectoSalida);
  let anclaFinal = cfg.camara.encuadre_final || null, editandoFinal = false;
  // Misma composición métrica que EncuadreFinal.limites, también en un explorador de otro tamaño.
  function componerFinal(ancla) {
    if (!ancla) return baseFinal;
    const {x, y} = ancla;
    let alto = altoAutomatico;
    if (ancla.aumento != null) alto /= ancla.aumento;
    else if (municipio) alto = Math.max(baseFinal.alto / (2 * Math.min(y, 1-y)), baseFinal.ancho / (aspectoSalida * 2 * Math.min(x, 1-x)));
    const ancho = alto * aspectoSalida;
    return {ancho, alto, este: (baseFinal.este || 0) + (.5-x)*ancho, norte: (baseFinal.norte || 0) + (y-.5)*alto};
  }
  let mapaFinal = componerFinal(anclaFinal);
  const extension = baseFinal ? Math.max(baseFinal.ancho, baseFinal.alto * aspectoSalida, baseFinal.ancho / aspectoSalida, baseFinal.alto) : 0;
  const radioFinal = anclaFinal || editor ? 1.5 * extension : (municipio?.ancho || 0);
  const horizonte = Math.max(cfg.ancho * 25, cfg.radioFondo || 0, Math.abs(baseFinal?.este || 0) + Math.abs(baseFinal?.norte || 0) + radioFinal);
  const ground = new T.Mesh(relieve ? relieve.geometria(Math.max(horizonte, cfg.terreno.ancho)) : new T.PlaneGeometry(horizonte * 2, horizonte * 2), groundMat);
  ground.rotation.x = -Math.PI / 2;
  ground.position.y = -Math.max(0.04, cfg.ancho * 0.000035);
  ground.receiveShadow = true;
  ground.castShadow = !!relieve;
  scene.add(ground);
  if (baseMapa) {
    const pie = document.createElement('div'), muestra = document.createElement('i');
    pie.className = 'hidrografia';
    muestra.style.backgroundColor = baseMapa.agua;
    pie.append(muestra, baseMapa.etiqueta + ' · ' + baseMapa.credito);
    el('escena').querySelector('.lectura').append(pie);
  }

  if (relieve) {
    const credito = document.createElement('div');
    credito.className = 'hidrografia';
    credito.textContent = cfg.terreno.etiqueta + ' · Mapzen Terrain Tiles';
    el('escena').querySelector('.lectura').append(credito);
  }
  const [lon, lat] = cfg.centro;
  const coord = (v, p, n) => Math.abs(v).toFixed(3) + '° ' + (v < 0 ? n : p);
  el('coord').textContent = coord(lat, 'N', 'S') + '  /  ' + coord(lon, 'E', cfg.idioma === 'en' ? 'W' : 'O');
  el('ini').textContent = cfg.inicio;
  el('fin').textContent = cfg.fin + (cfg.finParcial ? ' · ' + tr('parcial') : '');
  const slider = el('anio');
  slider.min = cfg.inicio;
  slider.max = cfg.fin;
  const legend = el('leyenda');
  const labels = [...cfg.etiquetas];
  el('cuenta-etiqueta').textContent = tr((cfg.recuentoMunicipal ?? !!municipio) ? 'Edificios del municipio' : cfg.mapaCenital ? 'Edificios del plano final' : cfg.detalle ? 'Edificios del encuadre' : 'Edificios hasta ese año');
  el('curva-panel').hidden = !cfg.acumulado;
  labels.forEach((value, i) => {
    const span = document.createElement('span'),
      dot = document.createElement('i');
    dot.style.background = cfg.colores[i];
    span.append(dot, value);
    legend.append(span);
  });
  let year = cfg.fin,
    yaw,
    pitch,
    zoom,
    east,
    north,
    animation = 0,
    drag;
  const segundosCierre = cfg.segundosCenital || 0;
  const anchoVisible = cfg.ancho * (cfg.detalle ? 0.8 : 1.21);
  let zoomCenital, avanceCenital = 0, pausa = null, libre = false;
  let zoomMunicipal, avanceMunicipal = 0;
  function reset() {
    situar(poseRecorrido(0));
  }
  const years = cfg.serie.map((v) => v[0]);
  let sum = 0;
  const totals = cfg.serie.map((v) => (sum += v[1]));
  const duration = cfg.fin - cfg.inicio + 1;
  const step = duration <= 60 ? 1 : duration <= 350 ? 5 : duration <= 800 ? 10 : Math.ceil(duration / 65);
  const limites = new Set([cfg.inicio, cfg.fin + 1]);
  for (let y = Math.floor(cfg.inicio / step) * step + step; y <= cfg.fin; y += step) limites.add(y);
  for (const y of cfg.limitesEpoca) if (y > cfg.inicio && y <= cfg.fin) limites.add(y);
  const bordes = Array.from(limites).sort((a, b) => a - b);
  const totalHasta = (y) => totals[upperBound(years, y) - 1] || 0;
  const barras = bordes.slice(0, -1).map((a, i) => {
    const b = bordes[i + 1],
      antes = totalHasta(a - 1);
    return {
      a,
      b,
      antes,
      cuenta: totalHasta(b - 1) - antes,
      color: cfg.colores[upperBound(cfg.limitesEpoca, a)],
    };
  });
  const highest = Math.max(1, ...barras.map((barra) => barra.cuenta));
  const span =
    cfg.idioma === 'en'
      ? 'Buildings per ' + step + '-year period'
      : 'Edificios por intervalos de ' + step + ' años';
  el('unidad').textContent = step === 1 ? tr('Edificios por año') : span;
  el('maximo').textContent = (cfg.idioma === 'en' ? 'Max. ' : 'Máx. ') + fmt.format(highest);
  function chart() {
    const graph = el('hist'),
      ctx = graph.getContext('2d'),
      w = graph.width,
      h = graph.height;
    ctx.clearRect(0, 0, w, h);
    const xAnio = (y) => ((y - cfg.inicio) / duration) * w;
    for (const barra of barras) {
      const x = xAnio(barra.a),
        ancho = xAnio(barra.b) - x;
      const bar = (n, fill) => {
        if (n <= 0) return;
        const alto = Math.max(1, (n / highest) * (h - 5));
        ctx.fillStyle = fill;
        ctx.fillRect(x, h - alto, Math.max(1, ancho * 0.82), alto);
      };
      bar(barra.cuenta, '#45545b');
      bar(totalHasta(Math.min(year, barra.b - 1)) - barra.antes, barra.color);
    }
    const cursor = clamp(xAnio(year + 0.5), 1, w - 1);
    ctx.fillStyle = '#ffe1ad';
    ctx.fillRect(cursor - 1, 0, 2, h);
    if (cfg.acumulado) {
      const linea = el('curva'),
        g = linea.getContext('2d'),
        alto = linea.height;
      const [min, max] = cfg.ejeAcumulado;
      const y = (n) => alto - 4 - ((n - min) / (max - min)) * (alto - 8);
      const x = (i) => ((i + 0.5) / duration) * linea.width;
      g.clearRect(0, 0, linea.width, alto);
      g.strokeStyle = '#768a91';
      g.lineWidth = 1;
      g.beginPath();
      g.moveTo(0, alto - 1);
      g.lineTo(linea.width, alto - 1);
      g.stroke();
      g.beginPath();
      g.moveTo(x(0), y(cfg.acumulado[0]));
      for (let i = 1; i <= year - cfg.inicio; i++) g.lineTo(x(i), y(cfg.acumulado[i]));
      g.strokeStyle = '#ffe1ad';
      g.lineWidth = Math.max(2, alto * 0.045);
      g.stroke();
      g.beginPath();
      g.arc(
        x(year - cfg.inicio),
        y(cfg.acumulado[year - cfg.inicio]),
        Math.max(2, alto * 0.05),
        0,
        2 * Math.PI,
      );
      g.fillStyle = '#ffe1ad';
      g.fill();
    }
  }
  function distanciaBase(aspect) {
    return anchoVisible / (2 * Math.tan(radians(20)) * Math.min(aspect, 1.6));
  }
  function zoomParaMapa(aspect, mapa) {
    // Aprovechar toda la anchura o toda la altura sin deformar la geografía.
    const altoVisible = Math.max(mapa.ancho / aspect, mapa.alto);
    return distanciaBase(aspect) * 2 * Math.tan(radians(20)) / altoVisible;
  }
  function aumentoActual() {
    if (!zoomCenital || libre) return zoom;
    const final = zoomCenital, partida = Math.max(zoom, 1.25 * zoomPrimerPlanoAutomatico);
    if (avanceMunicipal) return final * Math.pow(zoomMunicipal / final, avanceMunicipal);
    return partida * Math.pow(final / partida, avanceCenital);
  }
  const ortografica = camera.projectionMatrix.clone();
  function render() {
    const w = frame.clientWidth,
      h = frame.clientHeight,
      aspect = w / h;
    const k = avanceCenital;
    if (municipio) scene.fog.density = .16 / (cfg.ancho * Math.pow(municipio.ancho / cfg.ancho, avanceMunicipal));
    const d = distanciaBase(aspect) / aumentoActual();
    const elevation = Math.min(maxHeight * 0.16, anchoVisible * 0.035);
    const dx = d * Math.sin(yaw) * Math.cos(pitch), dz = d * Math.cos(yaw) * Math.cos(pitch);
    const objetivo = elevation + (relieve ? relieve.cota(east, north) : 0);
    let altura = objetivo + d * Math.sin(pitch) + k * maxHeight;
    let inclinacion = pitch;
    if (relieve) {
      altura += k * (relieve.max - relieve.cota(east, north));
      altura = relieve.alturaCamara(east, north, dx, -dz, objetivo, altura, Math.max(2, d * .015));
      inclinacion = Math.atan2(altura - objetivo, Math.hypot(dx, dz));
    }
    camera.aspect = aspect;
    camera.near = Math.max(0.01, d * 0.003);
    camera.far = d + cfg.ancho * 23 + maxHeight + (relieve ? Math.max(0, altura - relieve.min) : 0);
    camera.position.set(east + dx, altura, -north + dz);
    // Conservar el rumbo también a 90°, donde lookAt pierde la referencia horizontal.
    camera.rotation.set(-inclinacion, yaw, 0, 'YXZ');
    distanciaEnfoque.value = Math.hypot(dx, dz, altura - objetivo);
    vistaOblicua.value = 1 - smooth(clamp((inclinacion - radians(35)) / radians(50), 0, 1));
    const offsetY = 0.035 * (1 - k);
    camera.setViewOffset(w, h, 0, h * offsetY, w, h);
    camera.updateProjectionMatrix();
    if (k > 0) {
      // En el último plano la cubierta y su huella ocupan el mismo lugar en pantalla.
      // Las dos proyecciones comparten la escala en el plano de enfoque (distancia d).
      const alto = d * Math.tan(radians(20)), ancho = alto * aspect;
      const cy = -2 * alto * offsetY;
      ortografica.makeOrthographic(-ancho, ancho, cy + alto, cy - alto, camera.near, camera.far);
      const elementos = camera.projectionMatrix.elements;
      for (let i = 0; i < 16; i++) elementos[i] = (1 - k) * elementos[i] + k * d * ortografica.elements[i];
      camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
    }
    renderer.render(scene, camera);
    el('brujula').style.transform =
      'rotate(' + Math.atan2(Math.sin(yaw), Math.cos(yaw) * Math.sin(pitch)) + 'rad)';
  }
  function showYear(y) {
    const previous = year;
    year = clamp(Math.round(y), cfg.inicio, cfg.fin);
    slider.value = year;
    const index = upperBound(cfg.anios, year);
    const size = index ? cfg.vertices[index - 1] : 0;
    if (geometry.drawRange.count !== size) {
      geometry.setDrawRange(0, size);
      rimGeometry.setDrawRange(0, index ? lineCounts[index - 1] : 0);
      renderer.shadowMap.needsUpdate = true;
    }
    if (previous !== year || bloques.some(({g}) => !Number.isFinite(g.drawRange.count))) {
      for (const {g, ficha} of bloques) {
        const n = upperBound(ficha.anios, year);
        g.setDrawRange(0, n ? ficha.indices[n-1] : 0);
      }
      if (bloques.length) renderer.shadowMap.needsUpdate = true;
    }
    el('fecha').value = year;
    if (!capture) el('anio-control').value = year;
    el('cantidad').textContent = fmt.format(totals[upperBound(years, year) - 1] || 0);
    if (previous !== year) chart();
  }
  function posicion() {
    const grados = (r) => (r * 180) / Math.PI;
    return {
      este: east / cfg.ancho,
      norte: north / cfg.ancho,
      azimut: (((grados(yaw) % 360) + 540) % 360) - 180,
      elevacion: grados(pitch),
      aumento: zoom,
    };
  }
  function situar(p) {
    libre = false;
    avanceCenital = p.cenital || 0;
    avanceMunicipal = p.municipal || 0;
    yaw = radians(p.azimut);
    pitch = radians(p.elevacion);
    zoom = p.aumento;
    east = p.este * cfg.ancho;
    north = p.norte * cfg.ancho;
  }
  function poseRecorrido(t, inicio = cfg.camara.inicio) {
    const avance = smooth(t);
    const modo = cfg.camara.trayectoria;
    const pan = modo === 'recorrido' ? { 'oeste-este': 1, 'este-oeste': -1, fijo: 0 }[cfg.barrido] : 0;
    const dz = modo === 'fija' ? 0 : { acercar: 1, alejar: -1, fijo: 0 }[cfg.zoom];
    const giro = modo === 'orbita-derecha' ? 16 : modo === 'orbita-izquierda' ? -16 : 5 * pan;
    const base = inicio || {
      azimut: 29 - giro / 2,
      elevacion: 32,
      aumento: 1 - dz * 0.09,
      este: -pan * 0.0425,
      norte: 0,
    };
    return {
      ...base,
      azimut: base.azimut + giro * avance,
      este: base.este + pan * 0.085 * avance,
      aumento: base.aumento * (1 + (dz * 0.18 * avance) / (1 - dz * 0.09)),
    };
  }
  function film(t, inicio = cfg.camara.inicio, anioFijo = null) {
    situar(posePelicula(t, inicio));
    showYear(anioFijo ?? (cfg.inicio + Math.floor((cfg.fin - cfg.inicio) * Math.min(t, 1) + 0.0000001)));
    render();
  }
  // 0–1 reproduce los años; 1–2 aleja la cámara manteniendo el último inventario.
  function posePelicula(t, inicio) {
    const p = poseRecorrido(Math.min(t, 1), inicio);
    if (t <= 1 || !segundosCierre) return p;
    const tiempo = (t - 1) * segundosCierre;
    const k = smooth(clamp(tiempo / (municipio?.primerCierre || segundosCierre), 0, 1));
    const m = municipio ? smooth(clamp((tiempo - municipio.primerCierre - municipio.pausa) / municipio.movimiento, 0, 1)) : 0;
    // Desplazar el centro en proporción a los metros revelados para mantener el barrio a la vista.
    const razon = municipio ? (anclaFinal?.aumento != null ? zoomCenital / zoomMunicipal : municipio.ancho / cfg.mapaCenital.ancho) : 1;
    const pan = Math.abs(razon - 1) > 1e-8 ? Math.expm1(m * Math.log(razon)) / (razon - 1) : m;
    const giroAlNorte = ((540 - p.azimut) % 360) - 180;
    return {
      azimut: p.azimut + giroAlNorte * k, elevacion: p.elevacion + (90 - p.elevacion) * k,
      este: p.este * (1 - k) + (mapaFinal.este || 0) * (municipio ? pan : k) / cfg.ancho,
      norte: p.norte * (1 - k) + (mapaFinal.norte || 0) * (municipio ? pan : k) / cfg.ancho,
      aumento: p.aumento, cenital: k, municipal: m,
    };
  }
  function tiempoPelicula(segundos, duracionRecorrido) {
    if (segundos <= duracionRecorrido || !segundosCierre) return Math.min(1, segundos / duracionRecorrido);
    return 1 + Math.min(1, (segundos - duracionRecorrido) / segundosCierre);
  }
  let zoomPrimerPlanoAutomatico;
  function actualizarZoomFinal(aspect) {
    if (segundosCierre) zoomPrimerPlanoAutomatico = zoomParaMapa(aspect, cfg.mapaCenital);
    if (segundosCierre) zoomCenital = zoomParaMapa(aspect, municipio ? cfg.mapaCenital : mapaFinal);
    if (municipio) zoomMunicipal = zoomParaMapa(aspect, mapaFinal);
  }
  function encuadrarFinal(ancla) {
    anclaFinal = ancla;
    mapaFinal = componerFinal(ancla);
    actualizarZoomFinal(frame.clientWidth / frame.clientHeight);
    film(2);
  }
  function zoomDelCierre() {
    return anclaFinal?.aumento ?? (anclaFinal ? altoAutomatico / mapaFinal.alto : 1);
  }
  function moverFinal(x, y, aumento) {
    if (cfg.limitesNavegacion) {
      const [oeste, sur, este, norte] = cfg.limitesNavegacion;
      const alto = altoAutomatico / aumento, ancho = alto * aspectoSalida;
      const cx = baseFinal.este || 0, cy = baseFinal.norte || 0;
      x = clamp(x, (cx-este)/ancho, 1+(cx-oeste)/ancho);
      y = clamp(y, (sur-cy)/alto, 1+(norte-cy)/alto);
    }
    encuadrarFinal({x, y, aumento});
    parent.postMessage('atlas-final-movido', location.origin === 'null' ? '*' : location.origin);
  }
  function desplazarFinal(dx, dy) {
    moverFinal((anclaFinal?.x ?? .5) + dx, (anclaFinal?.y ?? .5) + dy, zoomDelCierre());
  }
  function zoomFinal(valor, px = .5, py = .5, dx = 0, dy = 0) {
    const aumento = clamp(valor, .25, 32), factor = aumento / zoomDelCierre();
    if (Math.abs(factor - 1) < 1e-10 && !dx && !dy) return;
    // Mantener bajo el cursor la misma coordenada del mapa, incluso tras desplazar la cámara.
    moverFinal(px + dx + ((anclaFinal?.x ?? .5) - px)*factor, py + dy + ((anclaFinal?.y ?? .5) - py)*factor, aumento);
  }
  function resize() {
    const w = frame.clientWidth,
      h = frame.clientHeight;
    const scale = Math.min(w / 1080, h / 1370);
    document.documentElement.style.setProperty(
      '--u',
      Math.max(editor ? 0 : capture ? 0.75 : 0.57, scale) + 'px',
    );
    renderer.setPixelRatio(capture ? 1 : Math.min(devicePixelRatio, 2));
    renderer.setSize(w, h, false);
    const hist = el('hist'),
      pr = Math.min(devicePixelRatio, 2);
    hist.width = Math.max(1, Math.round(hist.clientWidth * pr));
    hist.height = Math.max(1, Math.round(hist.clientHeight * pr));
    if (cfg.acumulado) {
      const curva = el('curva');
      curva.width = hist.width;
      curva.height = Math.max(1, Math.round(curva.clientHeight * pr));
      el('rango-curva').textContent = cfg.ejeAcumulado.map((n) => fmt.format(n)).join(' – ');
    }
    actualizarZoomFinal(w / h);
    chart();
    render();
  }
  function stop(conservarPausa = false) {
    cancelAnimationFrame(animation);
    animation = 0;
    if (!conservarPausa) pausa = null;
    el('play').textContent = tr('Reproducir');
  }
  slider.oninput = () => {
    stop();
    showYear(+slider.value);
    render();
  };
  el('play').disabled = cfg.inicio === cfg.fin && !segundosCierre;
  el('play').onclick = () => {
    if (animation) {
      stop(true);
      return;
    }
    const desde = pausa ?? (year === cfg.fin ? 0 : 16 * (year - cfg.inicio) / (cfg.fin - cfg.inicio));
    const start = performance.now();
    el('play').textContent = tr('Pausar');
    function advance(now) {
      pausa = desde + (now - start) / 1000;
      film(tiempoPelicula(pausa, 16));
      if (pausa < 16 + segundosCierre) animation = requestAnimationFrame(advance);
      else stop();
    }
    animation = requestAnimationFrame(advance);
  };
  function explorar() {
    stop();
    if (!editor && zoomCenital && !libre) {
      zoom = aumentoActual();
      avanceCenital = 0;
      avanceMunicipal = 0;
      libre = true;
    }
  }
  function scale(f) {
    explorar();
    zoom = clamp(zoom * f, 0.35, 8);
    render();
  }
  el('mas').onclick = () => scale(1.2);
  el('menos').onclick = () => scale(1 / 1.2);
  el('reset').onclick = () => {
    stop();
    reset();
    render();
  };
  let herramienta = 'girar';
  const toquesFinal = new Map();
  canvas.onpointerdown = (e) => {
    if (editandoFinal) {
      if (toquesFinal.size < 2) {
        canvas.setPointerCapture(e.pointerId);
        toquesFinal.set(e.pointerId, [e.clientX, e.clientY]);
      }
      return;
    }
    explorar();
    canvas.setPointerCapture(e.pointerId);
    drag = [e.clientX, e.clientY];
  };
  canvas.onpointermove = (e) => {
    if (editandoFinal) {
      const previo = toquesFinal.get(e.pointerId);
      if (!previo) return;
      toquesFinal.delete(e.pointerId);
      const otro = toquesFinal.values().next().value;
      toquesFinal.set(e.pointerId, [e.clientX, e.clientY]);
      const rect = canvas.getBoundingClientRect();
      const dx = (e.clientX-previo[0])/rect.width, dy = (e.clientY-previo[1])/rect.height;
      if (!otro) desplazarFinal(dx, dy);
      else {
        const distancia = Math.hypot(previo[0]-otro[0], previo[1]-otro[1]);
        if (distancia < 1) return;
        const factor = Math.hypot(e.clientX-otro[0], e.clientY-otro[1]) / distancia;
        const px = ((previo[0]+otro[0])/2-rect.left)/rect.width, py = ((previo[1]+otro[1])/2-rect.top)/rect.height;
        zoomFinal(zoomDelCierre()*factor, px, py, dx/2, dy/2);
      }
      return;
    }
    if (!drag) return;
    const dx = e.clientX - drag[0],
      dy = e.clientY - drag[1];
    drag = [e.clientX, e.clientY];
    if (e.shiftKey || (editor && herramienta === 'mover')) {
      const m = cfg.ancho / (zoom * frame.clientWidth);
      east += (-dx * Math.cos(yaw) - dy * Math.sin(yaw)) * m;
      north += (-dx * Math.sin(yaw) + dy * Math.cos(yaw)) * m;
      if (editor) {
        east = clamp(east, -cfg.ancho, cfg.ancho);
        north = clamp(north, -cfg.ancho, cfg.ancho);
      }
    } else {
      yaw -= dx * 0.006;
      pitch = clamp(pitch + dy * 0.005, 0.18, 1.48);
    }
    render();
  };
  canvas.onlostpointercapture = (e) => {
    toquesFinal.delete(e.pointerId);
    drag = null;
  };
  canvas.addEventListener(
    'wheel',
    (e) => {
      e.preventDefault();
      const factor = Math.exp(-e.deltaY * 0.0015);
      if (editandoFinal) {
        const rect = canvas.getBoundingClientRect();
        zoomFinal(zoomDelCierre() * factor, (e.clientX-rect.left)/rect.width, (e.clientY-rect.top)/rect.height);
      } else scale(factor);
    },
    { passive: false },
  );
  canvas.onkeydown = (e) => {
    if (editandoFinal && ['+', '=', '-'].includes(e.key)) {
      e.preventDefault();
      zoomFinal(zoomDelCierre() * (e.key === '-' ? 1/1.2 : 1.2));
      return;
    }
    if (!['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(e.key)) return;
    e.preventDefault();
    const dx = Number(e.key === 'ArrowRight') - Number(e.key === 'ArrowLeft');
    const dy = Number(e.key === 'ArrowUp') - Number(e.key === 'ArrowDown');
    if (editandoFinal) {
      desplazarFinal(dx * .01, -dy * .01);
      return;
    }
    explorar();
    if (editor && herramienta === 'mover') {
      const paso = (cfg.ancho * 0.035) / zoom;
      east = clamp(east + paso * (dx * Math.cos(yaw) - dy * Math.sin(yaw)), -cfg.ancho, cfg.ancho);
      north = clamp(north + paso * (dx * Math.sin(yaw) + dy * Math.cos(yaw)), -cfg.ancho, cfg.ancho);
    } else {
      yaw += dx * 0.09;
      pitch = clamp(pitch + dy * 0.07, 0.18, 1.48);
    }
    render();
  };
  await document.fonts.ready;
  renderer.shadowMap.needsUpdate = true;
  situar(poseRecorrido(0));
  showYear(cfg.fin);
  if (!capture) {
    const escena = el('escena');
    canvas.title = el('ayuda-mapa').textContent;
    el('vista-datos').onchange = (event) => {
      escena.dataset.vista = event.target.value;
      el('ficha').hidden = event.target.value === 'mapa';
      resize();
    };
    const boton = el('pantalla');
    const entrar = escena.requestFullscreen || escena.webkitRequestFullscreen;
    const salir = document.exitFullscreen || document.webkitExitFullscreen;
    if (entrar && salir && (document.fullscreenEnabled ?? document.webkitFullscreenEnabled)) {
      const activa = () => (document.fullscreenElement || document.webkitFullscreenElement) === escena;
      function actualizarPantalla() {
        const etiqueta = tr(activa() ? 'Salir de pantalla completa' : 'Pantalla completa');
        boton.querySelector('span').textContent = boton.title = etiqueta;
        boton.setAttribute('aria-pressed', String(activa()));
        el('aviso-pantalla').hidden = true;
      }
      boton.onclick = async () => {
        try {
          if (activa()) await salir.call(document);
          else await entrar.call(escena);
        } catch {
          el('aviso-pantalla').textContent = tr('El navegador no ha permitido cambiar a pantalla completa.');
          el('aviso-pantalla').hidden = false;
        }
      };
      document.addEventListener('fullscreenchange', actualizarPantalla);
      document.addEventListener('webkitfullscreenchange', actualizarPantalla);
      actualizarPantalla();
      boton.hidden = false;
    }
  }
  resize();
  if (editor) {
    window.editorCamara = {
      duracionEnsayo: 3.2 + segundosCierre,
      editarFinal(ancla) {
        editandoFinal = true;
        document.body.classList.add('reencuadre-local');
        encuadrarFinal(ancla);
      },
      leerFinal: () => anclaFinal,
      zoomFinal, leerZoomFinal: zoomDelCierre,
      leer: posicion,
      situar(p) {
        situar(p || poseRecorrido(0));
        showYear(cfg.fin);
        render();
      },
      recorrer(t, p) {
        situar(posePelicula(tiempoPelicula(t * this.duracionEnsayo, 3.2), p));
        render();
      },
      herramienta(tipo) {
        herramienta = tipo;
      },
      zoom: scale,
    };
    parent.postMessage('atlas-camara-lista', location.origin === 'null' ? '*' : location.origin);
  }
  new ResizeObserver(resize).observe(frame);
  window.atlasFilm = film;
}
iniciar().catch((e) => {
  el('error').hidden = false;
  el('error').textContent = tr(errorText);
  window.atlasError = String(e);
  if (editor) parent.postMessage('atlas-camara-error', '*');
});
