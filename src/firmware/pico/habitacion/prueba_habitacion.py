"""prueba_habitacion.py - Prueba de cableado de la habitacion, sin WiFi ni Supabase.

Ejecutalo en Thonny (con la Pico conectada) ANTES de correr main.py:
muestra cada cambio de la puerta (HW-483 en GP15) y del PIR (GP14).

Que debe pasar:
  - Iman pegado al sensor  -> "puerta: CERRADA (pin=0)"
  - Iman lejos             -> "puerta: ABIERTA (pin=1)"
    Si sale al reves, cambia PUERTA_ABIERTA_ES_ALTO en config.py.
  - Al encender el PIR, espera ~60 s. Despues, al pasar la mano -> "PIR: MOVIMIENTO".
    El HC-SR501 mantiene la salida en 1 unos segundos (potenciometro Tx) y luego vuelve a 0.

Detener: boton Stop (Ctrl+C).
"""
import sys
import time

for _ruta in ("/common/utilities", "/habitacion", "/pico/common/utilities", "/pico/habitacion"):
    if _ruta not in sys.path:
        sys.path.append(_ruta)

import config  # noqa: E402
from machine import Pin  # noqa: E402

puerta = Pin(config.PIN_PUERTA, Pin.IN, Pin.PULL_UP)
pir = Pin(config.PIN_PIR_HABITACION, Pin.IN)


def texto_puerta(valor):
    abierta = (valor == 1) == config.PUERTA_ABIERTA_ES_ALTO
    return "puerta: %s (pin=%d)" % ("ABIERTA" if abierta else "CERRADA", valor)


def texto_pir(valor):
    return "PIR: %s (pin=%d)" % ("MOVIMIENTO" if valor else "quieto", valor)


print("Prueba de la habitacion: puerta GP%d, PIR GP%d" % (config.PIN_PUERTA, config.PIN_PIR_HABITACION))
anterior_puerta = puerta.value()
anterior_pir = pir.value()
inicio = time.ticks_ms()
print(texto_puerta(anterior_puerta))
print(texto_pir(anterior_pir))

try:
    while True:
        p = puerta.value()
        m = pir.value()
        segundos = time.ticks_diff(time.ticks_ms(), inicio) // 1000
        if p != anterior_puerta:
            print("[%4d s] %s" % (segundos, texto_puerta(p)))
            anterior_puerta = p
        if m != anterior_pir:
            print("[%4d s] %s" % (segundos, texto_pir(m)))
            anterior_pir = m
        time.sleep_ms(20)
except KeyboardInterrupt:
    print("Prueba detenida")
