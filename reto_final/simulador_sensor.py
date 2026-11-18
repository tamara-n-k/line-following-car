import math
import random
import time

# ==========================================
# SIMULADOR DEL SENSOR EN LA TERMINAL
# ==========================================
# Simula una pista con curvas y muestra en la terminal qué "ve" cada uno de
# los 8 sensores (S1..S8), qué estado de la tabla del Reto 3 se elige y la
# velocidad de cada motor.
#
# - En el PC:    python3 simulador_sensor.py   (solo terminal, sin motores)
# - En el ESP32: Run en MicroPico              (además mueve los motores)
#
# La línea se mueve por las curvas de la pista y el carrito la corrige según
# la tabla. Si se pierde la línea, el carrito se para y, tras 2 s, se
# "vuelve a colocar" sobre la línea.

DT = 0.1           # Tiempo entre lecturas (s)
ANCHO_LINEA = 0.6  # Medio ancho de la línea, en "sensores" (toca 1 o 2 sensores)
GANANCIA = 0.04    # Cuánto corrige el giro (sensores por segundo por % de diferencia)

# Lecturas analógicas simuladas (como un QTR-8A con el ADC del ESP32, 0-4095)
# Cada sensor tiene una sensibilidad algo distinta, como en un sensor real:
BLANCO = [180, 240, 150, 210, 260, 190, 230, 170]           # Valor sobre blanco, S1..S8
NEGRO = [3650, 3900, 3500, 3800, 3950, 3600, 3750, 3550]   # Valor sobre negro, S1..S8
RUIDO = 100        # Ruido máximo (+/-) en cada lectura

# Calibración al encender
T_CALIBRACION = 5.0   # Segundos que dura la calibración

# ------------------------------------------
# Motores: solo si estamos en el ESP32
# ------------------------------------------
try:
    from machine import Pin, PWM

    in1 = Pin(23, Pin.OUT)
    in2 = Pin(22, Pin.OUT)
    in3 = Pin(21, Pin.OUT)
    in4 = Pin(19, Pin.OUT)
    pwm_ena = PWM(Pin(18), freq=1000)
    pwm_enb = PWM(Pin(5), freq=1000)

    def _motor(a, b, pwm, vel):
        a.value(1 if vel > 0 else 0)
        b.value(1 if vel < 0 else 0)
        pwm.duty(int(min(abs(vel), 100) / 100 * 1023))

    def mover(izquierdo, derecho):
        _motor(in1, in2, pwm_ena, izquierdo)
        _motor(in3, in4, pwm_enb, derecho)

    EN_ESP32 = True
except ImportError:
    def mover(izquierdo, derecho):
        pass   # En el PC no hay motores

    EN_ESP32 = False


def esperar(segundos):
    if hasattr(time, "sleep_ms"):
        time.sleep_ms(int(segundos * 1000))   # MicroPython
    else:
        time.sleep(segundos)                  # PC


# ------------------------------------------
# Reglas de decisión (tabla del Reto 3)
# ------------------------------------------
def decidir(activos):
    """activos: índices (0 = S1 ... 7 = S8) de los sensores en negro."""
    if not activos:
        return (0, 0, "Parada")
    elif 3 in activos or 4 in activos:
        return (60, 60, "Recto")
    elif 0 in activos:
        return (80, -40, "Derecha fuerte")
    elif 7 in activos:
        return (-40, 80, "Izquierda fuerte")
    elif 1 in activos:
        return (80, 20, "Derecha marcada")
    elif 6 in activos:
        return (20, 80, "Izquierda marcada")
    elif 2 in activos:
        return (70, 40, "Derecha suave")
    else:
        return (40, 70, "Izquierda suave")


# ------------------------------------------
# Sensor simulado
# ------------------------------------------
def leer_sensores(pos_linea):
    """
    pos_linea: posición de la línea bajo el sensor (0 = debajo de S1,
    7 = debajo de S8, 3.5 = justo en el centro).
    Devuelve 8 valores de 0 a 4095: alto = negro, bajo = blanco.
    Cuanto más cerca está un sensor de la línea, más alto es su valor, y en el
    borde de la línea (distancia = ANCHO_LINEA) el valor pasa por el punto
    medio entre blanco y negro de ese sensor.
    """
    w = ANCHO_LINEA / math.sqrt(math.log(2))   # Para que el borde quede en el punto medio
    lecturas = []
    for i in range(8):
        d = pos_linea - i
        valor = BLANCO[i] + (NEGRO[i] - BLANCO[i]) * math.exp(-(d / w) ** 2)
        valor += random.getrandbits(8) * 2 * RUIDO // 255 - RUIDO   # Ruido
        lecturas.append(max(0, min(4095, int(valor))))
    return lecturas


def curva(t):
    """Cuánto 'empuja' la pista a la línea hacia un lado (sensores/s)."""
    # Con estos valores aparecen todos los estados de la tabla, incluida la
    # "Parada" de vez en cuando (curvas demasiado cerradas).
    return 4.5 * math.sin(0.5 * t) + 2.0 * math.sin(1.7 * t)


def dibujar(lecturas, minimos, umbrales):
    """S1 ... S8 como cuadros: █ = negro, ▒ = gris (cerca del umbral), · = blanco."""
    simbolos = ""
    for i, v in enumerate(lecturas):
        if v > umbrales[i]:
            simbolos += "█"
        elif v > (minimos[i] + umbrales[i]) // 2:
            simbolos += "▒"
        else:
            simbolos += "·"
    return simbolos


# ------------------------------------------
# Calibración
# ------------------------------------------
def calibrar():
    """
    Simula pasar la cinta negra por debajo de los 8 sensores durante
    T_CALIBRACION segundos (de un extremo al otro y de vuelta).
    Guarda el mínimo y el máximo de cada sensor y devuelve el umbral de cada
    uno como el punto medio entre ambos.
    """
    print("Calibrando durante {:.0f} s: pasando la cinta por debajo de los 8 sensores...".format(
        T_CALIBRACION))
    mover(0, 0)   # Motores parados durante la calibración
    minimos = [4095] * 8
    maximos = [0] * 8
    pasos = int(T_CALIBRACION / DT)
    for k in range(pasos):
        # La cinta va de -1.5 (fuera, lado S1) a 8.5 (fuera, lado S8) y vuelve
        f = k / (pasos - 1)
        pos_cinta = -1.5 + 10.0 * (2 * f if f < 0.5 else 2 * (1 - f))
        for i, v in enumerate(leer_sensores(pos_cinta)):
            minimos[i] = min(minimos[i], v)
            maximos[i] = max(maximos[i], v)
        esperar(DT)

    umbrales = [(minimos[i] + maximos[i]) // 2 for i in range(8)]

    print("\nResultado de la calibración:")
    print("  sensor   mínimo  máximo  umbral")
    for i in range(8):
        print("  S{}       {:5d}   {:5d}   {:5d}".format(i + 1, minimos[i], maximos[i], umbrales[i]))
    print("  Umbrales entre {} y {}\n".format(min(umbrales), max(umbrales)))
    return minimos, umbrales


# ------------------------------------------
# Bucle principal
# ------------------------------------------
print("Simulador del sensor (Reto 3)", "- motores ACTIVOS" if EN_ESP32 else "- solo terminal")
print("Ctrl+C para terminar.\n")
minimos, umbrales = calibrar()

print("Lecturas 0-4095 (alto = negro). Umbral propio para cada sensor.\n")
print("  tiempo  S1....S8    S1   S2   S3   S4   S5   S6   S7   S8  estado              izq   der")

pos = 3.5          # Empezar con la línea en el centro
t = 0.0
tiempo_perdida = 0.0
contador = {}      # Cuántas veces aparece cada estado

try:
    while True:
        lecturas = leer_sensores(pos)
        activos = [i for i, v in enumerate(lecturas) if v > umbrales[i]]
        izq, der, estado = decidir(activos)
        mover(izq, der)
        contador[estado] = contador.get(estado, 0) + 1

        valores = " ".join("{:4d}".format(v) for v in lecturas)
        print("{:6.1f} s  {}  {}  {:<18}  {:4d}% {:4d}%".format(
            t, dibujar(lecturas, minimos, umbrales), valores, estado, izq, der))

        # Actualizar la posición de la línea:
        # - la pista la empuja hacia un lado (curvas)
        # - el giro del carrito la trae de vuelta (izq > der -> gira a la derecha)
        if estado == "Parada":
            tiempo_perdida += DT
            if tiempo_perdida >= 2.0:
                print("          >> Línea perdida: se vuelve a colocar el carrito sobre la línea")
                pos = 3.5
                tiempo_perdida = 0.0
        else:
            tiempo_perdida = 0.0
            pos += (curva(t) + GANANCIA * (izq - der)) * DT

        t += DT
        esperar(DT)

except KeyboardInterrupt:
    mover(0, 0)
    print("\nResumen (número de lecturas por estado):")
    for estado, n in contador.items():
        print("  {:<18} {}".format(estado, n))
