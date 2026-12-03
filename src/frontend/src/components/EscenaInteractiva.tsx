import { useEffect, useState, type CSSProperties } from 'react'
import { Link } from 'react-router'
import type { ImagenProducto, PuntoEscena, Vertice } from '../models/productos.ts'
import Icono from './Icono.tsx'
import './EscenaInteractiva.css'

export type PuntoActivable = PuntoEscena & {
  /** Con ruta, el objeto es un enlace; sin ruta, llama a alSeleccionar. */
  ruta?: string
  alSeleccionar?: () => void
  /** Marca el objeto como el panel abierto. */
  activo?: boolean
}

type Props = {
  imagen: ImagenProducto
  puntos: PuntoActivable[]
  /** Se llama si la imagen no carga; el padre debe ofrecer la lista de funciones. */
  alFallar?: () => void
}

type EstiloVariables = CSSProperties & Record<`--${string}`, string>

/** Tiempo que la pista deja resaltados todos los objetos. */
const DURACION_PISTA_MS = 2500

function poligono(forma: readonly Vertice[], imagen: ImagenProducto): string {
  const pct = (v: number, total: number) => `${+((v / total) * 100).toFixed(3)}%`
  const vertices = forma.map(([x, y]) => `${pct(x, imagen.ancho)} ${pct(y, imagen.alto)}`)
  return `polygon(${vertices.join(', ')})`
}

/**
 * Escena al estilo de los juegos de buscar objetos: cada objeto de la imagen
 * es su propio botón. Cada pieza es una copia de la imagen recortada con el
 * contorno del objeto (clip-path), así que solo el dibujo recibe el toque y,
 * al pasar el puntero o enfocar, se ilumina con un halo que sigue su forma.
 * El contenedor tiene la proporción de la imagen, por lo que los contornos en
 * porcentaje coinciden a cualquier ancho.
 */
function EscenaInteractiva({ imagen, puntos, alFallar }: Props) {
  const [fallo, setFallo] = useState(false)
  const [pista, setPista] = useState(false)

  useEffect(() => {
    if (!pista) return
    const temporizador = setTimeout(() => setPista(false), DURACION_PISTA_MS)
    return () => clearTimeout(temporizador)
  }, [pista])

  if (fallo) return null

  return (
    <div
      className={pista ? 'escena escena-con-pista' : 'escena'}
      style={{ aspectRatio: `${imagen.ancho} / ${imagen.alto}`, '--imagen': `url("${imagen.src}")` } as EstiloVariables}
    >
      <img
        className="escena-imagen"
        src={imagen.src}
        width={imagen.ancho}
        height={imagen.alto}
        alt={imagen.alt}
        draggable={false}
        onError={() => {
          setFallo(true)
          alFallar?.()
        }}
      />
      {puntos.map((p) => {
        const estilo: EstiloVariables = { '--x': `${p.x}%`, '--y': `${p.y}%` }
        const contenido = (
          <>
            {p.formas.map((forma, i) => (
              <span key={i} className="escena-halo" aria-hidden="true">
                <span className="escena-pieza" style={{ clipPath: poligono(forma, imagen) }} />
              </span>
            ))}
            <span className="escena-etiqueta" aria-hidden="true">
              {p.etiqueta}
            </span>
          </>
        )
        return p.ruta ? (
          <Link
            key={p.id}
            to={p.ruta}
            className="escena-objeto"
            style={estilo}
            aria-label={p.etiqueta}
            data-punto={p.id}
          >
            {contenido}
          </Link>
        ) : (
          <button
            key={p.id}
            type="button"
            className="escena-objeto"
            style={estilo}
            aria-label={p.etiqueta}
            aria-haspopup="dialog"
            aria-pressed={p.activo ?? false}
            data-punto={p.id}
            onClick={p.alSeleccionar}
          >
            {contenido}
          </button>
        )
      })}
      <button
        type="button"
        className="escena-boton-pista"
        aria-pressed={pista}
        onClick={() => setPista(true)}
      >
        <Icono nombre="figuras" tamano={18} />
        Pista
      </button>
    </div>
  )
}

export default EscenaInteractiva
