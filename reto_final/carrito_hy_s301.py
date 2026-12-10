from machine import Pin, PWM, ADC
from time import sleep_ms, ticks_ms, ticks_diff
from array import array

# ==========================================
# CARRITO SEGUIDOR DE LÍNEA CON PID  ·  HY-S301 + TB6612FNG
# ==========================================
# Pines según la PCB (docs/schematic.jpeg / docs/carrito_esquema.svg).
#
# Se calcula la POSICIÓN de la línea (0 ... 5000 con 6 sensores) y un PID
# corrige la diferencia de velocidad entre las ruedas:
#   error = posición - 2500         (negativo = línea a la izquierda)
#   corrección = Kp*e + Ki*∑e + Kd*Δe
#   motor izq = BASE + corrección
#   motor der = BASE - corrección
#
# ANTES DE LA PRIMERA CARRERA:
#   1. Pon PRUEBA_MOTORES = True con el carro levantado (ruedas al aire) y
#      comprueba qué rueda gira y hacia dónde. Ajusta MOTOR_A_ES_IZQUIERDO,
#      INVERTIR_IZQ e INVERTIR_DER. Luego vuelve a False.
#   2. Si el sensor 1 queda a la DERECHA del carro, INVERTIR_SENSORES = True.
#   3. Recalibra (calibrar_manual_hy_s301.py) con el sensor montado en el
#      carro, a su altura real, y copia cal_blanco / cal_negro aquí.

# ==========================================
# 1. SENSOR HY-S301 (salidas analógicas, negro = tensión alta)
# ==========================================
# Solo los 6 sensores centrales (D2..D7), todos en ADC1. GPIO25/26/27 (ADC2)
# leían ~700 sobre blanco (prueba de intercambio: el fallo sigue al pin), y
# D1 / D8 quedan sin conectar.
#   canal:  1    2    3    4    5    6
#   sensor: D2   D3   D4   D5   D6   D7
#   GPIO:   34   35   32   33   39   36
pines_sensor = [34, 35, 32, 33, 39, 36]
N = len(pines_sensor)
adcs = []
for p in pines_sensor:
    a = ADC(Pin(p))
    a.atten(ADC.ATTN_11DB)     # rango 0 - ~3.1 V
    adcs.append(a)

# Calibración en la pista real, sensor montado en el carro (5 V, ~2 mm).
# Calibración 2026-12-10, pista nueva. Blanco 1.9-2.4 V, contraste solo
# 0.7-1.3 V; D2 (izq.) el peor -> revisar altura/inclinación y pin IR.
cal_blanco = [2439, 2277, 2204, 1939, 1932, 1865]
cal_negro = [3134, 3134, 3134, 3134, 3134, 3134]

# Si el canal 1 (D2, GPIO34) está a la DERECHA del carro, poner True.
INVERTIR_SENSORES = False

# Un sensor por encima de este valor (0..1000) cuenta como "sobre la línea".
UMBRAL_LINEA = 500
# Lecturas por debajo de esto se tratan como ruido al calcular la posición.
UMBRAL_RUIDO = 50

# ==========================================
# 2. PUENTE H TB6612FNG
# ==========================================
# Motor A: AIN1=GPIO16, AIN2=GPIO17, PWMA=GPIO18
# Motor B: BIN1=GPIO21, BIN2=GPIO22, PWMB=GPIO19
# STBY=GPIO23 (HIGH = driver activo; LOW = todo apagado)
ain1 = Pin(16, Pin.OUT, value=0)
ain2 = Pin(17, Pin.OUT, value=0)
bin1 = Pin(21, Pin.OUT, value=0)
bin2 = Pin(22, Pin.OUT, value=0)
pwma = PWM(Pin(18), freq=1000, duty=0)
pwmb = PWM(Pin(19), freq=1000, duty=0)
stby = Pin(23, Pin.OUT, value=0)    # apagado hasta que arranque la carrera

MOTOR_A_ES_IZQUIERDO = True   # False si el motor A (P4) es la rueda derecha
# Chasis nuevo: solo el motor izquierdo va montado al revés.
INVERTIR_IZQ = True           # True si la rueda izquierda gira al revés
INVERTIR_DER = False          # True si la rueda derecha gira al revés
VELOCIDAD = 0.7              # factor global de pruebas (1.0 = máxima)

PRUEBA_MOTORES = False        # True: solo prueba las ruedas y termina

# ==========================================
# 3. MÓDULO DE INICIO (mando IR)
# ==========================================
# Ja-Bots (VCC - GND - Start - Stop). Conexión: + -> 5 V, - -> GND común,
# Start -> GPIO14, Stop -> GPIO13 (cableado a mano, ya no GPIO12: GPIO12 en
# HIGH al encender provocaba el bucle de reinicio).
#   Estado               Start  LED
#   Inicial (encender)    LOW   apagado
#   Tras pulsar START     HIGH  fijo        (¡se guarda en EEPROM!)
#   Tras pulsar STOP      LOW   parpadea    (vuelve a inicial al apagar/encender)
# El pin Stop ya está en HIGH en el estado inicial, así que NO sirve para
# decidir: se usa SOLO Start (HIGH = correr, LOW = parar). Stop solo se imprime.
# OJO: el módulo saca ~5 V y el ESP32 solo tolera 3.3 V: medir Start/Stop con
# multímetro; si pasan de 3.3 V, poner divisor 10k/20k.
# Con USAR_MODULO_INICIO = False el carro arranca tras una cuenta atrás.
USAR_MODULO_INICIO = False
pin_start = Pin(14, Pin.IN, Pin.PULL_DOWN)
pin_stop = Pin(13, Pin.IN, Pin.PULL_DOWN)
CUENTA_ATRAS_S = 5          # segundos de cuenta atrás sin módulo de inicio

# ==========================================
# 4. PARÁMETROS DEL PID  (ajustar aquí)
# ==========================================
VEL_BASE = 100      # velocidad en recta (0..100)
VEL_MAX = 100       # límite de cada motor
KP = 0.03          # 2500 de error * 0.03 = 75 de corrección (0.04 = zigzag)
FRENO_CURVA = 0.6   # 0 = sin frenar; 0.5 = a mitad de velocidad con la
                    # línea en el sensor del extremo (subir si se sale)
KI = 0.0            # empezar en 0; subir poco (ej. 0.0001) si hay error fijo
KD = 0.12           # amortigua el zigzag y reacciona antes al entrar en curva
INTEGRAL_MAX = 20000  # anti-windup: límite del término acumulado
PERIODO_MS = 10     # periodo fijo del lazo de control
VEL_BUSQUEDA = 45   # giro sobre sí mismo cuando se pierde la línea
# Línea perdida: buscar por el lado del sensor EXTREMO (D2/D7) que la vio por
# última vez (mejor en esquinas cerradas). False = como antes (por el promedio).
BUSQUEDA_POR_EXTREMOS = True

CENTRO = (N - 1) * 1000 // 2   # 2500 con 6 sensores

# Caja negra: guarda en RAM las últimas muestras de la carrera y, al parar,
# las escribe en el ESP32 como CSV. Se para (y se guarda) con:
#   - STOP del mando (si USAR_MODULO_INICIO = True)
#   - Ctrl-C por USB
#   - LEVANTAR el carro: todos los sensores en negro PARAR_LEVANTADO_MS
#   - línea perdida más de PARAR_PERDIDA_MS seguidos (se salió de la pista)
# Funciona igual con USAR_MODULO_INICIO = False. Tras parar, esperar ~2 s
# antes de apagar (está escribiendo). Descargar con:  mpremote cp :registro.csv .
# Cada carrera sobrescribe el archivo anterior.
REGISTRO = True
PARAR_LEVANTADO_MS = 300   # 0 = desactivado
PARAR_PERDIDA_MS = 3000    # 0 = desactivado
REG_CADA = 2           # 1 muestra cada 2 lazos = cada 20 ms
REG_MUESTRAS = 1000    # 1000 * 20 ms = los últimos 20 s
REG_ARCHIVO = "registro.csv"

# ==========================================
# 5. LECTURA DEL SENSOR
# ==========================================
def leer_sensores():
    """Cada sensor normalizado: 0 = blanco ... 1000 = negro."""
    valores = []
    for i, a in enumerate(adcs):
        mv = a.read_uv() // 1000
        rango = cal_negro[i] - cal_blanco[i]
        v = (mv - cal_blanco[i]) * 1000 // rango if rango else 0
        valores.append(max(0, min(1000, v)))
    if INVERTIR_SENSORES:
        valores.reverse()
    return valores


ultima_posicion = CENTRO
ultimo_lado = 0      # -1 = la línea se vio por última vez en el extremo izq., 1 = der.


def leer_posicion(valores):
    """
    Promedio ponderado: 0 = línea bajo el canal 1 (izquierda),
    (N-1)*1000 = bajo el último canal (derecha). Devuelve (posicion, hay_linea).
    Si se pierde la línea, devuelve el extremo por donde se perdió.
    """
    global ultima_posicion, ultimo_lado
    hay_linea = False
    suma = 0
    peso = 0
    for i, v in enumerate(valores):
        if v > UMBRAL_LINEA:
            hay_linea = True
        if v > UMBRAL_RUIDO:
            suma += v * i * 1000
            peso += v
    # Recordar por qué extremo se ve la línea (solo si se ve por UNO de los
    # dos): en curvas cerradas la línea sale por ahí, aunque el promedio
    # todavía esté cerca del centro.
    izq_ve = valores[0] > UMBRAL_LINEA
    der_ve = valores[-1] > UMBRAL_LINEA
    if izq_ve and not der_ve:
        ultimo_lado = -1
    elif der_ve and not izq_ve:
        ultimo_lado = 1
    if not hay_linea:
        if BUSQUEDA_POR_EXTREMOS and ultimo_lado:
            izquierda = ultimo_lado < 0
        else:
            izquierda = ultima_posicion < CENTRO
        return (0 if izquierda else (N - 1) * 1000), False
    ultima_posicion = suma // peso
    # Línea de vuelta en el centro (y ningún extremo la ve): olvidar el extremo
    if not izq_ve and not der_ve and abs(ultima_posicion - CENTRO) < 1000:
        ultimo_lado = 0
    return ultima_posicion, True

# ==========================================
# 6. MOTORES
# ==========================================
def _motor(valor, pin_1, pin_2, pwm):
    """valor de -100 a 100. 0 = rueda libre."""
    if valor > 0:
        pin_1.value(1)
        pin_2.value(0)
    elif valor < 0:
        pin_1.value(0)
        pin_2.value(1)
    else:
        pin_1.value(0)
        pin_2.value(0)
    pwm.duty(int(min(abs(valor), 100) / 100 * 1023))


def mover(izquierdo, derecho):
    """Valores de -100 a 100 para cada rueda."""
    izquierdo *= VELOCIDAD
    derecho *= VELOCIDAD
    if INVERTIR_IZQ:
        izquierdo = -izquierdo
    if INVERTIR_DER:
        derecho = -derecho
    if MOTOR_A_ES_IZQUIERDO:
        _motor(izquierdo, ain1, ain2, pwma)
        _motor(derecho, bin1, bin2, pwmb)
    else:
        _motor(derecho, ain1, ain2, pwma)
        _motor(izquierdo, bin1, bin2, pwmb)


def parar():
    mover(0, 0)
    stby.value(0)


def limitar(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def prueba_motores():
    """Con el carro levantado: comprobar qué rueda es cuál y su sentido."""
    stby.value(1)
    pasos = [("IZQUIERDA adelante", 60, 0), ("DERECHA adelante", 0, 60),
             ("AMBAS adelante", 60, 60), ("AMBAS atrás", -60, -60)]
    for texto, izq, der in pasos:
        print("Prueba:", texto)
        mover(izq, der)
        sleep_ms(1500)
        mover(0, 0)
        sleep_ms(700)
    parar()
    print("Si algo no coincide: MOTOR_A_ES_IZQUIERDO / INVERTIR_IZQ / INVERTIR_DER.")

# ==========================================
# 7. CONTROLADOR PID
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

class Registro:
    """Buffer circular en RAM: t, s1..s8, pos, linea, izq, der por fila."""
    CAMPOS = N + 5

    def __init__(self, n):
        self.n = n
        # 'h' = 2 bytes por valor; el bytearray se copia como bytes crudos
        self.datos = array('h', bytearray(2 * n * self.CAMPOS))   # todo a 0
        self.i = 0          # siguiente fila a escribir
        self.total = 0      # filas escritas en total
        self.t0 = ticks_ms()

    def guardar(self, lecturas, pos, linea, izq, der):
        d = self.datos
        k = self.i * self.CAMPOS
        d[k] = min(ticks_diff(ticks_ms(), self.t0) // 10, 32767)  # en 10 ms
        for j in range(N):
            d[k + 1 + j] = lecturas[j]
        d[k + N + 1] = pos
        d[k + N + 2] = 1 if linea else 0
        d[k + N + 3] = int(izq)
        d[k + N + 4] = int(der)
        self.i = (self.i + 1) % self.n
        self.total += 1

    def escribir(self, nombre):
        filas = min(self.total, self.n)
        inicio = self.i if self.total > self.n else 0
        with open(nombre, "w") as f:
            f.write("t_ms,%s,pos,linea,izq,der\n"
                    % ",".join("s%d" % (j + 1) for j in range(N)))
            for r in range(filas):
                k = ((inicio + r) % self.n) * self.CAMPOS
                fila = self.datos[k:k + self.CAMPOS]
                f.write("%d,%s\n" % (fila[0] * 10,
                                     ",".join(str(x) for x in fila[1:])))
        print("Registro: %d muestras guardadas en %s" % (filas, nombre))


registro = None

# ==========================================
# 8. ARRANQUE Y PARADA
# ==========================================
def senal_estable(pin, valor, ms=20):
    """True si el pin mantiene 'valor' durante 'ms' (filtra ruido/rebotes)."""
    t0 = ticks_ms()
    while ticks_diff(ticks_ms(), t0) < ms:
        if pin.value() != valor:
            return False
        sleep_ms(1)
    return True


def esperar_inicio():
    """Motores apagados hasta START del mando (o hasta el fin de la cuenta atrás)."""
    parar()
    if not USAR_MODULO_INICIO:
        print("Pon el carro sobre la línea. Arranca en:")
        for s in range(CUENTA_ATRAS_S, 0, -1):
            print(" ", s)
            sleep_ms(1000)
        return
    # Seguridad: el módulo recuerda START en EEPROM. Si al encender ya está
    # en START, NO arrancar solos: pedir STOP y reiniciar el robot.
    if pin_start.value() == 1 and senal_estable(pin_start, 1, 100):
        print("¡Módulo ya en START al encender! Pulsa STOP y reinicia el robot.")
        while True:
            sleep_ms(500)
    print("Listo (Start=%d Stop=%d). Esperando START del mando..."
          % (pin_start.value(), pin_stop.value()))
    while not (pin_start.value() == 1 and senal_estable(pin_start, 1)):
        sleep_ms(5)
    print("START recibido (Stop=%d)" % pin_stop.value())


def debe_parar():
    """True si desaparece START (STOP del mando pone Start en LOW)."""
    if not USAR_MODULO_INICIO:
        return False
    return pin_start.value() == 0 and senal_estable(pin_start, 0, 5)

# ==========================================
# 9. PROGRAMA PRINCIPAL
# ==========================================
def correr():
    global registro
    pid = PID(KP, KI, KD, INTEGRAL_MAX)
    if REGISTRO:
        registro = Registro(REG_MUESTRAS)   # reservar la RAM antes de correr
    esperar_inicio()
    if registro:
        registro.t0 = ticks_ms()
    stby.value(1)
    contador = 0
    izq = der = 0
    t_negro = None       # desde cuándo están TODOS los sensores en negro
    t_perdida = None     # desde cuándo no se ve la línea
    while True:
        t_inicio = ticks_ms()

        if debe_parar():
            print("STOP recibido (Stop=%d): motores detenidos. "
                  "Reinicia para correr otra vez." % pin_stop.value())
            break

        lecturas = leer_sensores()
        posicion, hay_linea = leer_posicion(lecturas)

        # Parar solo (sin mando): carro levantado o fuera de la pista
        if PARAR_LEVANTADO_MS and min(lecturas) > UMBRAL_LINEA:
            if t_negro is None:
                t_negro = t_inicio
            elif ticks_diff(t_inicio, t_negro) > PARAR_LEVANTADO_MS:
                print("Todos los sensores en negro (¿carro levantado?): parando.")
                break
        else:
            t_negro = None
        if PARAR_PERDIDA_MS and not hay_linea:
            if t_perdida is None:
                t_perdida = t_inicio
            elif ticks_diff(t_inicio, t_perdida) > PARAR_PERDIDA_MS:
                print("Línea perdida más de %d ms: parando." % PARAR_PERDIDA_MS)
                break
        else:
            t_perdida = None

        if hay_linea:
            error = posicion - CENTRO          # negativo = línea a la izquierda
            correccion = pid.calcular(error)
            # Frenar en las curvas: cuanto más lejos está la línea del
            # centro, menor es la velocidad base.
            base = VEL_BASE * (1 - FRENO_CURVA * abs(error) / CENTRO)
            izq = base + correccion
            der = base - correccion
            # Si una rueda pasa de VEL_MAX, bajar las DOS lo mismo: así se
            # conserva la diferencia entre ruedas (= el giro) en vez de
            # recortarla.
            exceso = max(izq, der) - VEL_MAX
            if exceso > 0:
                izq -= exceso
                der -= exceso
            izq = limitar(izq, -VEL_MAX, VEL_MAX)
            der = limitar(der, -VEL_MAX, VEL_MAX)
        else:
            # Línea perdida: girar sobre sí mismo hacia donde se fue
            pid.reset()
            if posicion == 0:
                izq, der = -VEL_BUSQUEDA, VEL_BUSQUEDA   # buscar a la izquierda
            else:
                izq, der = VEL_BUSQUEDA, -VEL_BUSQUEDA   # buscar a la derecha

        mover(izq, der)

        contador += 1
        if registro and contador % REG_CADA == 0:
            registro.guardar(lecturas, posicion, hay_linea, izq, der)

        # Imprimir solo de vez en cuando para no frenar el lazo
        if contador % 20 == 0:
            print("pos:", posicion, "linea:", hay_linea,
                  "izq: %d der: %d" % (izq, der))

        # Mantener periodo fijo
        espera = PERIODO_MS - ticks_diff(ticks_ms(), t_inicio)
        if espera > 0:
            sleep_ms(espera)


try:
    if PRUEBA_MOTORES:
        prueba_motores()
    else:
        correr()
finally:
    parar()
    if registro and registro.total:
        registro.escribir(REG_ARCHIVO)
