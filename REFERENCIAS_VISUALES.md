# Qué tomar de mapped.earth para una serie de ciudades

Revisé fotogramas de dos reels en la galería pública del autor, que aloja los vídeos y enlaza a los originales de Instagram. También consulté su mapa interactivo de edificios de Barcelona. Las observaciones se refieren a esas piezas. El análisis es visual y narrativo y no incluye estadísticas de audiencia. [Galería de mapped.earth](https://mapped.earth/)

| Pieza | Qué se ve | Aplicación en Atlas urbano |
| --- | --- | --- |
| Roma occidental y oriental | En la apertura aparece 1453. Segundos después la cronología vuelve a la Antigüedad. El mapa mantiene su encuadre mientras el rojo avanza sobre el Mediterráneo y el año permanece en el mismo lugar. [Reel de Roma](https://www.instagram.com/reel/Ddlr3ZcghdB/) | Mostrar la ciudad terminada durante un segundo da al espectador una forma que reconocer. Al volver a 1850, el año y el contador ocupan posiciones fijas para que se pueda seguir la aparición de las manzanas. |
| Faros de Nueva Escocia | En el mapa nocturno se distingue la costa por el ritmo de sus luces. Entre dos fotogramas cambia qué puntos brillan. El título y el fondo permanecen quietos. [Reel de los faros](https://www.instagram.com/reel/DgNfAPvBqBN/) | Mantener la cámara fija y concentrar el movimiento en las huellas que se incorporan. En pausas sucesivas se puede reconocer el mismo patio o el mismo cruce. |
| Edificios de Barcelona | Su interactivo usa altura, color por año y una cronología que se puede recorrer. Explica cómo trata las fechas aproximadas y qué edificios cubre la fuente. [Mapa y metodología](https://mapped.earth/cities/barcelona) | En nuestra planta cenital se leen el vacío de las calles y los patios. Los cinco colores conservan el mismo significado entre ciudades. El contador conserva los años publicados, incluidos sus saltos, y la ficha permite examinarlos. |

## La pieza de Barcelona

El encuadre de 4,9 km coloca en el mismo plano los chaflanes del Eixample y la trama más irregular de Ciutat Vella. Ese contraste da al espectador algo concreto que buscar cuando empieza el reloj. El localizador superior muestra qué parte del municipio entra en pantalla.

El fondo azul oscuro deja las calles en negativo. El papel marfil, el título en Instrument Serif y la fecha en terracota dan continuidad a la serie al cambiar de municipio. La leyenda queda fuera del dibujo para que el vídeo también funcione como imagen fija. Se puede detener en un año, identificar un patio y reanudar la reproducción sin perderlo de vista.

Para el pie de publicación, la pregunta «¿Reconoces el Eixample antes de que se complete su cuadrícula?» dirige la mirada a una forma visible. Los recuentos y la edición de la fuente acompañan esa pregunta. El máximo registrado en 1900 merece atribuirse al dato catastral y no interpretarse como un recuento exacto de obras terminadas ese año.

## El mapa 3D de Brooklyn

Mapped.earth permite girar la cámara, recorrer los años y distinguir las épocas por color. El mapa describe 330.121 edificios actuales. Combina las huellas y alturas de cubierta de NYC Open Data con el modelo municipal 3D y LiDAR para resolver retranqueos y torres. El código que sirve la página carga MapLibre GL y registra los edificios como una capa WebGL 3D personalizada. [Mapa y metodología de Brooklyn](https://mapped.earth/cities/brooklyn) · [Módulo público del mapa analizado](https://mapped.earth/_app/immutable/nodes/42.BGMxJCYh.js)

La página de Brooklyn carga un manifiesto público y teselas binarias preparadas por adelantado. La edición examinada anuncia 64 teselas para los 330.121 edificios. El cliente WebGL utiliza buffers y programas de sombreado propios. Estos archivos permiten identificar la parte pública de la cadena. El lenguaje, la base de datos y los trabajos internos de preparación del servidor no están documentados en esos recursos. [Manifiesto de teselas de Brooklyn](https://mapped.earth/static-data/cities/brooklyn/tiles.5699a2455d.json)

En nuestro estudio, Python descarga y une las capas por identificador, triangula las cubiertas y conserva los patios. Three.js usa la malla ordenada por año con un material de superficie rugosa, luz de cielo, sol lateral y sombras entre edificios. El MP4 se captura con la misma cámara WebGL que se reproduce en el visor. La edición incorpora el motor y la malla comprimida en un HTML autónomo. El paquete de Three.js se puede reconstruir con npm ci y npm run build desde visualizaciones/edificios3d/web/. [Materiales de Three.js](https://threejs.org/docs/pages/MeshStandardMaterial.html)

En Atlas urbano, el relieve y el color comunican variables distintas. La altura representa los metros publicados o estimados, mientras que el color y el año de aparición indican cuándo se construyó el edificio según su inventario. Se conservan los patios de las huellas. La traslación de cámara y el zoom se calculan en cada fotograma para que los edificios del primer plano y los del fondo se desplacen a distinta velocidad.
