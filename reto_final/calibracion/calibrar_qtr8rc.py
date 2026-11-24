from machine import Pin
from time import sleep_ms, sleep_us, ticks_us, ticks_ms, ticks_diff

# ==========================================
# QTR-8RC: CALIBRACIÓN + POSICIÓN DE LA LÍNEA
# ==========================================
# Mismas conexiones que test_qtr8rc.py:
#   VCC -> 5V / VIN, GND -> GND, LEDON (IR) -> sin conectar
#   Sensores 1..8 -> GPIO 13, 4, 32, 33, 25, 26, 27, 14
#
# Uso:
#   1. Al arrancar hay 10 s de calibración: mueve el sensor (a ~3 mm de
#      altura) de lado a lado sobre la línea, para que TODOS los sensores
#      vean blanco y negro varias veces.
#   2. Después muestra cada sensor normalizado 0..1000
#      (0 = blanco, 1000 = negro) y la posición de la línea 0..7000
#      (3500 = línea centrada bajo el sensor).

pines_rc = [13, 4, 32, 33, 25, 26, 27, 14]   # sensor 1 ... sensor 8
sensores = [Pin(p, Pin.IN) for p in pines_rc]
N = len(sensores)
TIMEOUT = 3000           # µs; tiempo máximo de medida ("muy negro").
                         # Blanco ≈ 80 µs, así que 3000 sobra para distinguir negro.
TIEMPO_CALIBRACION = 10  # s
UMBRAL_LINEA = 200       # valor normalizado mínimo para contar como "ve línea"


def leer_qtr():
    """Tiempo de descarga de cada sensor en µs (corto = blanco, largo = negro)."""
    for s in sensores:
        s.init(mode=Pin.OUT, value=1)   # Cargar el condensador
    sleep_us(10)
    for s in sensores:
        s.init(mode=Pin.IN)             # Soltar la línea
    t0 = ticks_us()
    tiempos = [TIMEOUT] * N
    pendientes = N
    while pendientes:
        t = ticks_diff(ticks_us(), t0)
        if t >= TIMEOUT:
            break
        for i, s in enumerate(sensores):
            if tiempos[i] == TIMEOUT and s.value() == 0:
                tiempos[i] = t
                pendientes -= 1
    return tiempos


# ---------- Calibración ----------
cal_min = [TIMEOUT] * N   # lectura de "blanco" de cada sensor
cal_max = [0] * N         # lectura de "negro" de cada sensor


def calibrar_paso(repeticiones=5):
    """
    Lee varias veces y actualiza min/max. Igual que la librería de Pololu:
    el máximo se actualiza con el MÍNIMO de las lecturas y viceversa,
    así un pico aislado (ruido) no estropea la calibración.
    """
    lecturas = [leer_qtr() for _ in range(repeticiones)]
    for i in range(N):
        valores = [l[i] for l in lecturas]
        if min(valores) > cal_max[i]:
            cal_max[i] = min(valores)
        if max(valores) < cal_min[i]:
            cal_min[i] = max(valores)


def leer_calibrado():
    """Cada sensor escalado a 0 (blanco) ... 1000 (negro)."""
    crudo = leer_qtr()
    valores = []
    for i in range(N):
        rango = cal_max[i] - cal_min[i]
        if rango <= 0:
            valores.append(0)
            continue
        v = (crudo[i] - cal_min[i]) * 1000 // rango
        valores.append(max(0, min(1000, v)))
    return valores


ultima_posicion = (N - 1) * 1000 // 2


def posicion_linea(valores):
    """
    Media ponderada de los sensores que ven la línea:
    0 = línea bajo el sensor 1, 7000 = bajo el sensor 8, 3500 = centrada.
    Si no se ve la línea, devuelve el extremo por el que se perdió.
    """
    global ultima_posicion
    suma = 0
    peso = 0
    for i, v in enumerate(valores):
        if v > UMBRAL_LINEA:
            suma += v * i * 1000
            peso += v
    if peso == 0:
        # Línea perdida: quedarse en el lado donde se vio por última vez
        if ultima_posicion < (N - 1) * 1000 // 2:
            return 0
        return (N - 1) * 1000
    ultima_posicion = suma // peso
    return ultima_posicion


def barra_posicion(pos, ancho=29):
    """Dibuja dónde está la línea: |-----^-----|"""
    k = pos * (ancho - 1) // ((N - 1) * 1000)
    return "|" + "-" * k + "^" + "-" * (ancho - 1 - k) + "|"


# ---------- Programa ----------
print("CALIBRACIÓN: mueve el sensor de lado a lado sobre la línea durante {} s...".format(
    TIEMPO_CALIBRACION))
print("¡No lo levantes del papel! Mantén siempre la misma altura (~3 mm).")
sleep_ms(1000)
inicio = ticks_ms()
while ticks_diff(ticks_ms(), inicio) < TIEMPO_CALIBRACION * 1000:
    calibrar_paso()

print("\nResultado de la calibración (µs):")
for i in range(N):
    diferencia = cal_max[i] - cal_min[i]
    estado = "OK" if diferencia > 300 else "POCA DIFERENCIA: ¿pasó este sensor sobre la línea?"
    print("Sensor {} (GPIO{}): blanco={:5d} negro={:5d}  {}".format(
        i + 1, pines_rc[i], cal_min[i], cal_max[i], estado))
print("\nLecturas calibradas (0 = blanco, 1000 = negro). Ctrl+C para terminar.\n")
sleep_ms(1500)

try:
    while True:
        valores = leer_calibrado()
        pos = posicion_linea(valores)
        print(" ".join("{:4d}".format(v) for v in valores),
              "  pos={:4d} {}".format(pos, barra_posicion(pos)))
        sleep_ms(100)
except KeyboardInterrupt:
    print("\nFin.")
