"""setup_habitacion.py - Crea el hardware de la habitacion a partir de config.py.

Los pines salen SOLO de config.py (PIR en GP14 y HW-483 en GP15). No toca
ningun pin al importarse: crear_hardware() se llama solo si HABITACION_HABILITADO
es True.
"""


def validar_pines(pines, reservados):
    """Rechaza pines repetidos o reservados por el chip WiFi (GP23/24/25/29)."""
    vistos = []
    for pin in pines:
        if pin in reservados:
            raise ValueError("pin_reservado_wifi:%d" % pin)
        if pin in vistos:
            raise ValueError("pin_repetido:%d" % pin)
        vistos.append(pin)


def crear_hardware(cfg):
    """Devuelve (pin_puerta, pin_pir)."""
    validar_pines((cfg.PIN_PUERTA, cfg.PIN_PIR_HABITACION), cfg.PINES_RESERVADOS_WIFI)

    from machine import Pin

    # HW-483: el reed une la senal con GND cuando el iman esta cerca (puerta cerrada = 0).
    # La placa ya trae su resistencia a VCC; el pull-up interno solo la refuerza.
    puerta = Pin(cfg.PIN_PUERTA, Pin.IN, Pin.PULL_UP)
    pir = Pin(cfg.PIN_PIR_HABITACION, Pin.IN)   # HC-SR501: su salida ya es de 3,3 V
    return puerta, pir
