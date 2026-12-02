// Script manual scripts/asociar_habitacion_a_cuenta.sql: alta de la habitación
// a nombre de la dueña, y el recorrido completo que habilita (orden a la Pico,
// evento, aviso, solicitud de foto y foto guardada por el puente de la cámara).
import assert from 'node:assert/strict'
import { randomUUID } from 'node:crypto'
import { readFile } from 'node:fs/promises'
import { test } from 'node:test'
import { crearBase } from './_base.mjs'

const HABITACION = 'cuna-habitacion-01'
const LAMPARA = 'cuna-lampara-01'
const PRODUCTO = 'cuna-01'

async function leerScript() {
  const texto = await readFile(new URL('../scripts/asociar_habitacion_a_cuenta.sql', import.meta.url), 'utf8')
  const token = texto.match(/v_token\s+constant text := '([0-9a-f]{64})'/)[1]
  return { texto, token }
}

test('Asociar la habitación a la cuenta: requisitos, alta idempotente y recorrido completo', async (t) => {
  const b = await crearBase()
  t.after(() => b.db.close())
  const { db, web, servicio, contar } = b
  const { texto, token } = await leerScript()

  // Sin la cuenta en Auth, el script se detiene sin tocar nada.
  await assert.rejects(db.exec(texto), /No existe la cuenta aura@gmail.com/)
  assert.equal(await contar('cuna_private.dispositivos', 'id = $1', [HABITACION]), 0)

  const aura = await b.usuario('aura@gmail.com')
  const pico = await b.usuario('pico.cuna@example.com')
  const bebe = await b.bebe('Luna')
  await db.query('update cuna_private.bebes set creado_por = $1 where id = $2', [aura, bebe])
  await b.modulo(LAMPARA, 'cuna', PRODUCTO, [aura])
  await b.asignar(LAMPARA, '2026-01-01T00:00:00Z', bebe)
  await b.cuentaDispositivo(pico, LAMPARA)
  await db.query(
    "insert into cuna_private.destinatarios_telegram (dispositivo_id, nombre, chat_id) values ($1, 'Aura', 5001)",
    [LAMPARA])

  // Dos ejecuciones: el resultado es el mismo (idempotente).
  await db.exec(texto)
  await db.exec(texto)

  const disp = (await db.query('select * from cuna_private.dispositivos where id = $1', [HABITACION])).rows[0]
  assert.deepEqual(
    [disp.activo, disp.tipo, disp.producto_id, disp.token_sha256],
    [true, 'habitacion', PRODUCTO, token])
  assert.equal(await contar('cuna_private.duenos_dispositivo', 'dispositivo_id = $1 and usuario_id = $2 and activo', [HABITACION, aura]), 1)
  assert.equal(await contar('cuna_private.asignaciones_bebe', 'dispositivo_id = $1 and bebe_id = $2', [HABITACION, bebe]), 1)
  assert.equal(await contar('cuna_private.destinatarios_telegram', 'dispositivo_id = $1 and chat_id = 5001 and activo', [HABITACION]), 1)

  // Al conectarse, la Pico informa los dos sensores apagados (comandos.estado_para_nube).
  const informe = await web(pico, 'public.reportar_estado_modulo($1::jsonb)',
    [JSON.stringify({ monitoreo_puerta: false, monitoreo_movimiento: false })])
  assert.ok(informe.actualizados >= 2)

  // La web de la dueña activa la puerta; la Pico (cuenta del producto) recibe la orden y la confirma.
  const orden = randomUUID()
  await web(aura, 'public.solicitar_orden($1, $2, $3, $4::jsonb)',
    [orden, HABITACION, 'room_monitor_set', JSON.stringify({ sensor: 'puerta', enabled: true })])
  const entregada = await web(pico, 'public.tomar_orden_modulo()')
  assert.equal(entregada.command_id, orden)
  await web(pico, 'public.confirmar_orden_modulo($1, true, $2::jsonb, null)',
    [orden, JSON.stringify({ sensor: 'puerta', enabled: true })])

  // La Pico informa la apertura con su token: evento, aviso de Telegram y foto pendiente.
  const evento = randomUUID()
  const ahora = new Date().toISOString()
  const r = await servicio('public.ingestar_habitacion($1, $2, $3, $4, $5, $6, $7::jsonb)',
    [evento, HABITACION, token, 'puerta', ahora, ahora, '{}'])
  assert.equal(r, 'creado')
  assert.equal(await contar('cuna_private.avisos', 'event_id = $1', [evento]), 1)
  const foto = (await db.query('select estado from public.fotos where event_id = $1', [evento])).rows[0]
  assert.equal(foto.estado, 'pendiente')

  // El puente de la cámara (sesión de la dueña) sube la imagen y la registra.
  const ruta = `${HABITACION}/${evento}.jpg`
  await b.como('authenticated', aura, () =>
    db.query("insert into storage.objects (bucket_id, name) values ('fotos-habitacion', $1)", [ruta]))
  const registro = await web(aura, 'public.registrar_foto($1, $2)', [evento, ruta])
  assert.equal(registro.resultado, 'creado')
  assert.equal((await db.query('select estado from public.fotos where event_id = $1', [evento])).rows[0].estado, 'guardada')
  // El aviso de la foto es solo texto, también a Telegram.
  assert.equal(await contar('public.eventos', "device_id = $1 and tipo = 'foto_tomada'", [HABITACION]), 1)

  // El movimiento sigue apagado: su evento se rechaza.
  const r2 = await servicio('public.ingestar_habitacion($1, $2, $3, $4, $5, $6, $7::jsonb)',
    [randomUUID(), HABITACION, token, 'movimiento_habitacion', ahora, ahora, '{}'])
  assert.equal(r2, 'monitoreo_inactivo')
})

test('Asociar la habitación: sin la migración de habitación se detiene', async (t) => {
  const b = await crearBase()
  t.after(() => b.db.close())
  const { texto } = await leerScript()
  await b.usuario('aura@gmail.com')
  await b.db.exec("delete from storage.buckets where id = 'fotos-habitacion'")
  await assert.rejects(b.db.exec(texto), /Falta la migración 20261118000600_habitacion.sql/)
})
