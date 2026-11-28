/* The interactive view and the MP4 drive this same Three.js scene. World units are metres. */
const T = AtlasThree;
const el = (id) => document.getElementById(id);
const tr = (text) => cfg.textos[text] || text;
const capture = location.hash === '#export';
document.body.classList.toggle('captura', capture);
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
async function iniciar() {
  const canvas = el('mapa'),
    frame = el('escena');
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
  scene.fog = new T.FogExp2(0x33434b, 0.16 / cfg.ancho);
  const camera = new T.PerspectiveCamera(40, 1, 0.1, 1);
  const packet = el('malla'),
    encoded = packet.textContent.trim();
  packet.remove();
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
  const raw = await new Response(stream).arrayBuffer();
  const floats = new Float32Array(raw),
    bytes = new Uint8Array(raw),
    count = bytes.length / 16;
  const points = new Float32Array(count * 3),
    colors = new Uint8Array(count * 3),
    tops = new Float32Array(count);
  const palette = cfg.colores.map((code) => new T.Color(code).toArray().map((c) => Math.round(c * 255)));
  // Cubiertas delineadas sólo en sus bordes exteriores y en los patios.
  const outline = new Float32Array(count * 2),
    lineCounts = [];
  let maxHeight = 0,
    lineOffset = 0,
    cohort = 0;
  for (let i = 0; i < count; i += 3) {
    const top = Math.max(floats[i * 4 + 2], floats[i * 4 + 6], floats[i * 4 + 10]);
    maxHeight = Math.max(maxHeight, top);
    for (let j = i; j < i + 3; j++) {
      const f = j * 4,
        k = j * 3;
      points[k] = floats[f];
      points[k + 1] = floats[f + 2];
      points[k + 2] = -floats[f + 1];
      colors.set(palette[bytes[j * 16 + 12]], k);
      tops[j] = top;
    }
    const z0 = floats[i * 4 + 2],
      z1 = floats[i * 4 + 6],
      z2 = floats[i * 4 + 10];
    if (bytes[i * 16 + 12] !== 6 && top > 0 && z0 === 0 && z1 === top && z2 === top) {
      for (const j of [i + 1, i + 2]) {
        outline[lineOffset++] = points[j * 3];
        outline[lineOffset++] = top + 0.045;
        outline[lineOffset++] = points[j * 3 + 2];
      }
    }
    if (i + 3 === cfg.vertices[cohort]) {
      lineCounts.push(lineOffset / 3);
      cohort++;
    }
  }
  const geometry = new T.BufferGeometry();
  geometry.setAttribute('position', new T.BufferAttribute(points, 3));
  geometry.setAttribute('color', new T.BufferAttribute(colors, 3, true));
  geometry.setAttribute('roofHeight', new T.BufferAttribute(tops, 1));
  geometry.computeVertexNormals();
  const material = new T.MeshStandardMaterial({ vertexColors: true, roughness: 0.88, metalness: 0.04 });
  // Material detailing is symbolic. Silhouettes and setbacks come exclusively from the inventory.
  material.onBeforeCompile = (s) => {
    s.vertexShader =
      'attribute float roofHeight; varying vec3 vMetric; varying vec3 vFace; varying float vTop;\n' +
      s.vertexShader;
    s.vertexShader = s.vertexShader.replace(
      '#include <begin_vertex>',
      '#include <begin_vertex>\nvMetric=position;vFace=normal;vTop=roofHeight;',
    );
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
  };
  const city = new T.Mesh(geometry, material);
  city.castShadow = true;
  city.receiveShadow = true;
  scene.add(city);
  const rimGeometry = new T.BufferGeometry();
  rimGeometry.setAttribute('position', new T.BufferAttribute(outline.subarray(0, lineOffset), 3));
  const rims = new T.LineSegments(
    rimGeometry,
    new T.LineBasicMaterial({ color: 0xeed5b3, transparent: true, opacity: 0.32, depthWrite: false }),
  );
  scene.add(rims);
  const hemi = new T.HemisphereLight(0xe4f2ff, 0x7f8385, 1.13);
  scene.add(hemi);
  const sun = new T.DirectionalLight(0xffe2bb, 2.15);
  sun.position.set(-0.75, 1.05, 0.58).multiplyScalar(cfg.ancho);
  sun.castShadow = true;
  const shadowSize = cfg.ancho * 1.2,
    shadow = sun.shadow;
  Object.assign(shadow.camera, {
    left: -shadowSize,
    right: shadowSize,
    top: shadowSize,
    bottom: -shadowSize,
    near: 0.01 * cfg.ancho,
    far: 4 * cfg.ancho + maxHeight,
  });
  shadow.camera.updateProjectionMatrix();
  shadow.mapSize.set(2048, 2048);
  shadow.normalBias = Math.min(0.7, cfg.ancho * 0.00021);
  shadow.bias = -0.00007;
  scene.add(sun);
  const groundMat = new T.MeshStandardMaterial({ color: 0x28353b, roughness: 1 });
  groundMat.onBeforeCompile = (s) => {
    s.vertexShader = 'varying vec2 vGround;\n' + s.vertexShader;
    s.vertexShader = s.vertexShader.replace(
      '#include <begin_vertex>',
      '#include <begin_vertex>\nvGround=position.xy;',
    );
    s.fragmentShader = 'varying vec2 vGround;\n' + s.fragmentShader;
    s.uniforms.stepMeters = { value: Math.pow(10, Math.floor(Math.log10(cfg.ancho / 4))) };
    s.fragmentShader = 'uniform float stepMeters;\n' + s.fragmentShader;
    s.fragmentShader = s.fragmentShader.replace(
      '#include <color_fragment>',
      `#include <color_fragment>
      vec2 g=vGround/stepMeters; vec2 a=abs(fract(g-.5)-.5)/max(fwidth(g),vec2(.00001));
      float grid=1.-smoothstep(.0,1.,min(a.x,a.y)); diffuseColor.rgb*=1.+.11*grid;`,
    );
  };
  const ground = new T.Mesh(new T.PlaneGeometry(cfg.ancho * 50, cfg.ancho * 50), groundMat);
  ground.rotation.x = -Math.PI / 2;
  ground.position.y = -Math.max(0.04, cfg.ancho * 0.000035);
  ground.receiveShadow = true;
  scene.add(ground);

  const [lon, lat] = cfg.centro;
  const coord = (v, p, n) => Math.abs(v).toFixed(3) + '° ' + (v < 0 ? n : p);
  el('coord').textContent = coord(lat, 'N', 'S') + '  /  ' + coord(lon, 'E', cfg.idioma === 'en' ? 'W' : 'O');
  el('ini').textContent = cfg.inicio;
  el('fin').textContent = cfg.fin;
  const slider = el('anio');
  slider.min = cfg.inicio;
  slider.max = cfg.fin;
  const legend = el('leyenda');
  const labels = [...cfg.etiquetas];
  if (cfg.sinAltura) labels.push(tr('Sin altura'));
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
  function reset() {
    yaw = radians(29);
    pitch = radians(32);
    zoom = 1;
    east = 0;
    north = 0;
  }
  reset();
  const years = cfg.serie.map((v) => v[0]);
  let sum = 0;
  const totals = cfg.serie.map((v) => (sum += v[1]));
  const duration = cfg.fin - cfg.inicio + 1;
  const step = duration <= 60 ? 1 : duration <= 350 ? 5 : duration <= 800 ? 10 : Math.ceil(duration / 65);
  const firstBin = Math.floor(cfg.inicio / step) * step;
  const bins = Math.floor((cfg.fin - firstBin) / step) + 1;
  const full = new Array(bins).fill(0);
  for (const [y, n] of cfg.serie) {
    if (y >= cfg.inicio) full[Math.floor((y - firstBin) / step)] += n;
  }
  const highest = Math.max(...full, 1);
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
    const binWidth = w / bins,
      past = new Array(bins).fill(0);
    for (const [y, n] of cfg.serie) {
      if (y >= cfg.inicio && y <= year) past[Math.floor((y - firstBin) / step)] += n;
    }
    for (let i = 0; i < bins; i++) {
      const y = firstBin + (i + 0.5) * step;
      const era = [1900, 1940, 1970, 2000].filter((c) => y >= c).length;
      const bar = (n, fill) => {
        if (!n) return;
        const bh = Math.max(1, (n / highest) * (h - 5));
        ctx.fillStyle = fill;
        ctx.fillRect(i * binWidth, h - bh, Math.max(1, binWidth * 0.82), bh);
      };
      bar(full[i], '#45545b');
      bar(past[i], cfg.colores[era]);
    }
    const x = clamp(((year - firstBin + 0.5) / (bins * step)) * w, 1, w - 1);
    ctx.fillStyle = '#ffe1ad';
    ctx.fillRect(x - 1, 0, 2, h);
  }
  function render() {
    const w = frame.clientWidth,
      h = frame.clientHeight,
      aspect = w / h;
    const visibleWidth = cfg.ancho * (cfg.detalle ? 0.8 : 1.21);
    const d = visibleWidth / (2 * Math.tan(radians(20)) * Math.min(aspect, 1.6) * zoom);
    const elevation = Math.min(maxHeight * 0.16, visibleWidth * 0.035);
    camera.aspect = aspect;
    camera.near = Math.max(0.01, d * 0.003);
    camera.far = d + cfg.ancho * 23 + maxHeight;
    camera.position.set(
      east + d * Math.sin(yaw) * Math.cos(pitch),
      elevation + d * Math.sin(pitch),
      -north + d * Math.cos(yaw) * Math.cos(pitch),
    );
    camera.lookAt(east, elevation, -north);
    camera.setViewOffset(w, h, 0, h * 0.035, w, h);
    camera.updateProjectionMatrix();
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
    el('fecha').value = year;
    el('cantidad').textContent = fmt.format(totals[upperBound(years, year) - 1] || 0);
    if (previous !== year) chart();
  }
  function film(t) {
    const a = smooth(t) - 0.5;
    const sign = cfg.barrido === 'oeste-este' ? 1 : cfg.barrido === 'este-oeste' ? -1 : 0;
    const dz = cfg.zoom === 'acercar' ? 1 : cfg.zoom === 'alejar' ? -1 : 0;
    yaw = radians(29 + sign * 5 * a);
    pitch = radians(32);
    zoom = 1 + dz * 0.18 * a;
    east = sign * 0.085 * cfg.ancho * a;
    north = 0;
    showYear(cfg.inicio + Math.floor((cfg.fin - cfg.inicio) * t + 0.0000001));
    render();
  }
  function resize() {
    const w = frame.clientWidth,
      h = frame.clientHeight;
    const scale = Math.min(w / 1080, h / 1370);
    document.documentElement.style.setProperty('--u', Math.max(capture ? 0.75 : 0.57, scale) + 'px');
    renderer.setPixelRatio(capture ? 1 : Math.min(devicePixelRatio, 2));
    renderer.setSize(w, h, false);
    const hist = el('hist'),
      pr = Math.min(devicePixelRatio, 2);
    hist.width = Math.max(1, Math.round(hist.clientWidth * pr));
    hist.height = Math.max(1, Math.round(hist.clientHeight * pr));
    chart();
    render();
  }
  function stop() {
    cancelAnimationFrame(animation);
    animation = 0;
    el('play').textContent = tr('Reproducir');
  }
  slider.oninput = () => {
    stop();
    showYear(+slider.value);
    render();
  };
  el('play').disabled = cfg.inicio === cfg.fin;
  el('play').onclick = () => {
    if (animation) {
      stop();
      return;
    }
    const from = year === cfg.fin ? cfg.inicio : year,
      start = performance.now();
    el('play').textContent = tr('Pausar');
    function advance(now) {
      const t = clamp((from - cfg.inicio) / (cfg.fin - cfg.inicio) + (now - start) / 16000, 0, 1);
      film(t);
      if (t < 1) animation = requestAnimationFrame(advance);
      else stop();
    }
    animation = requestAnimationFrame(advance);
  };
  function scale(f) {
    stop();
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
  canvas.onpointerdown = (e) => {
    stop();
    canvas.setPointerCapture(e.pointerId);
    drag = [e.clientX, e.clientY];
  };
  canvas.onpointermove = (e) => {
    if (!drag) return;
    const dx = e.clientX - drag[0],
      dy = e.clientY - drag[1];
    drag = [e.clientX, e.clientY];
    if (e.shiftKey) {
      const m = cfg.ancho / (zoom * frame.clientWidth);
      east += (-dx * Math.cos(yaw) - dy * Math.sin(yaw)) * m;
      north += (-dx * Math.sin(yaw) + dy * Math.cos(yaw)) * m;
    } else {
      yaw -= dx * 0.006;
      pitch = clamp(pitch + dy * 0.005, 0.18, 1.48);
    }
    render();
  };
  canvas.onlostpointercapture = () => {
    drag = null;
  };
  canvas.addEventListener(
    'wheel',
    (e) => {
      e.preventDefault();
      scale(Math.exp(-e.deltaY * 0.0015));
    },
    { passive: false },
  );
  canvas.onkeydown = (e) => {
    if (!['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(e.key)) return;
    e.preventDefault();
    stop();
    yaw += e.key === 'ArrowLeft' ? -0.09 : e.key === 'ArrowRight' ? 0.09 : 0;
    pitch = clamp(pitch + (e.key === 'ArrowUp' ? 0.07 : e.key === 'ArrowDown' ? -0.07 : 0), 0.18, 1.48);
    render();
  };
  await document.fonts.ready;
  renderer.shadowMap.needsUpdate = true;
  showYear(cfg.fin);
  resize();
  new ResizeObserver(resize).observe(frame);
  window.atlasFilm = film;
}
iniciar().catch((e) => {
  el('error').hidden = false;
  el('error').textContent = tr(errorText);
  window.atlasError = String(e);
});
