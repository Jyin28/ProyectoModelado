
# ==========================================
# SETUP - JUEGO INTERACTIVO
# Raspberry Pi Pico 2 W
# ==========================================

from machine import Pin

# ==========================================
# CONFIGURACION DE PINES
# ==========================================

# ------------------------------------------
# BOTONES
# ------------------------------------------

KEY1 = Pin(10, Pin.IN, Pin.PULL_UP)
KEY2 = Pin(11, Pin.IN, Pin.PULL_UP)
KEY3 = Pin(12, Pin.IN, Pin.PULL_UP)
KEY4 = Pin(13, Pin.IN, Pin.PULL_UP)
KEY5 = Pin(14, Pin.IN, Pin.PULL_UP)


# ------------------------------------------
# LEDS
# ------------------------------------------

LED2 = Pin(16, Pin.OUT)
LED3 = Pin(17, Pin.OUT)
LED4 = Pin(18, Pin.OUT)
LED5 = Pin(19, Pin.OUT)
LED6 = Pin(20, Pin.OUT)

# Inicializar todos los LED apagados
LED2.off()
LED3.off()
LED4.off()
LED5.off()
LED6.off()


# ------------------------------------------
# BUZZER
# ------------------------------------------

BUZZER = Pin(21, Pin.OUT)

# Inicializar buzzer apagado
BUZZER.off()


# ==========================================
# SWITCH DE RESET
# ==========================================
# Conectado físicamente entre:
# Pin 30 (RUN) y pin 28 (GND).
#
# No requiere configuracion por software.
# Funciona directamente como RESET de la Pico.


print("Configuracion de pines completada")

