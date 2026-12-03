"""config.py - Valores que puedes cambiar sin tocar el resto del codigo.

Los pines son PROVISIONALES: confirmalos con el equipo de circuitos.
No uses GP23, GP24, GP25 ni GP29 (los usa el chip WiFi de la Pico W).
"""

# Identificador de la placa fisica. El modulo ambiental usa AMBIENTE_DEVICE_ID.
DEVICE_ID = "pico-figuras-colchon-01"

# Modulo al que esta conectada la Pico AHORA. Hay una sola Pico y se pasa de un
# modulo a otro: edita este valor, copia config.py a la Pico y reinicia.
#   "cuna"    AM2301, PIR, lampara y audio
#   "colchon" HX711, celda de carga, buzzer y boton
#   "figuras" los seis LED
#   "habitacion" sensor de puerta (reed) y PIR del cuarto
#   "juego"   cinco botones con luz y un buzzer (funciona sin red)
#   "alimentacion" balanza (HX711) y temperatura del biberon con el AM2301 de la cuna (PIN_AM2301)
# Solo se inicializa lo del modulo elegido (ver modulo.py).
# Los pines solo deben ser unicos DENTRO de cada modulo: la Pico atiende uno por vez.
MODULO = "habitacion"

# ---- Pines (numero de GPIO) ----
PIN_AM2301 = 2      # sensor de temperatura y humedad
PIN_PIR = 3         # sensor de movimiento
PIN_LAMPARA = 13    # compuerta del MOSFET (LED blanco)
PINES_LEDS = (6, 7, 8, 9, 10, 11)       # los seis LED de las figuras (cableado del codigo funcional)

# ---- Movimiento (PIR) ----
# True = el PIR esta cableado y secrets.py tiene MOVIMIENTO_DEVICE_ID y
# MOVIMIENTO_TOKEN. Con ordenes remotas, el monitoreo arranca APAGADO y solo lo
# enciende una orden motion_set confirmada (la Pico informa monitoreo=false al
# conectarse); con False, motion_set responde movimiento_no_habilitado.
MONITOREO_MOVIMIENTO_HABILITADO = True
# El HC-SR501 tarda en estabilizarse tras encender: 60 s sin informar y despues
# 2 s seguidos en reposo (common/sensors/pir.py, como en el codigo funcional).
PIR_ESTABILIZACION_S = 60
PIR_REPOSO_S = 2

# ---- Lampara y figuras ----
LAMPARA_FRECUENCIA_HZ = 1000
SECUENCIAS_LED = ("chase", "alternate", "blink_all")
LED_INTERVALO_MINIMO_S = 2   # menos que esto da destellos bruscos
LED_RAMPA_MS = 400           # duracion de cada transicion de brillo (sin destellos bruscos)
LED_PWM_HZ = 1000
FIGURAS_PAUSA_CICLO_MS = 20  # pausa del ciclo con las figuras: con 100 ms la rampa de 400 ms se ve a saltos

# ---- Demo (simula comandos de la web) ----
MODO_DEMO = True
DEMO_CADA_S = 6              # segundos entre una orden y la siguiente

# ---- Colchon (modulo "colchon": colchon/peso.py, colchon/monitoreo.py, colchon/setup_colchon.py) ----
# Los pines (HX711 GP13/GP12, boton GP19, buzzer GP18) estan en colchon/setup_colchon.py.
# Eventos y ordenes viajan por common/communication/nube.py (INGESTA_URL, DEVICE_TOKEN y las
# demas claves en secrets.py) al dispositivo DEVICE_ID, que es el que muestra la web.
ALARMA_S = 60                    # duracion del sonido (configurable por orden)
REFERENCIA_MINIMA_G = 50         # menos que esto no se acepta como referencia
MUESTRAS_REFERENCIA = 5          # lecturas que se promedian al capturar referencia
REFERENCIA_VARIACION_MAX_PCT = 5 # si las lecturas varian mas, se rechaza (inestable)
FALLOS_LECTURA_MAX = 5           # lecturas seguidas sin respuesta -> detener monitoreo
PESO_REFERENCIA_G = 200
TOLERANCIA_PESO_PCT = 10
# El factor de calibracion se guarda en la Pico para que sobreviva al cambio de
# modulo. La tara NO se guarda: depende del montaje y se toma cada vez.
ARCHIVO_CALIBRACION = "calibracion.json"

# True: si se cae el WiFi/Internet, el monitoreo del colchon se detiene (requisito).
# Ponlo en False solo para probar en el banco sin red.
EXIGIR_CONEXION = True
HTTP_TIMEOUT_S = 3           # espera maxima por cada envio HTTPS del colchon
HTTP_TIMEOUT_ALARMA_S = 1    # con la alarma sonando la red espera menos: el boton y 'detener' no deben quedar bloqueados
COLA_MAX = 20                # eventos pendientes de enviar (los mas viejos se descartan)
ENVIOS_FALLIDOS_MAX = 3      # envios seguidos fallidos = sin Internet
REINTENTO_ENVIO_S = 5        # espera tras un envio fallido
REINTENTO_HX711_S = 5        # si el HX711 no responde, reintentar cada 5 s

# ---- Audio local MAX98357A (HABILITADO, SIN PROBAR EN HARDWARE) ----
# Con False, audio_play/audio_stop responden audio_no_habilitado. No toca ningun
# pin hasta que se reproduce algo; si el I2S no arranca, el audio queda apagado y
# el resto del modulo sigue.
# Pines del cableado del codigo funcional (I2S0: BCLK GP18, WS GP19, DIN GP20); en
# la RP2 WS debe ser el GPIO siguiente a BCLK. Sin revision electrica del equipo.
AUDIO_HABILITADO = True
PIN_I2S_BCLK = 18
PIN_I2S_WS = 19              # obligatoriamente BCLK + 1
PIN_I2S_DIN = 20
AUDIO_ID_I2S = 0
AUDIO_TASA_HZ = 16000        # PCM 16 bits, mono
AUDIO_FRECUENCIA_HZ = 500    # tono suave sintetizado en memoria
AUDIO_VOLUMEN_PCT = 30       # % de la amplitud digital maxima (VOLUMEN = 0.3 del codigo funcional)
AUDIO_VOLUMEN_MAX_PCT = 30   # tope; valores mayores se recortan
AUDIO_DURACION_S = 5         # duracion del "tono_suave"
AUDIO_DURACION_MAX_S = 30    # tope de duracion
# Catalogo de sonidos que la app puede pedir con audio_play (nombre -> origen):
#   None        = tono sintetizado en memoria (frecuencia AUDIO_FRECUENCIA_HZ)
#   "ruta.wav"  = WAV PCM 16 bits, mono, 16 kHz, copiado a la Pico
# Para agregar una cancion: copia el WAV a la Pico, agrega su nombre aqui (solo
# a-z, 0-9 y _, hasta 40 caracteres) y agregalo tambien a CATALOGO_AUDIO en
# src/frontend/src/models/ordenes.ts. No hay carga de archivos desde la app (DEC-08).
AUDIO_CATALOGO = {
    "tono_suave": None,
    "prueba": "prueba.wav",
}

# ---- Voz del cuidador (HABILITADA, SIN PROBAR EN HARDWARE) ----
# Reutiliza la salida I2S del audio: con VOZ_HABILITADA tambien debe estar
# AUDIO_HABILITADO (si no, la voz no se crea y no avisa). Contrato:
# src/shared/contracts/voz.md.
VOZ_HABILITADA = True
VOZ_TASA_ENTRADA_HZ = 8000   # PCM 16 bits, mono, que envia la web
VOZ_BUFER_FRAGMENTOS = 4     # fragmentos en espera; al llenarse se descarta el mas antiguo
VOZ_SIN_DATOS_MS = 2000      # sin fragmentos tanto tiempo, la sesion se cierra

# ---- Habitacion (HABILITADA, SIN PROBAR EN HARDWARE) ----
# Pines del montaje real. Sin alarma local: el evento solo avisa por Telegram
# (CA-17.3). No distingue entrada de salida. La foto la toma la PC con la camara
# del telefono (src/backend/Integrations/Camara/puente_camara.py).
# Prueba de cableado sin red: habitacion/prueba_habitacion.py.
HABITACION_HABILITADO = True
PIN_PUERTA = 15              # HW-483 (reed con resistencia de 10k a VCC): VCC a 3V3, nunca a VBUS
PIN_PIR_HABITACION = 14      # el mismo PIR (HC-SR501) de la cuna
PUERTA_ABIERTA_ES_ALTO = True   # iman cerca (puerta cerrada) = 0; iman lejos (abierta) = 1
HABITACION_ANTIRREBOTE_MS = 100  # el sensor debe estar estable este tiempo
HABITACION_PAUSA_CICLO_MS = 20   # pausa del ciclo con la habitacion habilitada
# El HC-SR501 da pulsos falsos al encender: no se informa movimiento hasta que
# pasen estos segundos y despues se lo vea en reposo (igual que el PIR de la cuna).
HABITACION_PIR_ESTABILIZACION_S = 60
HABITACION_PIR_REPOSO_S = 2

# ---- Juego de cinco botones (APAGADO POR DEFECTO; PROBADO EN LA PICO 2026-12-02) ----
# Funciona solo en la Pico, sin WiFi ni Supabase. Pines del setup real del juego:
# botones a GND con pull-up, un LED por boton. Falta la revision electrica del equipo.
JUEGO_HABILITADO = False
PINES_JUEGO_BOTONES = (10, 11, 12, 13, 14)   # KEY1 a KEY5, a GND con pull-up (setup real del juego)
PINES_JUEGO_LEDS = (20, 19, 18, 17, 16)       # LED1 a LED5: boton 1 (GP10) -> LED GP20 ... boton 5 (GP14) -> LED GP16
PIN_JUEGO_BUZZER = 21                         # salida directa (Pin.OUT), encendido/apagado
# El switch de reset va entre RUN (pin 30) y GND (pin 28): reinicia la Pico, sin codigo.
JUEGO_BOTON_ACTIVO_BAJO = True            # pulsado = 0 (boton a GND con pull-up)
JUEGO_ANTIRREBOTE_MS = 30                 # el boton debe estar estable este tiempo
JUEGO_RECOMPENSA_MS = 400                 # duracion de la recompensa
JUEGO_INICIA_ENCENDIDO = True             # al darle corriente, el juego empieza
# Apagar y volver a encender sin otro boton: mantener pulsados estos dos botones
# (indices 0 a 4) a la vez. PROPUESTA: el diseno comercial puede usar un interruptor.
JUEGO_COMBO_ONOFF = (0, 4)
JUEGO_COMBO_MS = 2000
JUEGO_PAUSA_CICLO_MS = 10                 # pausa del ciclo con el juego habilitado

# ---- Alimentacion (HARDWARE APAGADO POR DEFECTO, SIN PROBAR EN HARDWARE) ----
# La web conduce la toma; la Pico pesa cuando se lo ordenan (feeding_weigh) y
# envia los gramos como evento. No calienta, no enfria ni suministra alimento
# (CA-23.4). Pines PROPUESTOS (docs/Sprint4/diseno-fisico.md 3.6). El boton fisico
# de inicio no se implementa: el inicio se registra desde la web.
ALIMENTACION_HABILITADO = True   # solo actua con MODULO = "alimentacion"
PIN_ALIMENTACION_DT = 17         # datos del HX711 (propuesta)
PIN_ALIMENTACION_SCK = 16        # reloj del HX711 (propuesta)
# La temperatura la mide el MISMO AM2301 de la cuna, en PIN_AM2301 (GP2): se pasa de un modulo a otro.
ARCHIVO_CALIBRACION_ALIMENTACION = "calibracion_alimentacion.json"   # factor propio, no el del colchon
ALIMENTACION_MUESTRAS_PESO = 10          # lecturas promediadas en cada pesaje
# El vaso y el tornillo (10 g) quedan SIEMPRE sobre la celda de 1 kg. La tara del
# arranque los incluye, asi que los pesajes son netos: solo lo que se pone en el vaso.
ALIMENTACION_PESO_FIJO_G = 10.0
ALIMENTACION_PESO_MIN_G = 2.0            # el peso inicial y el final deben superar esto (hay recipiente)
ALIMENTACION_PESO_MAX_G = 1000.0 - ALIMENTACION_PESO_FIJO_G   # lo que queda del rango de la celda
ALIMENTACION_CAPTURA_TIMEOUT_MS = 10000  # tope para completar un pesaje
ALIMENTACION_CALIBRACION_DELTA_MIN = 100 # cuentas minimas de diferencia al calibrar
ALIMENTACION_TARA_AL_INICIAR = True      # cero con el vaso puesto (y vacio) al encender
ALIMENTACION_REINTENTO_TARA_MS = 5000    # si la tara del arranque falla, se reintenta (como el colchon)
# Factor NOMINAL (cuentas/gramo) cuando no hay factor guardado, como el provisional del
# colchon. Como el vaso no se despega, la celda nunca queda vacia y los 10 g no sirven
# para calibrar. Teorico para una celda de 1 kg de 1 mV/V con el HX711 a ganancia 128:
# 0,001 V/V x 128 / 0,5 x 2**23 / 1000 g = 2147,5. El error puede ser de +-10-20 % segun
# la celda: los gramos son APROXIMADOS. Con None vuelve a la calibracion automatica con pesa.
ALIMENTACION_FACTOR_NOMINAL = 2147.5
# Calibracion automatica: solo si al encender no hay factor guardado NI nominal. Toma la
# tara y despues espera la pesa; al mantenerse estable calcula el factor y lo guarda.
ALIMENTACION_CALIBRACION_AUTO = True
ALIMENTACION_PESA_CALIBRACION_G = 200.0  # masa de la pesa de referencia (verificada)
ALIMENTACION_AUTO_LECTURAS_ESTABLES = 3  # lecturas seguidas sin moverse para dar la pesa por puesta
ALIMENTACION_AUTO_TOLERANCIA = 0.02      # variacion maxima entre lecturas (2 % de la carga)
ALIMENTACION_INTERVALO_TEMP_S = 30       # una lectura de temperatura cada tanto
ALIMENTACION_CONVERSION_TEMP_MS = 0      # el AM2301 mide al pedirlo (convertir) y no necesita espera
ALIMENTACION_PAUSA_CICLO_MS = 20         # pausa del ciclo con la alimentacion habilitada

# GPIO que usa el chip WiFi de la Pico W: no asignar a nada.
PINES_RESERVADOS_WIFI = (23, 24, 25, 29)

# ---- Tiempos ----
WIFI_TIMEOUT_S = 20          # cuanto esperar al conectar el WiFi
INTERVALO_AMBIENTE_S = 2     # cada cuanto leer temperatura y humedad (2 s = minimo del AM2301)
REVISAR_WIFI_CADA_S = 5      # cada cuanto comprobar que sigue el WiFi
PAUSA_CICLO_MS = 100         # pausa entre vueltas del ciclo principal
