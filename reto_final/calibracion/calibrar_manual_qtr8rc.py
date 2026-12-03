from machine import Pin
from time import sleep_ms, sleep_us, ticks_us, ticks_ms, ticks_diff

# ==========================================
# QTR-8RC: CALIBRACIÓN MANUAL (primero blanco, luego negro)
# ==========================================
# Mismas conexiones que test_qtr8rc.py:
#   VCC -> 5V / VIN, GND -> GND, LEDON (IR) -> sin conectar
#   Sensores 1..8 -> GPIO 13, 4, 32, 33, 25, 26, 27, 14
#
# Uso (sensor a mano, sin chasis):
#   1. Cuando lo pida, pon el sensor QUIETO sobre papel BLANCO (~3 mm).
#   2. Cuando lo pida, ponlo QUIETO sobre una superficie NEGRA que cubra
#      los 8 sensores (≥ 8-9 cm de ancho: varias tiras de cinta juntas,
#      cartulina negra o un rectángulo negro impreso).
#   3. El programa muestra el resultado, las líneas para copiar en
#      carrito.py y después las lecturas calibradas en vivo.
#
# Se usa la MEDIANA de muchas lecturas: si la mano tiembla y algunas
# lecturas salen mal, no estropean la calibración.

pines_rc = [39, 34, 35, 32, 33, 25, 26, 27]   # sensor 1 ... sensor 8
sensores = [Pin(p, Pin.IN) for p in pines_rc]
N = len(sensores)
TIMEOUT = 3000           # µs; igual que en carrito.py
TIEMPO_PREPARAR = 5      # s para colocar el sensor antes de cada medida
TIEMPO_MEDIR = 3         # s de medida en cada fase
DIFERENCIA_MINIMA = 300  # µs entre blanco y negro para dar el sensor por bueno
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


def cuenta_atras(mensaje, segundos):
    """
    Cuenta atrás mostrando las lecturas en vivo, para poder colocar bien
    el sensor ANTES de medir (en blanco todos ≈ 65-90, en negro todos 3000).
    """
    print("\n" + mensaje)
    print("Ajusta la posición hasta que los 8 valores sean parecidos.")
    for s in range(segundos, 0, -1):
        for _ in range(4):
            lecturas = leer_qtr()
            print("  {}...  ".format(s) + " ".join(
                "{}:{:4d}".format(i + 1, t) for i, t in enumerate(lecturas)))
            sleep_ms(250)


def medir(nombre):
    """
    Lee los sensores durante TIEMPO_MEDIR segundos y devuelve la mediana
    de cada uno. Muestra también min/max y cuántas lecturas llegaron al
    TIMEOUT (en blanco eso indica que el sensor se levantó o se inclinó).
    """
    print("Midiendo {} durante {} s... ¡no muevas el sensor!".format(nombre, TIEMPO_MEDIR))
    muestras = [[] for _ in range(N)]
    inicio = ticks_ms()
    while ticks_diff(ticks_ms(), inicio) < TIEMPO_MEDIR * 1000:
        for i, t in enumerate(leer_qtr()):
            muestras[i].append(t)
        sleep_ms(5)

    medianas = []
    print("Resultado {} ({} lecturas por sensor):".format(nombre, len(muestras[0])))
    for i in range(N):
        m = sorted(muestras[i])
        mediana = m[len(m) // 2]
        medianas.append(mediana)
        al_maximo = m.count(TIMEOUT) * 100 // len(m)
        print("  Sensor {} (GPIO{}): min={:5d} mediana={:5d} max={:5d}  al máximo: {:3d}%".format(
            i + 1, pines_rc[i], m[0], mediana, m[-1], al_maximo))
    return medianas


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
    """0 = línea bajo el sensor 1, 7000 = bajo el sensor 8, 3500 = centrada."""
    global ultima_posicion
    suma = 0
    peso = 0
    for i, v in enumerate(valores):
        if v > UMBRAL_LINEA:
            suma += v * i * 1000
            peso += v
    if peso == 0:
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
print("CALIBRACIÓN MANUAL QTR-8RC")
print("Mantén siempre la misma altura (~3 mm) y el sensor recto.")

cuenta_atras("1) Pon el sensor QUIETO sobre BLANCO.", TIEMPO_PREPARAR)
cal_min = medir("BLANCO")

cuenta_atras("2) Pon el sensor QUIETO sobre NEGRO (que cubra los 8 sensores).", TIEMPO_PREPARAR)
cal_max = medir("NEGRO")

print("\n===== RESUMEN =====")
todos_ok = True
for i in range(N):
    diferencia = cal_max[i] - cal_min[i]
    if diferencia >= DIFERENCIA_MINIMA:
        estado = "OK"
    elif cal_min[i] >= TIMEOUT:
        estado = "REVISAR: no vio blanco (¿sensor levantado o inclinado?)"
        todos_ok = False
    elif cal_max[i] < TIMEOUT // 2:
        estado = "REVISAR: no vio negro (¿la zona negra cubre este sensor?)"
        todos_ok = False
    else:
        estado = "REVISAR: poca diferencia"
        todos_ok = False
    print("Sensor {} (GPIO{}): blanco={:5d} negro={:5d}  {}".format(
        i + 1, pines_rc[i], cal_min[i], cal_max[i], estado))

if todos_ok:
    print("\nTodos los sensores OK. Copia esto en carrito.py:")
else:
    print("\nHay sensores a revisar: repite la calibración antes de copiar los valores.")
print("cal_min = {}".format(cal_min))
print("cal_max = {}".format(cal_max))

print("\nLecturas calibradas (0 = blanco, 1000 = negro).")
print("Pásalo sobre una línea negra fina: pos ≈ 3500 con la línea centrada.")
print("Ctrl+C para terminar.\n")
sleep_ms(2000)

try:
    while True:
        valores = leer_calibrado()
        pos = posicion_linea(valores)
        print(" ".join("{:4d}".format(v) for v in valores),
              "  pos={:4d} {}".format(pos, barra_posicion(pos)))
        sleep_ms(150)
except KeyboardInterrupt:
    print("\nFin.")
