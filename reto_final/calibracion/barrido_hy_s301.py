from machine import Pin, ADC
from time import sleep_ms

# ==========================================
# HY-S301: PRUEBA DE BARRIDO SOBRE LA LÍNEA
# ==========================================
# Usa los valores de calibrar_manual_hy_s301.py y muestra en vivo:
#   - cada sensor escalado a 0 (blanco) ... 1000 (negro)
#   - la posición de la línea: 0 = bajo el sensor 1, 3500 = centrada,
#     7000 = bajo el sensor 8
#
# Uso: pon el sensor a la misma altura que al calibrar (~2 mm, papel plano)
# y deslízalo despacio de lado a lado sobre una línea negra (cinta aislante,
# ~2 cm de ancho). Lo esperado:
#   - solo 1-2 sensores ven la línea a la vez (los demás cerca de 0)
#   - "pos" va de 0 a 7000 sin saltos raros al cruzar la línea
#   - con la línea centrada bajo el sensor, pos ≈ 3500
# Ctrl+C para terminar.

pines = [39, 34, 35, 32, 33, 25, 26, 27]   # sensor 1 ... sensor 8
N = len(pines)

# Calibración en la pista real, sensor montado en el carro (5 V, ~2 mm).
# Si cambias la altura, la alimentación o añades resistencias: recalibra.
cal_blanco = [315, 301, 302, 321, 301, 300, 305, 293]
cal_negro = [3134, 3134, 3134, 3134, 3134, 3122, 3122, 3122]

UMBRAL_LINEA = 300   # valor 0-1000 a partir del cual un sensor "ve" la línea

adcs = []
for p in pines:
    a = ADC(Pin(p))
    a.atten(ADC.ATTN_11DB)
    adcs.append(a)


def leer_calibrado():
    """Cada sensor escalado a 0 (blanco) ... 1000 (negro)."""
    valores = []
    for i, a in enumerate(adcs):
        mv = a.read_uv() // 1000
        rango = cal_negro[i] - cal_blanco[i]
        v = (mv - cal_blanco[i]) * 1000 // rango if rango else 0
        valores.append(max(0, min(1000, v)))
    return valores


ultima_posicion = (N - 1) * 1000 // 2


def posicion_linea(valores):
    """Media ponderada de los sensores que ven la línea. None si no ve nada."""
    global ultima_posicion
    suma = 0
    peso = 0
    for i, v in enumerate(valores):
        if v > UMBRAL_LINEA:
            suma += v * i * 1000
            peso += v
    if peso == 0:
        return None
    ultima_posicion = suma // peso
    return ultima_posicion


def barra(pos, ancho=29):
    """|-----^-----| con ^ donde está la línea."""
    k = pos * (ancho - 1) // ((N - 1) * 1000)
    return "|" + "-" * k + "^" + "-" * (ancho - 1 - k) + "|"


def nivel(v):
    """Un carácter por sensor según cuánto negro ve."""
    if v > 700:
        return "#"
    if v > UMBRAL_LINEA:
        return "+"
    return "."


print("BARRIDO HY-S301: desliza el sensor sobre la línea. Ctrl+C para terminar.")
print("  S1   S2   S3   S4   S5   S6   S7   S8   sensores   posición")
try:
    while True:
        valores = leer_calibrado()
        pos = posicion_linea(valores)
        texto = " ".join("{:4d}".format(v) for v in valores)
        marcas = "".join(nivel(v) for v in valores)
        if pos is None:
            lado = "izq." if ultima_posicion < 3500 else "der."
            print(texto, "  " + marcas, "  pos=----  línea perdida (última vez: {})".format(lado))
        else:
            print(texto, "  " + marcas, "  pos={:4d} {}".format(pos, barra(pos)))
        sleep_ms(100)
except KeyboardInterrupt:
    print("\nFin.")
