import { unzipSync, strFromU8 } from 'fflate'
import { describe, expect, it } from 'vitest'
import { COLUMNAS_EXCEL, type RegistroHistorial } from '../src/models/historial.ts'
import { generarXlsx } from '../src/utils/excel.ts'
import { filasExcel } from '../src/utils/historial.ts'

// En jsdom el Blob no es el de Node: se lee con FileReader.
const bytesDe = (blob: Blob) =>
  new Promise<Uint8Array>((resolver, rechazar) => {
    const lector = new FileReader()
    lector.onload = () => resolver(new Uint8Array(lector.result as ArrayBuffer))
    lector.onerror = () => rechazar(lector.error)
    lector.readAsArrayBuffer(blob)
  })

async function leer(registros: RegistroHistorial[]) {
  const blob = await generarXlsx(filasExcel(registros))
  const bytes = await bytesDe(blob)
  const archivos = unzipSync(bytes)
  const texto = Object.fromEntries(Object.entries(archivos).map(([n, c]) => [n, strFromU8(c)]))
  return { archivos: Object.keys(archivos), texto }
}

const TOMA: RegistroHistorial = {
  registro_id: 'r-1',
  ts: '2026-11-19T03:30:15Z',
  tipo: 'toma_completa',
  bebe_id: 'bebe-luna',
  device_id: 'cuna-alimentacion-01',
  descripcion: 'Toma completada',
  valor: 60,
  unidad: 'g',
  toma: { peso_inicial_g: 250, peso_final_g: 190, cantidad_g: 60, duracion_s: 900 },
  foto: null,
}
const FOTO: RegistroHistorial = {
  ...TOMA,
  registro_id: 'r-2',
  tipo: 'foto_tomada',
  device_id: 'cuna-habitacion-01',
  valor: null,
  unidad: null,
  toma: null,
  foto: { estado: 'guardada', ruta: 'cuna-habitacion-01/x.jpg', motivo: null },
}
const MEDICION: RegistroHistorial = {
  ...TOMA,
  registro_id: 'r-3',
  ts: '2026-11-19T05:10:00Z',
  tipo: 'temperatura_ambiente',
  device_id: 'cuna-habitacion-01',
  descripcion: null,
  valor: 24.5,
  unidad: '°C',
  toma: null,
}

const hojaDe = (texto: Record<string, string>) => {
  const nombre = Object.keys(texto).find((n) => /xl\/worksheets\/sheet1\.xml$/.test(n))
  return texto[nombre!]
}
const cadenas = (texto: Record<string, string>) => {
  const nombre = Object.keys(texto).find((n) => /sharedStrings\.xml$/.test(n))
  return nombre ? texto[nombre] : ''
}

const desescapar = (s: string) =>
  s.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&amp;/g, '&')

/** Índice de columna (0 = A) a partir de una referencia como «C12». */
const columnaDe = (ref: string) => [...ref.replace(/\d+$/, '')].reduce((n, l) => n * 26 + l.charCodeAt(0) - 64, 0) - 1

/**
 * Lee la hoja como matriz de 12 columnas, tal como la vería Excel: resuelve las
 * cadenas compartidas y deja null donde no hay celda o la celda no tiene valor.
 */
function matriz(texto: Record<string, string>): (string | number | null)[][] {
  const compartidas = [...cadenas(texto).matchAll(/<si>([\s\S]*?)<\/si>/g)].map((m) =>
    desescapar([...m[1].matchAll(/<t[^>]*>([\s\S]*?)<\/t>/g)].map((t) => t[1]).join('')),
  )
  return [...hojaDe(texto).matchAll(/<row\b[^>]*>([\s\S]*?)<\/row>/g)].map((fila) => {
    const celdas: (string | number | null)[] = Array(COLUMNAS_EXCEL.length).fill(null)
    for (const c of fila[1].matchAll(/<c\b([^>]*?)(?:\/>|>([\s\S]*?)<\/c>)/g)) {
      const ref = /\br="([A-Z]+\d+)"/.exec(c[1])![1]
      const tipo = /\bt="(\w+)"/.exec(c[1])?.[1]
      const v = /<v>([\s\S]*?)<\/v>/.exec(c[2] ?? '')?.[1]
      const enLinea = /<t[^>]*>([\s\S]*?)<\/t>/.exec(c[2] ?? '')?.[1]
      let valor: string | number | null = null
      if (tipo === 's' && v !== undefined) valor = compartidas[Number(v)]
      else if (tipo === 'inlineStr' && enLinea !== undefined) valor = desescapar(enLinea)
      else if (tipo === 'str' && v !== undefined) valor = desescapar(v)
      else if (v !== undefined) valor = Number(v)
      celdas[columnaDe(ref)] = valor === '' ? null : valor
    }
    return celdas
  })
}

const esperado = (registros: RegistroHistorial[]) =>
  filasExcel(registros).map((f) => COLUMNAS_EXCEL.map((c) => (f[c] === '' ? null : f[c])))

describe('Archivo .xlsx real (HU-27)', () => {
  it('es un libro con una hoja y contiene los encabezados de DEC-06', async () => {
    const { archivos, texto } = await leer([TOMA, FOTO])
    expect(archivos.some((n) => n.endsWith('xl/workbook.xml'))).toBe(true)
    const contenido = hojaDe(texto) + cadenas(texto)
    for (const columna of COLUMNAS_EXCEL) expect(contenido).toContain(columna)
  })

  it('los encabezados son exactamente las 12 columnas de DEC-06, en orden (CA-27.1, CA-27.3)', async () => {
    const { texto } = await leer([TOMA])
    expect(matriz(texto)[0]).toEqual([...COLUMNAS_EXCEL])
  })

  it('lleva una fila por registro más la de encabezados', async () => {
    const { texto } = await leer([TOMA, FOTO])
    expect((hojaDe(texto).match(/<row\b/g) ?? []).length).toBe(3)
  })

  it('cada celda coincide con el historial, fila por fila y en el mismo orden (CA-27.4, CA-27.5)', async () => {
    const registros = [TOMA, FOTO, MEDICION]
    const { texto } = await leer(registros)
    const hoja = matriz(texto)
    expect(hoja).toHaveLength(registros.length + 1)
    expect(hoja.slice(1)).toEqual(esperado(registros))
  })

  it('los campos que no aplican quedan como celdas vacías (CA-27.3)', async () => {
    const { texto } = await leer([TOMA, FOTO, MEDICION])
    const [, toma, foto, medicion] = matriz(texto)
    const col = (nombre: (typeof COLUMNAS_EXCEL)[number]) => COLUMNAS_EXCEL.indexOf(nombre)
    const deToma = ['peso_inicial_g', 'peso_final_g', 'cantidad_g', 'duracion_s'] as const
    for (const c of deToma) expect(toma[col(c)]).not.toBeNull()
    for (const c of [...deToma, 'valor', 'unidad'] as const) expect(foto[col(c)]).toBeNull()
    for (const c of [...deToma, 'descripcion'] as const) expect(medicion[col(c)]).toBeNull()
    expect(medicion[col('valor')]).toBe(24.5)
    expect(medicion[col('unidad')]).toBe('°C')
  })

  it('un período sin registros lleva solo la fila de encabezados (CA-27.5)', async () => {
    const { texto } = await leer([])
    expect((hojaDe(texto).match(/<row\b/g) ?? []).length).toBe(1)
    expect(matriz(texto)).toEqual([[...COLUMNAS_EXCEL]])
  })

  it('guarda los valores de la toma y de la fecha civil de Costa Rica', async () => {
    const { texto } = await leer([TOMA])
    const contenido = hojaDe(texto) + cadenas(texto)
    expect(contenido).toContain('2026-11-18')
    expect(contenido).toContain('21:30:15')
    expect(contenido).toContain('toma_completa')
    expect(contenido).toContain('>250<')
    expect(contenido).toContain('>900<')
  })

  it('no contiene fotos, rutas ni enlaces (CA-27.2)', async () => {
    const { archivos, texto } = await leer([FOTO])
    expect(archivos.some((n) => /media\/|drawings\/|hyperlink|externalLink/i.test(n))).toBe(false)
    const todo = Object.values(texto).join('\n')
    expect(todo).not.toContain('x.jpg')
    expect(todo).not.toContain('<hyperlink')
    expect(todo).not.toContain('<drawing')
    expect(todo).not.toContain('HYPERLINK(')
    expect(todo).not.toMatch(/TargetMode="External"/)
  })
})
