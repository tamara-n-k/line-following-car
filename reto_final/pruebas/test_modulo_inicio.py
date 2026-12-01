from machine import Pin
from time import sleep_ms

# ==========================================
# PRUEBA DEL MÓDULO DE INICIO (Ja-Bots)
# ==========================================
# No mueve los motores. Solo muestra el estado de Start (GPIO34) y
# Stop (GPIO35) cada vez que cambia.
#
# El robot decide SOLO con el pin Start (Stop ya está en HIGH en el
# estado inicial). Mirar el LED del módulo para saber el estado:
#   Start=0 + LED apagado     -> Inicial (esperando START)
#   Start=1 + LED fijo        -> START
#   Start=0 + LED parpadeando -> STOP (apagar y encender para reiniciar)

pin_start = Pin(34, Pin.IN)
pin_stop = Pin(35, Pin.IN)

ESTADOS = {
    0: "Start LOW  -> robot detenido (inicial o STOP, ver LED)",
    1: "Start HIGH -> el robot correría",
}

print("Prueba del módulo de inicio. Ctrl+C para salir.")
anterior = None
try:
    while True:
        actual = (pin_start.value(), pin_stop.value())
        if actual != anterior:
            print("Start=%d Stop=%d  ->  %s" % (actual[0], actual[1], ESTADOS[actual[0]]))
            anterior = actual
        sleep_ms(10)
except KeyboardInterrupt:
    print("Fin de la prueba.")
