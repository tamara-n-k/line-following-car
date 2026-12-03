from machine import Pin, ADC
from time import sleep_ms, ticks_ms, ticks_diff

# ==========================================
# HY-S301: CALIBRACIÓN MANUAL (primero blanco, luego negro)
# ==========================================
# Conexiones (como en la PCB / test_hy_s301.py):
#   VCC -> 3V3 (¡NO 5 V! con 5 V las salidas en negro pasan de 3.3 V, más de
#          lo que aguantan los pines del ESP32), GND -> GND, IR -> sin conectar
#   A 3V3 es normal que el NEGRO marque el máximo del ADC (~3100 mV).
#   D1..D8 -> GPIO 39, 34, 35, 32, 33, 25, 26, 27
#
# Uso (sensor a mano, sin chasis):
#   1. Cuenta atrás de 10 s: pon el sensor QUIETO sobre papel BLANCO, a la
#      altura que tendrá en el carro. Al llegar a 0 mide 3 s.
#   2. Otra cuenta atrás de 10 s: ponlo QUIETO sobre una superficie NEGRA
#      que cubra los 8 sensores (cinta aislante en varias tiras, cartulina
#      negra...). Al llegar a 0 mide 3 s.
#   3. El programa muestra el resumen y las líneas para copiar en el
#      programa del carro.
# Si 10 s se te quedan cortos, sube TIEMPO_PREPARAR.
#
# Las salidas del HY-S301 son analógicas: se leen con el ADC (en mV).
# No se sabe de antemano si el negro da más o menos tensión que el blanco;
# la calibración lo detecta sola para cada sensor.
# Se usa la MEDIANA de muchas lecturas: si la mano tiembla, algunas
# lecturas malas no estropean la calibración.

pines = [39, 34, 35, 32, 33, 25, 26, 27]   # sensor 1 ... sensor 8
N = len(pines)
TIEMPO_PREPARAR = 10     # s para colocar el sensor antes de cada medida
TIEMPO_MEDIR = 3         # s de medida en cada fase
DIFERENCIA_MINIMA = 500  # mV entre blanco y negro para dar el sensor por bueno
SATURADO = 3100          # mV; máximo del ADC. En blanco indica que no vio blanco

adcs = []
for p in pines:
    a = ADC(Pin(p))
    a.atten(ADC.ATTN_11DB)   # rango 0 - ~3.1 V
    adcs.append(a)


def leer_mv():
    """Tensión de cada sensor en mV."""
    return [a.read_uv() // 1000 for a in adcs]


def cuenta_atras(mensaje, segundos):
    """Cuenta atrás (una línea por segundo con las lecturas) para colocar el sensor."""
    print("\n" + "=" * 60)
    print(mensaje)
    print("Tienes {} s para colocarlo. La medida empieza al llegar a 0.".format(segundos))
    print("=" * 60)
    for s in range(segundos, 0, -1):
        print("  {:2d} s   ".format(s) + " ".join(
            "{}:{:4d}".format(i + 1, v) for i, v in enumerate(leer_mv())))
        sleep_ms(1000)


def medir(nombre):
    """Mediana de cada sensor durante TIEMPO_MEDIR s, con min/max."""
    print("Midiendo {} durante {} s... ¡no muevas el sensor!".format(nombre, TIEMPO_MEDIR))
    muestras = [[] for _ in range(N)]
    inicio = ticks_ms()
    while ticks_diff(ticks_ms(), inicio) < TIEMPO_MEDIR * 1000:
        for i, v in enumerate(leer_mv()):
            muestras[i].append(v)
        sleep_ms(5)

    medianas = []
    print("Resultado {} ({} lecturas por sensor):".format(nombre, len(muestras[0])))
    for i in range(N):
        m = sorted(muestras[i])
        mediana = m[len(m) // 2]
        medianas.append(mediana)
        print("  Sensor {} (GPIO{}): min={:5d} mediana={:5d} max={:5d} mV  (ruido {:4d} mV)".format(
            i + 1, pines[i], m[0], mediana, m[-1], m[-1] - m[0]))
    return medianas


# ---------- Programa ----------
print("CALIBRACIÓN MANUAL HY-S301")
print("Mantén siempre la misma altura y el sensor recto.")

cuenta_atras("1) Pon el sensor QUIETO sobre BLANCO.", TIEMPO_PREPARAR)
cal_blanco = medir("BLANCO")

cuenta_atras("2) ¡AHORA NEGRO! Pon el sensor QUIETO sobre NEGRO (que cubra los 8 sensores).",
             TIEMPO_PREPARAR)
cal_negro = medir("NEGRO")

print("\n===== RESUMEN =====")
todos_ok = True
subidas = 0   # sensores válidos en los que el negro da más tensión
validos = 0
for i in range(N):
    b, n = cal_blanco[i], cal_negro[i]
    diferencia = abs(n - b)
    avisos = []
    if b >= SATURADO:
        avisos.append("no vio BLANCO (¿el papel no llega hasta este sensor?)")
    elif diferencia < DIFERENCIA_MINIMA:
        avisos.append("poca diferencia (¿sensor fuera de la zona negra / mal conectado?)")
    if avisos:
        todos_ok = False
    else:
        validos += 1
        if n > b:
            subidas += 1
    estado = "OK" if not avisos else "REVISAR: " + "; ".join(avisos)
    print("Sensor {} (GPIO{}): blanco={:5d} negro={:5d} dif={:5d} mV  {}".format(
        i + 1, pines[i], b, n, diferencia, estado))

if validos == 0:
    print("\nNingún sensor calibró bien: revisa conexiones y superficies.")
elif subidas == validos:
    print("\nPolaridad: el NEGRO da MÁS tensión que el blanco ({} sensores válidos).".format(validos))
elif subidas == 0:
    print("\nPolaridad: el NEGRO da MENOS tensión que el blanco ({} sensores válidos).".format(validos))
else:
    print("\nOJO: polaridad mezclada ({} de {} sensores válidos suben en negro).".format(subidas, validos))
    todos_ok = False

if todos_ok:
    print("Todos los sensores OK. Copia esto en el programa del carro:")
else:
    print("Hay sensores a revisar: repite la calibración antes de copiar los valores.")
print("cal_blanco = {}".format(cal_blanco))
print("cal_negro = {}".format(cal_negro))
print("\nFin.")
