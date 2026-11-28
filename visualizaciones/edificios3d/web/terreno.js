// Todos los ejes y alturas están en metros locales. La primera fila mira al norte.
async function crearRelieve(datos) {
  const {ancho, n} = datos, paso = ancho / (n - 1);
  const cotas = new Int16Array(await leerPaquete(datos.cotas));
  if (cotas.length !== n*n) throw new Error('Invalid terrain grid');
  const centro = cotas[(n*n - 1)/2];
  const altura = (i) => (cotas[i] - centro)/2;
  let min = Infinity, max = -Infinity;
  for (let i = 0; i < cotas.length; i++) {
    min = Math.min(min, altura(i));
    max = Math.max(max, altura(i));
  }
  function cota(este, norte) {
    const u = clamp((este + ancho/2)/paso, 0, n-1);
    const v = clamp((ancho/2 - norte)/paso, 0, n-1);
    const i = Math.min(Math.floor(u), n-2), j = Math.min(Math.floor(v), n-2);
    const a = j*n+i, fx = u-i, fy = v-j;
    const b = altura(a+1), c = altura(a+n);
    return fx+fy <= 1 ? altura(a)*(1-fx-fy) + b*fx + c*fy :
      altura(a+n+1)*(fx+fy-1) + b*(1-fy) + c*(1-fx);
  }
  function geometria(horizonte) {
    // Un anillo exterior prolonga el borde hacia la niebla sin una pared artificial.
    const geom = new T.PlaneGeometry(ancho, ancho, n+1, n+1);
    const pos = geom.getAttribute('position');
    function eje(i) {
      if (i < 0) return -horizonte;
      if (i >= n) return horizonte;
      return i*paso - ancho/2;
    }
    for (let j = -1; j <= n; j++) {
      for (let i = -1; i <= n; i++) {
        const z = altura(clamp(j,0,n-1)*n + clamp(i,0,n-1));
        pos.setXYZ((j+1)*(n+2) + i+1, eje(i), -eje(j), z);
      }
    }
    geom.computeVertexNormals();
    return geom;
  }
  function alturaCamara(este, norte, dx, dn, objetivo, prevista, margen) {
    // Mantener libre la visual desde el punto de mira hasta la cámara, incluso
    // cuando una ladera intermedia es más alta que ambos extremos del recorrido.
    let y = prevista;
    const pasos = 96;
    for (let i = 1; i <= pasos; i++) {
      const t = i/pasos;
      const suelo = cota(este + t*dx, norte + t*dn);
      y = Math.max(y, objetivo + (suelo - objetivo)/t + margen);
    }
    return y;
  }
  return {min, max, cota, geometria, alturaCamara};
}
