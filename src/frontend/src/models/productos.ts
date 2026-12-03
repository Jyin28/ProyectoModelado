import type { NombreIcono } from '../utils/iconos.ts'

/** Vértice de un contorno, en píxeles de la imagen original. */
export type Vertice = readonly [x: number, y: number]

/**
 * Objeto de una escena: el propio dibujo es el botón, como en los juegos de
 * buscar objetos. Cada contorno recorta el objeto de la imagen; un objeto
 * puede tener varias piezas (por ejemplo, las seis figuras LED).
 */
export type PuntoEscena = {
  id: string
  etiqueta: string
  icono: NombreIcono
  /** Ancla del nombre en % del ancho y del alto de la imagen completa. */
  x: number
  y: number
  formas: readonly (readonly Vertice[])[]
}

export type ImagenProducto = {
  src: string
  ancho: number
  alto: number
  alt: string
}

/** Escena de inicio de Productos: public/productos/habitacion-interactiva.png (1672 × 941). */
export const IMAGEN_HABITACION: ImagenProducto = {
  src: '/productos/habitacion-interactiva.png',
  ancho: 1672,
  alto: 941,
  alt: 'Habitación de bebé con una cuna de madera, el colchón, luces de estrella, luna y nube, un sensor blanco en la pared y un biberón sobre la cómoda.',
}

/** Estrella de cinco puntas con centro (cx, cy) y radio exterior r. */
function estrella(cx: number, cy: number, r: number): Vertice[] {
  return Array.from({ length: 10 }, (_, i) => {
    const radio = i % 2 === 0 ? r : r * 0.58
    const angulo = -Math.PI / 2 + (i * Math.PI) / 5
    return [Math.round(cx + radio * Math.cos(angulo)), Math.round(cy + radio * Math.sin(angulo))] as const
  })
}

export type AccesoProducto = PuntoEscena & {
  /** Ruta que abre el acceso. */
  ruta: string
  descripcion: string
}

/**
 * Los cinco accesos de la escena y de la lista «Productos». Las anclas son los
 * centros definidos en docs/prompts/claude-rediseno-interfaz.md; los contornos
 * se trazaron sobre habitacion-interactiva.png (1672 × 941). El colchón va
 * después de la cuna para quedar encima y recibir su propio toque.
 */
export const ACCESOS_PRODUCTOS: AccesoProducto[] = [
  {
    id: 'cuna',
    etiqueta: 'Cuna',
    descripcion: 'Lámpara, parlante y sensor de la cuna',
    icono: 'productos',
    x: 53,
    y: 48,
    ruta: '/cuna',
    formas: [[
      [592, 425], [612, 398], [780, 390], [1205, 403], [1224, 425], [1224, 745],
      [1198, 748], [1192, 705], [1108, 728], [1106, 822], [1078, 822], [1074, 742],
      [626, 702], [616, 756], [592, 756], [588, 440],
    ]],
  },
  {
    id: 'colchon',
    etiqueta: 'Colchón',
    descripcion: 'Pesaje y monitoreo del colchón',
    icono: 'peso',
    x: 52,
    y: 65,
    ruta: '/colchon',
    formas: [[
      [616, 598], [705, 560], [1192, 568], [1192, 655], [1078, 720], [618, 668],
    ]],
  },
  {
    id: 'figuras',
    etiqueta: 'Figuras LED',
    descripcion: 'Secuencias y tiempos de las luces',
    icono: 'figuras',
    x: 88,
    y: 28,
    ruta: '/figuras',
    formas: [
      estrella(1357, 243, 40),
      [[1490, 204], [1470, 206], [1452, 214], [1440, 230], [1436, 250], [1442, 270],
        [1455, 282], [1475, 286], [1494, 282], [1507, 270], [1492, 268], [1478, 260],
        [1468, 246], [1466, 228], [1474, 214]],
      [[1542, 270], [1538, 256], [1546, 242], [1560, 236], [1570, 238], [1576, 222],
        [1590, 214], [1606, 216], [1616, 228], [1626, 234], [1634, 246], [1632, 266],
        [1622, 274], [1550, 275]],
      estrella(1364, 337, 26),
      [[1428, 366], [1424, 350], [1432, 336], [1446, 332], [1452, 320], [1466, 312],
        [1482, 315], [1492, 328], [1504, 332], [1513, 345], [1511, 362], [1500, 368],
        [1436, 369]],
      estrella(1576, 328, 30),
    ],
  },
  {
    id: 'habitacion',
    etiqueta: 'Habitación',
    descripcion: 'Sensor de movimiento del kit',
    icono: 'movimiento',
    x: 36,
    y: 32,
    ruta: '/habitacion',
    formas: [[
      [575, 262], [625, 262], [645, 280], [690, 248], [690, 305], [645, 316],
      [630, 338], [575, 338], [560, 320], [560, 280],
    ]],
  },
  {
    id: 'alimentacion',
    etiqueta: 'Alimentación',
    descripcion: 'Tomas y temperatura del biberón',
    icono: 'toma',
    x: 82,
    y: 50,
    ruta: '/alimentacion',
    formas: [[
      [1372, 390], [1386, 390], [1392, 422], [1405, 428], [1408, 450], [1412, 520],
      [1402, 533], [1352, 533], [1342, 520], [1346, 450], [1349, 428], [1364, 422],
    ]],
  },
]

/** Vistas especializadas que no tienen un objeto en la escena. */
export const VISTAS_ESPECIALIZADAS = [
  { ruta: '/habitacion/camara', etiqueta: 'Cámara del teléfono', descripcion: 'Usar este teléfono como cámara' },
]
