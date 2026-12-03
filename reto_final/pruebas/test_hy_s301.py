from machine import Pin, ADC
from time import sleep_ms

# ==========================================
# TEST SENSOR HY-S301 (8 canales)
# ==========================================
# Conexiones como en la PCB (schematic.jpeg):
#   VCC -> 3V3 del ESP32 para esta prueba (con 5 V las salidas pueden
#          pasar de 3.3 V, que es lo máximo que aguantan los pines)
#   GND -> GND
#   IR  -> sin conectar (si los LEDs IR no encienden, probar IR -> VCC)
#   D1..D8 -> GPIO 39, 34, 35, 32, 33, 25, 26, 27
#
# El HY-S301 solo hay que LEERLO (no se carga ningún condensador como en el
# QTR-8RC), así que los pines de solo entrada (34, 35, 36, 39) sirven.
#
# Las salidas dan tensiones intermedias (analógicas), así que se leen con el
# ADC. OJO: un pin configurado como ADC ya no se puede leer con Pin.value()
# (siempre da 0), por eso el 0/1 se calcula comparando con UMBRAL_MV.
#
# Pasa el sensor sobre blanco y sobre una línea negra y mira qué cambia.
# Ctrl+C para terminar.

pines = [39, 34, 35, 32, 33, 25, 26, 27]   # D1 ... D8
UMBRAL_MV = 1650                           # mitad de 3.3 V

adcs = []
for p in pines:
    a = ADC(Pin(p))
    a.atten(ADC.ATTN_11DB)   # rango 0 - ~3.1 V
    adcs.append(a)

print("TEST HY-S301  (D1 = GPIO39 ... D8 = GPIO27), umbral {} mV".format(UMBRAL_MV))
print("     " + "".join("{:>7}".format("D{}".format(i + 1)) for i in range(8)))
try:
    while True:
        mv = [a.read_uv() // 1000 for a in adcs]
        barra = "".join("#" if v > UMBRAL_MV else "." for v in mv)
        print("mV   " + "".join("{:7d}".format(v) for v in mv) + "   " + barra)
        sleep_ms(300)
except KeyboardInterrupt:
    print("Fin.")
