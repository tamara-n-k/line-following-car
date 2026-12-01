from machine import Pin, PWM
from time import sleep_ms, sleep_us, ticks_us, ticks_ms, ticks_diff

# ==========================================
# CARRITO SEGUIDOR DE LÍNEA CON CONTROL PID
# ==========================================
# Mismo hardware que carrito.py (L298N + QTR-8RC), pero en lugar de la
# tabla de reglas se calcula la POSICIÓN de la línea (0 ... 7000) y un
# controlador PID corrige la diferencia de velocidad entre las ruedas.
#
#   error = posición - 3500         (negativo = línea a la izquierda)
#   corrección = Kp*e + Ki*∑e + Kd*Δe
#   motor izq = BASE + corrección
#   motor der = BASE - corrección

# ==========================================
# 1. CONFIGURACIÓN DE PINES (Puente H y QTR-8RC)
# ==========================================
in1 = Pin(23, Pin.OUT)
in2 = Pin(22, Pin.OUT)
in3 = Pin(21, Pin.OUT)
in4 = Pin(19, Pin.OUT)

pwm_ena = PWM(Pin(18), freq=1000)
pwm_enb = PWM(Pin(5), freq=1000)

pines_sensor = [13, 4, 32, 33, 25, 26, 27, 14]   # sensor 1 ... sensor 8
sensores = [Pin(p, Pin.IN) for p in pines_sensor]
N = len(sensores)
TIMEOUT = 3000        # µs; tiempo máximo de medida ("muy negro")

# Calibración (medida con calibrar_manual_qtr8rc.py)
cal_min = [65] * N
cal_max = [TIMEOUT] * N

# Si el sensor 1 (GPIO13) está a la DERECHA del carro, poner True.
INVERTIR_SENSORES = False

# Módulo de inicio Ja-Bots (VCC - GND - Start - Stop), mando IR profesional.
#   Estado               Start  LED
#   Inicial (encender)    LOW   apagado
#   Tras pulsar START     HIGH  fijo        (¡se guarda en EEPROM!)
#   Tras pulsar STOP      LOW   parpadea    (vuelve a inicial al apagar/encender)
# El pin Stop NO es fiable para decidir: en el estado inicial ya está en HIGH
# (medido en nuestro módulo). Por eso el código usa SOLO el pin Start:
#   Start HIGH = correr, Start LOW = parar. Stop solo se lee como información.
# Conexión: VCC -> 5 V, GND -> GND, Start -> GPIO34, Stop -> GPIO35 (directo,
# como en la PCB). El ESP32 solo tolera 3.3 V: comprobar con multímetro que
# Start no supera 3.3 V con START activo.
# GPIO34/35 son solo entrada y no tienen pull-down interno.
pin_start = Pin(34, Pin.IN)
pin_stop = Pin(35, Pin.IN)

# Un sensor por encima de este valor (0..1000) cuenta como "sobre la línea".
UMBRAL_LINEA = 500
# Lecturas por debajo de esto se tratan como ruido al calcular la posición.
UMBRAL_RUIDO = 50

# ==========================================
# 2. PARÁMETROS DEL PID  (ajustar aquí)
# ==========================================
VEL_BASE = 50       # velocidad en recta (0..100)
VEL_MAX = 100       # límite de cada motor
KP = 0.02           # 3500 de error * 0.02 = 70 de corrección
KI = 0.0            # empezar en 0; subir poco (ej. 0.0001) si hay error fijo
KD = 0.15           # amortigua el zigzag
INTEGRAL_MAX = 20000  # anti-windup: límite del término acumulado
PERIODO_MS = 10     # periodo fijo del lazo de control
VEL_BUSQUEDA = 45   # giro sobre sí mismo cuando se pierde la línea

CENTRO = (N - 1) * 1000 // 2   # 3500 con 8 sensores

# ==========================================
# 3. LECTURA DEL SENSOR
# ==========================================
def leer_qtr():
    """Tiempo de descarga de cada sensor en µs (corto = blanco, largo = negro)."""
    for s in sensores:
        s.init(mode=Pin.OUT, value=1)
    sleep_us(10)
    for s in sensores:
        s.init(mode=Pin.IN)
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
    """Cada sensor normalizado: 0 = blanco ... 1000 = negro."""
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


ultima_posicion = CENTRO


def leer_posicion(valores):
    """
    Promedio ponderado: 0 = línea bajo el sensor 1 (izquierda),
    7000 = bajo el sensor 8 (derecha). Devuelve (posicion, hay_linea).
    Si se pierde la línea, devuelve el extremo por donde se perdió.
    """
    global ultima_posicion
    hay_linea = False
    suma = 0
    peso = 0
    for i, v in enumerate(valores):
        if v > UMBRAL_LINEA:
            hay_linea = True
        if v > UMBRAL_RUIDO:
            suma += v * i * 1000
            peso += v
    if not hay_linea:
        # Recordar de qué lado se salió la línea
        if ultima_posicion < CENTRO:
            return 0, False
        return (N - 1) * 1000, False
    ultima_posicion = suma // peso
    return ultima_posicion, True

# ==========================================
# 4. MOTORES
# ==========================================
VELOCIDAD = 0.6       # factor global de pruebas (igual que carrito.py)
INVERTIR_IZQ = False
INVERTIR_DER = False


def _motor(valor, pin_a, pin_b, pwm):
    if valor > 0:
        pin_a.value(1)
        pin_b.value(0)
    elif valor < 0:
        pin_a.value(0)
        pin_b.value(1)
    else:
        pin_a.value(0)
        pin_b.value(0)
    pwm.duty(int(min(abs(valor), 100) / 100 * 1023))


def mover(izquierdo, derecho):
    """Valores de -100 a 100 para cada rueda."""
    izquierdo *= VELOCIDAD
    derecho *= VELOCIDAD
    if INVERTIR_IZQ:
        izquierdo = -izquierdo
    if INVERTIR_DER:
        derecho = -derecho
    _motor(izquierdo, in1, in2, pwm_ena)
    _motor(derecho, in3, in4, pwm_enb)


def limitar(x, lo, hi):
    return lo if x < lo else hi if x > hi else x

# ==========================================
# 5. CONTROLADOR PID
# ==========================================
class PID:
    def __init__(self, kp, ki, kd, integral_max):
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.integral_max = integral_max
        self.reset()

    def reset(self):
        self.integral = 0
        self.error_prev = 0

    def calcular(self, error):
        # Términos por muestra (el lazo corre a periodo fijo PERIODO_MS)
        self.integral = limitar(self.integral + error,
                                -self.integral_max, self.integral_max)
        derivada = error - self.error_prev
        self.error_prev = error
        return self.kp * error + self.ki * self.integral + self.kd * derivada

# ==========================================
# 6. MÓDULO DE INICIO (Start/Stop)
# ==========================================
def senal_estable(pin, valor, ms=20):
    """True si el pin mantiene 'valor' durante 'ms' (filtra ruido/rebotes)."""
    t0 = ticks_ms()
    while ticks_diff(ticks_ms(), t0) < ms:
        if pin.value() != valor:
            return False
        sleep_ms(1)
    return True


def esperar_start():
    """Bloquea con los motores apagados hasta recibir START del mando."""
    mover(0, 0)
    # Seguridad: el módulo recuerda START en EEPROM. Si al encender ya está
    # en START, NO arrancar solos: pedir STOP y reiniciar el robot.
    if pin_start.value() == 1 and senal_estable(pin_start, 1, 100):
        print("¡Módulo ya en START al encender! Pulsa STOP y reinicia el robot.")
        while True:
            sleep_ms(500)
    print("Listo. Esperando START del mando...")
    while not (pin_start.value() == 1 and senal_estable(pin_start, 1)):
        sleep_ms(5)
    print("START recibido")


def debe_parar():
    """True si desaparece START (STOP del mando pone Start en LOW)."""
    return pin_start.value() == 0 and senal_estable(pin_start, 0, 5)

# ==========================================
# 7. BUCLE PRINCIPAL
# ==========================================
pid = PID(KP, KI, KD, INTEGRAL_MAX)

esperar_start()

contador = 0
try:
    while True:
        t_inicio = ticks_ms()

        # Revisar el módulo de inicio en cada ciclo (antes de mover)
        if debe_parar():
            mover(0, 0)
            print("STOP recibido: motores detenidos. Reinicia para correr otra vez.")
            break

        lecturas = leer_sensores()
        posicion, hay_linea = leer_posicion(lecturas)

        if hay_linea:
            error = posicion - CENTRO          # negativo = línea a la izquierda
            correccion = pid.calcular(error)
            izq = limitar(VEL_BASE + correccion, -VEL_MAX, VEL_MAX)
            der = limitar(VEL_BASE - correccion, -VEL_MAX, VEL_MAX)
        else:
            # Línea perdida: girar sobre sí mismo hacia donde se fue
            pid.reset()
            if posicion == 0:
                izq, der = -VEL_BUSQUEDA, VEL_BUSQUEDA   # buscar a la izquierda
            else:
                izq, der = VEL_BUSQUEDA, -VEL_BUSQUEDA   # buscar a la derecha

        mover(izq, der)

        # Imprimir solo de vez en cuando para no frenar el lazo
        contador += 1
        if contador % 20 == 0:
            print("pos:", posicion, "linea:", hay_linea,
                  "izq: %d der: %d" % (izq, der))

        # Mantener periodo fijo
        espera = PERIODO_MS - ticks_diff(ticks_ms(), t_inicio)
        if espera > 0:
            sleep_ms(espera)
finally:
    mover(0, 0)
