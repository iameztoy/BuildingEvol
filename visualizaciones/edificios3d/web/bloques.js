// Decodifica un barrio cada vez. Three.js descarta los bloques fuera del encuadre de la cámara.
async function cargarBloques(texto, fichas, scene, material, palette, relieve) {
  const cargas = texto.split('\n'), dibujados = [];
  for (let i = 0; i < fichas.length; i++) {
    const ficha = fichas[i], n = ficha.puntos;
    const planos = new Uint8Array(await leerPaquete(cargas[i]));
    const raw = new ArrayBuffer(16*n);
    const destino = new Uint8Array(raw);
    for (let b=0; b<16; b++) {
      for (let j=0; j<n; j++) destino[j*16+b] = planos[b*n+j];
    }
    const valores = new Uint16Array(raw);
    for (let j=8; j<valores.length; j++) valores[j] += valores[j-8];
    const shorts = new Int16Array(raw, 0, 8*n), bytes = new Int8Array(raw, 0, 16*n);
    const posiciones = new Float32Array(3*n), normales = new Int8Array(3*n), colores = new Uint8Array(3*n);
    const techos = new Float32Array(n), locales = relieve ? new Float32Array(n) : null;
    for (let j=0; j<n; j++) {
      const s=j*8, b=j*16, k=j*3;
      posiciones[k] = ficha.centro[0] + shorts[s]*ficha.paso;
      posiciones[k+1] = shorts[s+2]*.1;
      posiciones[k+2] = -(ficha.centro[1] + shorts[s+1]*ficha.paso);
      normales[k] = bytes[b+10]; normales[k+1] = bytes[b+12]; normales[k+2] = -bytes[b+11];
      if (relieve) locales[j] = shorts[s+3]*.1;
      techos[j] = shorts[s+4]*.1;
      colores.set(palette[bytes[b+13]], k);
    }
    const g = new T.BufferGeometry();
    g.setAttribute('position', new T.BufferAttribute(posiciones,3));
    g.setAttribute('normal', new T.BufferAttribute(normales,3,true));
    g.setAttribute('color', new T.BufferAttribute(colores,3,true));
    g.setAttribute('roofHeight', new T.BufferAttribute(techos,1));
    if (relieve) g.setAttribute('alturaLocal', new T.BufferAttribute(locales,1));
    const longitud = ficha.indices[ficha.indices.length-1];
    const indices = n <= 65536 ? new Uint16Array(longitud) : new Uint32Array(longitud);
    const bytesIndice = new Uint8Array(indices.buffer), paso = indices.BYTES_PER_ELEMENT;
    for (let b=0; b<paso; b++) {
      for (let j=0; j<longitud; j++) bytesIndice[j*paso+b] = planos[16*n+b*longitud+j];
    }
    for (let j=1; j<longitud; j++) indices[j] += indices[j-1];
    g.setIndex(new T.BufferAttribute(indices,1));
    g.computeBoundingSphere();
    const pieza = new T.Mesh(g, material);
    pieza.castShadow = pieza.receiveShadow = true;
    scene.add(pieza);
    dibujados.push({g, ficha});
  }
  return dibujados;
}
