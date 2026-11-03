from machine import ADC, Pin
from time import sleep_ms

# ==========================================
# 1. CONFIGURACIÓN DE PINES (Puente H y Sensores)
# ==========================================

# Pines de control de dirección para el Puente H (L298N)
in1 = Pin(23, Pin.OUT)
in2 = Pin(22, Pin.OUT)
in3 = Pin(21, Pin.OUT)
in4 = Pin(19, Pin.OUT)

# Configuración de los 8 pines analógicos para los sensores infrarrojos (Prueba 1)[cite: 2]
pines_adc = [ 13, 34, 35, 32, 33, 25, 26, 27]
sensores = [ADC(Pin(p)) for p in pines_adc]
for adc in sensores:
    adc.atten(ADC.ATTN_11DB) # Rango completo de 0 a 3.3V / valores hasta 4095[cite: 2]


# ==========================================
# 2. FUNCIÓN DE MOVIMIENTO
# ==========================================
def mover(izquierdo, derecho):
    """
    Recibe valores de velocidad/dirección para cada rueda.
    Positivo = Avanzar, Negativo = Retroceder, 0 = Detener.
    """
    # Control del motor izquierdo
    if izquierdo > 0:
        in1.value(1)
        in2.value(0)
    elif izquierdo < 0:
        in1.value(0)
        in2.value(1)
    else:
        in1.value(0)
        in2.value(0)
        
    # Control del motor derecho
    if derecho > 0:
        in3.value(1)
        in4.value(0)
    elif derecho < 0:
        in3.value(0)
        in4.value(1)
    else:
        in3.value(0)
        in4.value(0)


# ==========================================
# 3. REGLAS DE DECISIÓN (Prueba 2)
# ==========================================
def decidir(activos):
    """
    activos: lista con los índices (0 al 7) de los sensores que detectan la línea.
    El orden de las condiciones define la prioridad.
    """
    if not activos:
        mover(0, 0)          # Línea perdida[cite: 1]
    elif 3 in activos or 4 in activos:
        mover(60, 60)        # Centro[cite: 1]
    elif 0 in activos:
        mover(-40, 80)
    elif 1 in activos:
        mover(20, 80)
    elif 2 in activos:
        mover(40, 70)
    elif 7 in activos:
        mover(80, -40)
    elif 6 in activos:
        mover(80, 20)
    elif 5 in activos:
        mover(70, 40)


# ==========================================
# 4. BUCLE PRINCIPAL DE EJECUCIÓN
# ==========================================
while True:
    # Leer los 8 valores analógicos de los sensores (entre 0 y 4095)[cite: 2]
    lecturas = [adc.read() for adc in sensores]
    
    # Filtrar cuáles sensores están activos detectando la línea negra.
    # Nota: Ajusta el umbral (ej. 2048) según las lecturas reales sobre blanco y negro en tu pista.
    activos = [i for i, val in enumerate(lecturas) if val > 2048]
    
    # Tomar la decisión de movimiento correspondiente
    decidir(activos)
    
    # Pequeña pausa para estabilizar la lectura del bucle
    sleep_ms(50)