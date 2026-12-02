"""setup_alimentacion.py - Crea el hardware de la alimentacion a partir de config.py.

Los pines salen SOLO de config.py (propuesta pendiente de cableado). No toca
ningun pin al importarse: crear_hardware() se llama solo si ALIMENTACION_HABILITADO
es True. Sin actuadores: solo se leen la celda de carga y el sensor de temperatura.

La temperatura sale del MISMO sensor AM2301 de la cuna (PIN_AM2301, clase DHT22 de
MicroPython). Como solo hay una Pico y un modulo por vez, el sensor se pasa de la
cuna a la alimentacion y usa el mismo pin. Aqui solo se usa la temperatura; la
humedad se ignora. No se importa sensores.py porque crea tambien el PIR.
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


def diagnosticar_dt(nivel_con_pulldown, nivel_con_pullup):
    """Interpreta el nivel de DT medido con pull-down y con pull-up (sin clockear el HX711).

    Un cable sin conectar sigue al pull (0 y 1). Un HX711 listo mantiene 0 en ambos.
    Un HX711 que mantiene 1 en ambos esta apagado, sin alimentar o con SCK mal.
    """
    if nivel_con_pulldown == 0 and nivel_con_pullup == 1:
        return "DT flotante: el cable de DT no llega al HX711 o esta en otro pin"
    if nivel_con_pulldown == 1 and nivel_con_pullup == 1:
        return "DT forzado a 1: el HX711 esta apagado, sin alimentar o SCK mal conectado"
    if nivel_con_pulldown == 0 and nivel_con_pullup == 0:
        return "DT en 0: el HX711 responde"
    return "DT con niveles inconsistentes"


def probar_dt(dt):
    """Mide DT con pull-down y pull-up y deja el pin con pull-up. Devuelve el diagnostico.

    Antes espera 600 ms: un HX711 que acaba de recibir SCK en bajo tarda ~400 ms
    en dar su primer dato, y antes de eso DT esta en 1 aunque todo este bien.
    """
    import time
    from machine import Pin
    time.sleep_ms(600)
    dt.init(Pin.IN, Pin.PULL_DOWN)
    time.sleep_ms(5)
    con_pulldown = dt.value()
    dt.init(Pin.IN, Pin.PULL_UP)
    time.sleep_ms(5)
    con_pullup = dt.value()
    return diagnosticar_dt(con_pulldown, con_pullup)


class SondaAM2301:
    """AM2301 (DHT22) en dos pasos, como espera el control: convertir() y leer().

    convertir() hace la medicion (bloquea unos milisegundos); leer() entrega la
    temperatura medida. Si el sensor no responde, convertir() lanza OSError y el
    control no informa nada.
    """

    def __init__(self, dht_sensor):
        self._dht = dht_sensor

    def convertir(self):
        """Mide ahora (el AM2301 admite una medicion cada 2 s como minimo)."""
        self._dht.measure()

    def leer(self):
        """Temperatura en grados Celsius de la ultima medicion."""
        return self._dht.temperature()


def crear_hardware(cfg):
    """Devuelve (sensor_hx711, termometro_o_None). Sin AM2301 disponible no hay termometro."""
    validar_pines((cfg.PIN_ALIMENTACION_DT, cfg.PIN_ALIMENTACION_SCK, cfg.PIN_AM2301),
                  cfg.PINES_RESERVADOS_WIFI)

    from machine import Pin
    import hx711

    dt = Pin(cfg.PIN_ALIMENTACION_DT, Pin.IN, Pin.PULL_UP)   # sin sensor: nunca "listo"
    sck = Pin(cfg.PIN_ALIMENTACION_SCK, Pin.OUT, value=0)
    sensor = hx711.Hx711(dt, sck)
    try:
        print("Alimentacion: HX711 en DT=GP%d SCK=GP%d (%s)"
              % (cfg.PIN_ALIMENTACION_DT, cfg.PIN_ALIMENTACION_SCK,
                 getattr(hx711, "__file__", "?")))
        print("Alimentacion: " + probar_dt(dt))
    except Exception as error:
        print("Alimentacion: no se pudo diagnosticar DT (%s)" % type(error).__name__)

    termometro = None
    try:
        import dht
        termometro = SondaAM2301(dht.DHT22(Pin(cfg.PIN_AM2301)))
        termometro.convertir()      # prueba al arrancar: sin sensor responde OSError
    except Exception as error:
        termometro = None
        print("Alimentacion: AM2301 no disponible (%s); sin temperatura" % type(error).__name__)
    return sensor, termometro
