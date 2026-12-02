# Módulo de habitación: puesta en marcha

Recorrido completo:

```
HW-483 (GP15) / PIR (GP14) → Pico 2 W ──HTTPS──► ingesta ──► evento + aviso de Telegram
                                                          └─► foto pendiente (public.fotos)
puente_camara.py (PC) ──► cuadro de IP Camera Lite ──► almacén fotos-habitacion ──► registrar_foto
web (Habitación) ──► activar/desactivar puerta y movimiento (room_monitor_set) ──► Pico
```

La alarma local no existe (CA-17.3). Telegram recibe solo texto: «Se abrió la
puerta de la habitación», «Se detectó movimiento en la habitación» y «Se tomó
una fotografía». La imagen se ve en la web, en la página Habitación (CA-07.4).

`puente_camara.py` reemplaza a `monitor.py`: no usa el puerto serie ni el bot.

## 1. Cableado (Pico 2 W)

| Sensor | Pin del sensor | Pico |
|---|---|---|
| HW-483 (puerta) | S (señal) | GP15 (pin físico 20) |
| HW-483 | `+` (centro) | **3V3(OUT), pin 36**. Nunca VBUS: con 5 V la señal entra a 5 V al GPIO |
| HW-483 | `-` | GND (por ejemplo, pin 18) |
| PIR HC-SR501 | OUT | GP14 (pin físico 19) |
| PIR HC-SR501 | VCC / GND | Igual que en la cuna (el HC-SR501 se alimenta con 5 V, VBUS pin 40; su salida es de 3,3 V) |

El imán va en la hoja de la puerta y el HW-483 en el marco.

## 2. Supabase (una sola vez)

En el SQL Editor del proyecto, ejecuta
[`supabase/scripts/asociar_habitacion_a_cuenta.sql`](../../../../supabase/scripts/asociar_habitacion_a_cuenta.sql).
Registra `cuna-habitacion-01` con el token de la Pico, lo deja a nombre de
`aura@gmail.com`, le asigna el bebé y copia los chats de Telegram ya
vinculados. Las tres consultas del final deben devolver filas.

## 3. Pico

1. `secrets.py` ya tiene `HABITACION_DEVICE_ID` y `HABITACION_TOKEN` (el token
   cuyo SHA-256 está en el script SQL). Si generas otro token, cambia también
   `v_token` en el script y vuelve a ejecutarlo.
2. `config.py`: `MODULO = "habitacion"` y `HABITACION_HABILITADO = True`.
3. Copia a la Pico `main.py`, `secrets.py` y las carpetas `common/` y `habitacion/`.
4. Prueba de cableado sin red: ejecuta `habitacion/prueba_habitacion.py` en Thonny.
   Con el imán pegado debe decir `CERRADA`; al separarlo, `ABIERTA`. Si sale al
   revés, cambia `PUERTA_ABIERTA_ES_ALTO` en `config.py`.
5. Ejecuta `main.py`. Debe mostrar `Habitacion: habilitada (puerta GP15, PIR GP14)`,
   `Ordenes remotas: habilitadas` y, tras conectarse, `Ordenes: estado informado al servidor`.
   El PIR no informa nada durante los primeros 60 s (`Habitacion: PIR listo`).

## 4. Teléfono (IP Camera Lite)

1. Conecta la PC a la misma red que el teléfono (por ejemplo, su hotspot).
2. Abre IP Camera Lite, toca **Turn on IP Camera Server** y anota la dirección
   que muestra (por ejemplo `http://172.20.10.1:8081`). En un iPhone que también
   da el hotspot, suele ser `172.20.10.1`.
3. Deja la app abierta y la pantalla encendida: en segundo plano deja de transmitir.

## 5. Puente en la computadora

```powershell
cd src\backend\Integrations\Camara
python -m pip install --user -r requirements.txt
```

Edita `camara.local.json` (git lo ignora; plantilla: `camara.example.json`):
`camara_url` = la dirección de la app con `/video` al final, y `camara_usuario` /
`camara_clave` = los de IP Camera Lite. Deja `password` vacío: se pide al
arrancar (contraseña de `aura@gmail.com` en la web).

```powershell
python puente_camara.py
```

Debe mostrar `Sesion iniciada`, `Camara lista` y `Esperando eventos`.

## 6. Demostración

1. En la web, página Habitación, activa **Puerta** y/o **Movimiento**. Espera
   «Confirmado por la Pico».
2. Abre la puerta. En la consola de la Pico: `Habitacion: puerta` y `Habitacion: HTTP 201`.
   `HTTP 409` = ese sensor está apagado en el servidor; `HTTP 422` = el módulo no
   tiene bebé (vuelve a ejecutar el script SQL); `HTTP 401` = el token no coincide.
3. Llega el aviso a Telegram; el puente muestra `foto guardada`, y la foto
   aparece en la web junto al evento.

Reglas que conviene conocer:
- Con el monitoreo de un sensor apagado no se informa nada (ni se manda aviso).
- Una puerta que se queda abierta no repite el evento; cerrar no avisa.
- Si la cámara no responde en 3 intentos, la foto queda registrada como «cámara no
  disponible». Un evento de hace más de 2 minutos (puente apagado) no recibe
  una foto tomada después.

## Pruebas

```powershell
python -m unittest test_puente_camara        # puente (simulado, sin red)
```

Firmware: `src/firmware/pico/tests` (`python -m unittest discover -p "test_*.py"`).
Script SQL: `cd supabase; node --test tests/asociar-habitacion.test.mjs` (PGlite).
