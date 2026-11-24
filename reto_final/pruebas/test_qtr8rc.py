from machine import Pin
from time import sleep_ms, sleep_us, ticks_us, ticks_diff

# ==========================================
# PRUEBA DEL SENSOR QTR-8RC (digital, por tiempo de descarga)
# ==========================================
# Conexiones (puente "3.3V BYPASS" SIN soldar -> alimentar con 5 V):
#   VCC -> 5V / VIN del ESP32 (con USB o fuente de 5 V)
#   GND -> GND del ESP32
#   LEDON (IR) -> SIN CONECTAR (pull-up en la placa: LEDs IR siempre encendidos).
#                 No conectarlo al ESP32: con 5 V el pull-up pondría 5 V en el pin.
#   1..8 -> pines de la lista de abajo
# Las salidas 1..8 no van a VCC: el ESP32 carga el condensador a 3.3 V,
# así que es seguro aunque el sensor esté alimentado con 5 V.
# IMPORTANTE: GPIO34 y GPIO35 NO sirven aquí (son solo entrada).
# El QTR-8RC necesita pines que puedan ser salida y entrada.

pines_rc = [13, 4, 32, 33, 25, 26, 27, 14]   # sensor 1 ... sensor 8
sensores = [Pin(p, Pin.IN) for p in pines_rc]
TIMEOUT = 10000   # µs; si tarda más, se cuenta como "muy negro"


def leer_qtr():
    """
    Devuelve el tiempo de descarga de cada sensor en µs.
    Tiempo corto = blanco (mucha reflexión), tiempo largo = negro.
    """
    for s in sensores:
        s.init(mode=Pin.OUT, value=1)   # Cargar el condensador
    sleep_us(10)
    for s in sensores:
        s.init(mode=Pin.IN)             # Soltar la línea (sin pull-up)
    t0 = ticks_us()
    tiempos = [TIMEOUT] * 8
    pendientes = 8
    while pendientes:
        t = ticks_diff(ticks_us(), t0)
        if t >= TIMEOUT:
            break
        for i, s in enumerate(sensores):
            if tiempos[i] == TIMEOUT and s.value() == 0:
                tiempos[i] = t
                pendientes -= 1
    return tiempos


def barra(valor, ancho=10):
    """Barra simple: más llena = más oscuro (tiempo más largo)."""
    lleno = valor * ancho // TIMEOUT
    return "#" * lleno + "." * (ancho - lleno)


mins = [TIMEOUT] * 8
maxs = [0] * 8

print("Prueba QTR-8RC: mueve el sensor sobre blanco y sobre la línea negra.")
print("Tiempo corto = blanco, tiempo largo = negro (máx. {} µs).".format(TIMEOUT))
print("Ctrl+C para terminar.\n")

try:
    while True:
        lecturas = leer_qtr()

        for i, t in enumerate(lecturas):
            mins[i] = min(mins[i], t)
            maxs[i] = max(maxs[i], t)

        print(" ".join("{}:{:4d} {}".format(i + 1, t, barra(t))
                       for i, t in enumerate(lecturas)))
        sleep_ms(200)

except KeyboardInterrupt:
    print("\nResumen por sensor:")
    for i in range(8):
        umbral = (mins[i] + maxs[i]) // 2
        if maxs[i] - mins[i] > 500:
            estado = "OK"
        elif mins[i] == TIMEOUT:
            estado = "REVISAR (siempre al máximo: ¿LEDs apagados o sensor alto?)"
        elif maxs[i] < 100:
            estado = "REVISAR (siempre muy rápido: ¿pin en corto a GND?)"
        else:
            estado = "REVISAR (poca diferencia)"
        print("Sensor {} (GPIO{}): min={:4d} max={:4d} umbral={:4d}  {}".format(
            i + 1, pines_rc[i], mins[i], maxs[i], umbral, estado))
