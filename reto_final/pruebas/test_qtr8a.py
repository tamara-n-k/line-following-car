from machine import ADC, Pin
from time import sleep_ms

ledon = Pin(16, Pin.OUT, value=1)
sleep_ms(10)   # Dar tiempo a que los LEDs se enciendan antes de leer

pines_adc = [34, 35, 32, 33, 25, 26, 27, 14]   # sensor 1 ... sensor 8
sensores = [ADC(Pin(p)) for p in pines_adc]
for adc in sensores:
    adc.atten(ADC.ATTN_11DB)   # Rango 0-3.3 V -> valores 0-4095

mins = [4095] * 8
maxs = [0] * 8


def barra(valor, ancho=10):
    """Dibuja una barra simple: más llena = más oscuro."""
    lleno = valor * ancho // 4095
    return "#" * lleno + "." * (ancho - lleno)


print("Prueba QTR-8A: mueve el sensor sobre blanco y sobre la línea negra.")
print("Valor bajo = blanco (mucha reflexión), valor alto = negro.")
print("Ctrl+C para terminar.\n")

try:
    while True:
        lecturas = [adc.read() for adc in sensores]

        for i, v in enumerate(lecturas):
            mins[i] = min(mins[i], v)
            maxs[i] = max(maxs[i], v)

        print(" ".join("{}:{:4d} {}".format(i + 1, v, barra(v))
                       for i, v in enumerate(lecturas)))
        sleep_ms(200)

except KeyboardInterrupt:
    # Al terminar, mostrar el rango visto por cada sensor y un umbral sugerido
    print("\nResumen por sensor:")
    for i in range(8):
        umbral = (mins[i] + maxs[i]) // 2
        estado = "OK" if maxs[i] - mins[i] > 1000 else "REVISAR (poca diferencia)"
        print("Sensor {} (GPIO{}): min={:4d} max={:4d} umbral={:4d}  {}".format(
            i + 1, pines_adc[i], mins[i], maxs[i], umbral, estado))
