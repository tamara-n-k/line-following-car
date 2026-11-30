from machine import Pin, PWM
from time import sleep_ms, sleep_us, ticks_us, ticks_diff

# ==========================================
# 1. CONFIGURACIÓN DE PINES (Puente H y QTR-8RC)
# ==========================================

# Pines de dirección para el Puente H (L298N)
in1 = Pin(23, Pin.OUT)
in2 = Pin(22, Pin.OUT)
in3 = Pin(21, Pin.OUT)
in4 = Pin(19, Pin.OUT)

# Configuración de pines ENABLE con PWM para controlar la velocidad
# Frecuencia de 1000 Hz es estándar para motores DC
pwm_ena = PWM(Pin(18), freq=1000)
pwm_enb = PWM(Pin(5), freq=1000)

# Sensor Pololu QTR-8RC (puente "3.3V BYPASS" SIN soldar):
#   VCC -> 5V / VIN del ESP32, GND -> GND, LEDON (IR) -> sin conectar
#   Sensores 1..8 -> GPIO 13, 4, 32, 33, 25, 26, 27, 14
# NO usar GPIO34/35 (solo entrada) ni los pines CMD/SD0-SD3/CLK (memoria flash).
# Cada salida no es 0/1: se mide el TIEMPO de descarga de un condensador.
#   Tiempo corto = blanco, tiempo largo = negro.
pines_sensor = [13, 4, 32, 33, 25, 26, 27, 14]   # sensor 1 ... sensor 8
sensores = [Pin(p, Pin.IN) for p in pines_sensor]
N = len(sensores)
TIMEOUT = 3000        # µs; tiempo máximo de medida ("muy negro")

# Valores de calibración fijos, medidos con calibrar_manual_qtr8rc.py
# (sensor a mano, sin chasis; repetir cuando esté montado en el carro)
cal_min = [65] * N       # tiempo sobre blanco (µs) de cada sensor
cal_max = [TIMEOUT] * N  # tiempo sobre negro (µs) de cada sensor

# Si el sensor 1 (GPIO13) está en el lado DERECHO del carro, poner True.
# Las reglas de decidir() suponen que el sensor 1 está a la IZQUIERDA.
INVERTIR_SENSORES = False

# Valor normalizado (0 = blanco, 1000 = negro) a partir del cual
# un sensor cuenta como "sobre la línea".
UMBRAL_LINEA = 500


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


def leer_sensores():
    """Devuelve cada sensor normalizado: 0 = blanco ... 1000 = negro."""
    crudo = leer_qtr()
    valores = []
    for i in range(N):
        rango = cal_max[i] - cal_min[i]
        if rango <= 0:
            valores.append(0)
            continue
        v = (crudo[i] - cal_min[i]) * 1000 // rango
        valores.append(max(0, min(1000, v)))
    if INVERTIR_SENSORES:
        valores.reverse()
    return valores


# ==========================================
# 2. FUNCIÓN DE MOVIMIENTO CON PWM (ENABLE)
# ==========================================
# Factor de velocidad para pruebas: 1.0 = velocidad normal, 0.6 = 60 %.
# Si los motores ya no arrancan (solo zumban), subir este valor.
VELOCIDAD = 0.6

# Si una rueda gira HACIA ATRÁS cuando debería avanzar, poner True
# para ese motor (o intercambiar sus dos cables en el L298N).
INVERTIR_IZQ = False
INVERTIR_DER = False


def mover(izquierdo, derecho):
    """>
    Recibe valores de -100 a 100 (o el rango que uses) para cada rueda.
    - Positivo: Avanzar a esa velocidad.
    - Negativo: Retroceder a esa velocidad.
    - 0: Detener.
    """
    izquierdo = izquierdo * VELOCIDAD
    derecho = derecho * VELOCIDAD
    if INVERTIR_IZQ:
        izquierdo = -izquierdo
    if INVERTIR_DER:
        derecho = -derecho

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
        
    # Calcular ciclo de trabajo (Duty Cycle) para ENA
    # Convertimos el valor absoluto (ej. de 0 a 100) al rango de PWM del ESP32 (0 a 1023)
    val_pwm_izq = int(min(abs(izquierdo), 100) / 100 * 1023)
    pwm_ena.duty(val_pwm_izq)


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
        
    # Calcular ciclo de trabajo (Duty Cycle) para ENB
    val_pwm_der = int(min(abs(derecho), 100) / 100 * 1023)
    pwm_enb.duty(val_pwm_der)


# ==========================================
# 3. REGLAS DE DECISIÓN (Prueba 2)
# ==========================================
def decidir(activos):
    """
    activos: lista con los índices (0 al 7) de los sensores que detectan la línea.
    El orden de las condiciones define la prioridad[cite: 1].
    """
    if not activos:
        mover(0, 0)          # Línea perdida[cite: 1]
    elif 3 in activos or 4 in activos:
        mover(70, 70)        # Centro (velocidad de 0 a 100)[cite: 1]
    elif 0 in activos:
        mover(-40, 90)
    elif 1 in activos:
        mover(30, 90)
    elif 2 in activos:
        mover(50, 80)
    elif 7 in activos:
        mover(90, -40)
    elif 6 in activos:
        mover(90, 30)
    elif 5 in activos:
        mover(80, 50)


# ==========================================
# 4. BUCLE PRINCIPAL DE EJECUCIÓN
# ==========================================
mover(0, 0)
print("Pon el carro sobre la línea; arranca en 2 s.")
sleep_ms(2000)

try:
    while True:
        # Leer los 8 sensores del QTR-8RC (0 = blanco ... 1000 = negro)
        lecturas = leer_sensores()

        # Filtrar cuáles sensores están sobre la línea negra
        activos = [i for i, val in enumerate(lecturas) if val > UMBRAL_LINEA]

        # Tomar la decisión de movimiento correspondiente
        decidir(activos)

        print(lecturas)

        # Pausa para estabilizar la lectura
        sleep_ms(50)
finally:
    mover(0, 0)   # Parar los motores al terminar (Ctrl+C o error)