import { act, fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, useLocation } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from '../src/App.tsx'
import EscenaInteractiva from '../src/components/EscenaInteractiva.tsx'
import FuncionesProducto from '../src/components/FuncionesProducto.tsx'
import ProveedorServicios from '../src/components/ProveedorServicios.tsx'
import {
  ACCESOS_PRODUCTOS,
  IMAGEN_HABITACION,
} from '../src/models/productos.ts'
import { serviciosNoConfigurados } from '../src/services/noConfigurado.ts'
import type { Servicios } from '../src/services/tipos.ts'

function Ruta() {
  return <p data-testid="ruta">{useLocation().pathname}</p>
}

function abrirApp(ruta: string) {
  return render(
    <MemoryRouter initialEntries={[ruta]}>
      <App />
      <Ruta />
    </MemoryRouter>,
  )
}

const ruta = () => screen.getByTestId('ruta').textContent

afterEach(() => vi.unstubAllEnvs())

// Centros que fija docs/prompts/claude-rediseno-interfaz.md (% desde arriba a la izquierda).
const ESPERADOS = [
  { nombre: 'Cuna', destino: '/cuna', x: '53%', y: '48%' },
  { nombre: 'Colchón', destino: '/colchon', x: '52%', y: '65%' },
  { nombre: 'Figuras LED', destino: '/figuras', x: '88%', y: '28%' },
  { nombre: 'Habitación', destino: '/habitacion', x: '36%', y: '32%' },
  { nombre: 'Alimentación', destino: '/alimentacion', x: '82%', y: '50%' },
]

describe('Productos: habitación interactiva', () => {
  it('usa la imagen incluida completa y en su proporción original', () => {
    abrirApp('/productos')
    const imagen = screen.getByRole('img', { name: /Habitación de bebé/ })
    expect(imagen).toHaveAttribute('src', '/productos/habitacion-interactiva.png')
    expect(imagen).toHaveAttribute('width', '1672')
    expect(imagen).toHaveAttribute('height', '941')
    expect(IMAGEN_HABITACION.ancho / IMAGEN_HABITACION.alto).toBeCloseTo(1672 / 941, 5)
    expect(imagen.parentElement).toHaveStyle({ aspectRatio: '1672 / 941' })
  })

  it.each(ESPERADOS)('el botón «$nombre» está en ($x, $y) y abre $destino', async ({ nombre, destino, x, y }) => {
    abrirApp('/productos')
    const escena = screen.getByRole('img', { name: /Habitación de bebé/ }).parentElement as HTMLElement
    const boton = within(escena).getByRole('link', { name: nombre })
    expect(boton.style.getPropertyValue('--x')).toBe(x)
    expect(boton.style.getPropertyValue('--y')).toBe(y)
    expect(boton).toHaveAttribute('href', destino)
    await userEvent.click(boton)
    expect(ruta()).toBe(destino)
  })

  it('cada objeto tiene un contorno dentro de la imagen, con al menos tres vértices', () => {
    for (const acceso of ACCESOS_PRODUCTOS) {
      expect(acceso.formas.length, acceso.id).toBeGreaterThan(0)
      for (const forma of acceso.formas) {
        expect(forma.length, acceso.id).toBeGreaterThanOrEqual(3)
        for (const [x, y] of forma) {
          expect(x, acceso.id).toBeGreaterThanOrEqual(0)
          expect(x, acceso.id).toBeLessThanOrEqual(IMAGEN_HABITACION.ancho)
          expect(y, acceso.id).toBeGreaterThanOrEqual(0)
          expect(y, acceso.id).toBeLessThanOrEqual(IMAGEN_HABITACION.alto)
        }
      }
    }
  })

  it('el colchón va después de la cuna para quedar encima de ella', () => {
    const ids = ACCESOS_PRODUCTOS.map((a) => a.id)
    expect(ids.indexOf('colchon')).toBeGreaterThan(ids.indexOf('cuna'))
  })

  it('debajo ofrece los mismos cinco accesos con sus nombres', () => {
    abrirApp('/productos')
    const lista = screen.getByRole('navigation', { name: 'Accesos a los productos' })
    const enlaces = within(lista).getAllByRole('link')
    const principales = enlaces.filter((e) => ESPERADOS.some((x) => x.destino === e.getAttribute('href')))
    expect(principales.map((e) => [e.querySelector('strong')?.textContent, e.getAttribute('href')])).toEqual(
      ESPERADOS.map((e) => [e.nombre, e.destino]),
    )
    // El colchón es uno solo: ya no hay una vista aparte «Colchón (Pico)».
    expect(within(lista).queryByRole('link', { name: /Colchón \(Pico\)/ })).not.toBeInTheDocument()
  })

  it('la cámara del teléfono solo se ofrece si está habilitada', () => {
    abrirApp('/productos')
    expect(screen.queryByRole('link', { name: /Cámara del teléfono/ })).not.toBeInTheDocument()
    vi.stubEnv('VITE_CAMARA_HABILITADA', 'true')
    abrirApp('/productos')
    expect(screen.getByRole('link', { name: /Cámara del teléfono/ })).toHaveAttribute('href', '/habitacion/camara')
  })

  it('si la imagen no carga, los accesos de la lista siguen funcionando', async () => {
    abrirApp('/productos')
    fireEvent.error(screen.getByRole('img', { name: /Habitación de bebé/ }))
    expect(screen.queryByRole('img', { name: /Habitación de bebé/ })).not.toBeInTheDocument()
    const lista = screen.getByRole('navigation', { name: 'Accesos a los productos' })
    await userEvent.click(within(lista).getByRole('link', { name: /Cuna/ }))
    expect(ruta()).toBe('/cuna')
  })
})

describe('Navegación: Productos sigue seleccionado dentro de un módulo', () => {
  it('Atrás vuelve a la pantalla anterior', async () => {
    abrirApp('/productos')
    await userEvent.click(screen.getAllByRole('link', { name: 'Cuna' })[0])
    expect(ruta()).toBe('/cuna')
    const nav = screen.getByRole('navigation', { name: 'Principal' })
    expect(within(nav).getByRole('link', { name: 'Productos' })).toHaveAttribute('aria-current', 'page')
    await userEvent.click(screen.getByRole('button', { name: /Atrás/ }))
    expect(ruta()).toBe('/productos')
  })

  it('sin historial previo, Atrás lleva a Productos', async () => {
    abrirApp('/figuras')
    await userEvent.click(screen.getByRole('button', { name: /Atrás/ }))
    expect(ruta()).toBe('/productos')
  })
})

describe('Usuario', () => {
  it('muestra la sesión, el cierre de sesión y el acceso a Bebés y dispositivos', async () => {
    const servicios: Servicios = {
      ...serviciosNoConfigurados,
      auth: {
        ...serviciosNoConfigurados.auth,
        obtenerSesion: () =>
          Promise.resolve({ ok: true, datos: { usuario_id: 'u-1', correo: 'ana@ejemplo.test' } }),
      },
    }
    render(
      <ProveedorServicios configurado servicios={servicios}>
        <MemoryRouter initialEntries={['/usuario']}>
          <App />
          <Ruta />
        </MemoryRouter>
      </ProveedorServicios>,
    )
    expect(await screen.findByText('ana@ejemplo.test')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Cerrar sesión' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('link', { name: /Abrir «Bebés y dispositivos»/ }))
    expect(ruta()).toBe('/bebes')
    // Bebés y dispositivos cuelga de Usuario.
    const nav = screen.getByRole('navigation', { name: 'Principal' })
    expect(within(nav).getByRole('link', { name: 'Usuario' })).toHaveAttribute('aria-current', 'page')
  })
})

describe('Funciones de un producto', () => {
  const funciones = [
    {
      id: 'luz',
      etiqueta: 'Lámpara',
      icono: 'lampara' as const,
      contenido: <button type="button">Aplicar</button>,
    },
    {
      id: 'sonido',
      etiqueta: 'Parlante',
      icono: 'audio' as const,
      contenido: <p>Ajustes del parlante</p>,
    },
  ]

  it('las funciones son pestañas: la primera ya está elegida y su panel a la vista', () => {
    render(<FuncionesProducto funciones={funciones} />)
    const pestanas = screen.getByRole('tablist', { name: 'Funciones' })
    expect(within(pestanas).getAllByRole('tab').map((t) => t.textContent)).toEqual(['Lámpara', 'Parlante'])
    expect(screen.getByRole('tab', { name: 'Lámpara' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByRole('tab', { name: 'Parlante' })).toHaveAttribute('aria-selected', 'false')
    const panel = screen.getByRole('tabpanel', { name: 'Lámpara' })
    expect(within(panel).getByRole('button', { name: 'Aplicar' })).toBeInTheDocument()
    expect(screen.queryByText('Ajustes del parlante')).not.toBeInTheDocument()
  })

  it('elegir una pestaña cambia el panel y no pulsa nada dentro de él', async () => {
    const alAplicar = vi.fn()
    render(
      <FuncionesProducto
        funciones={[
          { ...funciones[0], contenido: <button type="button" onClick={alAplicar}>Aplicar</button> },
          funciones[1],
        ]}
      />,
    )
    await userEvent.click(screen.getByRole('tab', { name: 'Parlante' }))
    expect(screen.getByRole('tabpanel', { name: 'Parlante' })).toHaveTextContent('Ajustes del parlante')
    expect(screen.queryByRole('button', { name: 'Aplicar' })).not.toBeInTheDocument()
    expect(alAplicar).not.toHaveBeenCalled()
  })

  it('las flechas y Inicio/Fin recorren las pestañas con el foco', async () => {
    render(<FuncionesProducto funciones={funciones} />)
    screen.getByRole('tab', { name: 'Lámpara' }).focus()
    await userEvent.keyboard('{ArrowRight}')
    expect(screen.getByRole('tab', { name: 'Parlante' })).toHaveFocus()
    expect(screen.getByRole('tab', { name: 'Parlante' })).toHaveAttribute('aria-selected', 'true')
    await userEvent.keyboard('{ArrowRight}')
    expect(screen.getByRole('tab', { name: 'Lámpara' })).toHaveAttribute('aria-selected', 'true')
    await userEvent.keyboard('{End}')
    expect(screen.getByRole('tab', { name: 'Parlante' })).toHaveAttribute('aria-selected', 'true')
    await userEvent.keyboard('{Home}')
    expect(screen.getByRole('tab', { name: 'Lámpara' })).toHaveAttribute('aria-selected', 'true')
  })

  it('un panel vacío (sin sesión o backend) lo explica en vez de quedar en blanco', () => {
    render(<FuncionesProducto funciones={[{ ...funciones[1], contenido: null }]} />)
    const panel = screen.getByRole('tabpanel', { name: 'Parlante' })
    expect(panel.querySelector('.producto-cuerpo')).toBeEmptyDOMElement()
    expect(within(panel).getByText(/necesita el backend configurado/)).toBeInTheDocument()
  })
})

describe('Escena interactiva', () => {
  const imagen = { src: '/x.png', ancho: 100, alto: 50, alt: 'x' }
  const punto = {
    id: 'a',
    etiqueta: 'Aparato',
    icono: 'peso' as const,
    x: 10,
    y: 20,
    formas: [[[0, 0], [50, 0], [50, 25]] as const, [[60, 30], [80, 30], [80, 50]] as const],
  }

  it('cada objeto tiene nombre accesible y una pieza recortada por contorno', () => {
    render(<EscenaInteractiva imagen={imagen} puntos={[{ ...punto, alSeleccionar: () => {} }]} />)
    const boton = screen.getByRole('button', { name: 'Aparato' })
    const piezas = boton.querySelectorAll<HTMLElement>('.escena-pieza')
    expect(piezas).toHaveLength(2)
    expect(piezas[0].style.clipPath).toBe('polygon(0% 0%, 50% 0%, 50% 50%)')
    expect(piezas[1].style.clipPath).toBe('polygon(60% 60%, 80% 60%, 80% 100%)')
  })

  it('la pista resalta todos los objetos y se apaga sola', () => {
    vi.useFakeTimers()
    try {
      render(<EscenaInteractiva imagen={imagen} puntos={[{ ...punto, alSeleccionar: () => {} }]} />)
      const pista = screen.getByRole('button', { name: 'Pista' })
      fireEvent.click(pista)
      expect(pista).toHaveAttribute('aria-pressed', 'true')
      expect(pista.parentElement).toHaveClass('escena-con-pista')
      act(() => vi.advanceTimersByTime(2500))
      expect(pista).toHaveAttribute('aria-pressed', 'false')
    } finally {
      vi.useRealTimers()
    }
  })
})
