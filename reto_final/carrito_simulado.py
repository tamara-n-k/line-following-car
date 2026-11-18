from machine import Pin, PWM
from time import sleep_ms, ticks_ms, ticks_diff

# ==========================================
# CARRITO CON SENSOR SIMULADO
# ==========================================
# Igual que carrito.py, pero en lugar de leer el sensor real se usa un
# "sensor falso" que recorre una secuencia de situaciones (línea al centro,
# a la izquierda, a la derecha, línea perdida...).
# Así se puede comprobar que las ruedas reaccionan bien sin sensor.

# ==========================================
# 1. CONFIGURACIÓN DE PINES (Puente H)
# ==========================================
in1 = Pin(23, Pin.OUT)
in2 = Pin(22, Pin.OUT)
in3 = Pin(21, Pin.OUT)
in4 = Pin(19, Pin.OUT)

pwm_ena = PWM(Pin(18), freq=1000)
pwm_enb = PWM(Pin(5), freq=1000)

# Valor que significa "negro" (sobre la línea), igual que en carrito.py
LINEA = 1


# ==========================================
# 2. SENSOR FALSO
# ==========================================
# Cada paso: (lecturas de los 8 sensores S1..S8, duración en ms, descripción)
# 1 = negro (línea), 0 = blanco.
# Recorre todos los estados de la tabla del Reto 3, uno por uno.
SECUENCIA = [
    ([0, 0, 0, 1, 1, 0, 0, 0], 3000, "S4 y S5 -> Recto"),
    ([0, 0, 0, 1, 0, 0, 0, 0], 2000, "S4 -> Recto"),
    ([0, 0, 0, 0, 1, 0, 0, 0], 2000, "S5 -> Recto"),
    ([0, 0, 1, 0, 0, 0, 0, 0], 2000, "S3 -> Derecha suave"),
    ([0, 1, 0, 0, 0, 0, 0, 0], 2000, "S2 -> Derecha marcada"),
    ([1, 0, 0, 0, 0, 0, 0, 0], 2000, "S1 -> Derecha fuerte"),
    ([0, 0, 0, 1, 1, 0, 0, 0], 2000, "S4 y S5 -> Recto"),
    ([0, 0, 0, 0, 0, 1, 0, 0], 2000, "S6 -> Izquierda suave"),
    ([0, 0, 0, 0, 0, 0, 1, 0], 2000, "S7 -> Izquierda marcada"),
    ([0, 0, 0, 0, 0, 0, 0, 1], 2000, "S8 -> Izquierda fuerte"),
    ([0, 0, 0, 0, 0, 0, 0, 0], 3000, "Ninguno -> Parada"),
]

paso_actual = 0
inicio_paso = ticks_ms()


def leer_sensores():
    """
    Sensor falso: devuelve lo mismo que devolvería el sensor real
    (lista de 8 valores 0/1), según el paso actual de la secuencia.
    """
    global paso_actual, inicio_paso
    lecturas, duracion, _ = SECUENCIA[paso_actual]
    if ticks_diff(ticks_ms(), inicio_paso) >= duracion:
        paso_actual = (paso_actual + 1) % len(SECUENCIA)   # Repetir al final
        inicio_paso = ticks_ms()
        print("\n>>", SECUENCIA[paso_actual][2])
        lecturas = SECUENCIA[paso_actual][0]
    return lecturas


# ==========================================
# 3. FUNCIÓN DE MOVIMIENTO CON PWM (ENABLE)
# ==========================================
def mover(izquierdo, derecho):
    """
    Recibe valores de -100 a 100 para cada rueda.
    - Positivo: avanzar a esa velocidad.
    - Negativo: retroceder a esa velocidad.
    - 0: detener.
    """
    # --- Motor Izquierdo ---
    if izquierdo > 0:
        in1.value(1)
        in2.value(0)
    elif izquierdo < 0:
        in1.value(0)
        in2.value(1)
    else:
        in1.value(0)
        in2.value(0)
    pwm_ena.duty(int(min(abs(izquierdo), 100) / 100 * 1023))

    # --- Motor Derecho ---
    if derecho > 0:
        in3.value(1)
        in4.value(0)
    elif derecho < 0:
        in3.value(0)
        in4.value(1)
    else:
        in3.value(0)
        in4.value(0)
    pwm_enb.duty(int(min(abs(derecho), 100) / 100 * 1023))


# ==========================================
# 4. REGLAS DE DECISIÓN (tabla del Reto 3)
# ==========================================
# | Sensor negro | Motor izq. | Motor der. | Movimiento        |
# |--------------|------------|------------|-------------------|
# | S1           |    80 %    |   -40 %    | Derecha fuerte    |
# | S2           |    80 %    |    20 %    | Derecha marcada   |
# | S3           |    70 %    |    40 %    | Derecha suave     |
# | S4 o S5      |    60 %    |    60 %    | Recto             |
# | S6           |    40 %    |    70 %    | Izquierda suave   |
# | S7           |    20 %    |    80 %    | Izquierda marcada |
# | S8           |   -40 %    |    80 %    | Izquierda fuerte  |
# | Ninguno      |     0 %    |     0 %    | Parada            |
#
# En la lista "activos", S1 es el índice 0 y S8 es el índice 7.
# Si hay varios sensores en negro a la vez, se usa este orden de prioridad:
# primero el centro (S4/S5), después los extremos (S1, S8), luego S2, S7,
# y por último S3, S6.
def decidir(activos):
    """Elige el estado según la tabla, mueve los motores y devuelve
    (izquierdo, derecho, movimiento)."""
    if not activos:
        estado = (0, 0, "Parada")                 # Ninguno
    elif 3 in activos or 4 in activos:
        estado = (60, 60, "Recto")                # S4 o S5
    elif 0 in activos:
        estado = (80, -40, "Derecha fuerte")      # S1
    elif 7 in activos:
        estado = (-40, 80, "Izquierda fuerte")    # S8
    elif 1 in activos:
        estado = (80, 20, "Derecha marcada")      # S2
    elif 6 in activos:
        estado = (20, 80, "Izquierda marcada")    # S7
    elif 2 in activos:
        estado = (70, 40, "Derecha suave")        # S3
    else:
        estado = (40, 70, "Izquierda suave")      # S6
    mover(estado[0], estado[1])
    return estado


# ==========================================
# 5. BUCLE PRINCIPAL
# ==========================================
print("Carrito con sensor SIMULADO. Ctrl+C para detener.")
print(">>", SECUENCIA[0][2])

try:
    while True:
        lecturas = leer_sensores()
        activos = [i for i, val in enumerate(lecturas) if val == LINEA]
        izq, der, movimiento = decidir(activos)
        print(lecturas, "->", movimiento, "| motor izq:", izq, "% motor der:", der, "%")
        sleep_ms(200)
except KeyboardInterrupt:
    mover(0, 0)   # Detener los motores al terminar
    print("\nMotores detenidos.")
