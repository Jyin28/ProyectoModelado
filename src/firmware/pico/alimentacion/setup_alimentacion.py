"""setup_alimentacion.py - Crea el hardware de la alimentacion a partir de config.py.

Los pines salen SOLO de config.py (propuesta pendiente de cableado). No toca
ningun pin al importarse: crear_hardware() se llama solo si ALIMENTACION_HABILITADO
es True. Sin actuadores: solo se leen la celda de carga y el sensor de temperatura.

La temperatura la mide un DS18B20 (1-Wire) en PIN_DS18B20, con los modulos
onewire y ds18x20 que trae MicroPython. La placa del sensor ya incluye la
resistencia de pull-up de DATA a VCC: VCC va a 3V3, nunca a VBUS (5 V), para que
DATA no supere los 3,3 V que admite la Pico. La cuna sigue con su AM2301.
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


class SondaDS18B20:
    """Un DS18B20 con conversion en dos pasos para no bloquear el ciclo.

    convertir() inicia la conversion (a 12 bits tarda ~750 ms); el control espera
    ALIMENTACION_CONVERSION_TEMP_MS y despues leer() entrega la temperatura. Si el
    sensor no responde, el bus 1-Wire lanza OSError y no se informa nada.
    """

    def __init__(self, ds, rom):
        self._ds = ds
        self._rom = rom

    def convertir(self):
        """Inicia la conversion (se lee despues)."""
        self._ds.convert_temp()

    def leer(self):
        """Temperatura en grados Celsius de la ultima conversion."""
        return self._ds.read_temp(self._rom)


def crear_hardware(cfg):
    """Devuelve (sensor_hx711, termometro_o_None). Sin DS18B20 encontrado no hay termometro."""
    validar_pines((cfg.PIN_ALIMENTACION_DT, cfg.PIN_ALIMENTACION_SCK, cfg.PIN_DS18B20),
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
        import ds18x20
        import onewire
        ds = ds18x20.DS18X20(onewire.OneWire(Pin(cfg.PIN_DS18B20)))
        roms = ds.scan()
        if roms:
            termometro = SondaDS18B20(ds, roms[0])
            print("Alimentacion: DS18B20 encontrado en GP%d" % cfg.PIN_DS18B20)
        else:
            print("Alimentacion: no se encontro el DS18B20 en GP%d (revisa VCC, GND y DATA);"
                  " sin temperatura" % cfg.PIN_DS18B20)
    except Exception as error:
        termometro = None
        print("Alimentacion: DS18B20 no disponible (%s); sin temperatura" % type(error).__name__)
    return sensor, termometro
