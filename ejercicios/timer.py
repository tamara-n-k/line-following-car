from machine import Pin, Timer

led = Pin(22, Pin.OUT)

def temporizador(timer):
    led.value(not led.value())

timer = Timer(0)

timer.init(
    period=1000,
    mode=Timer.PERIODIC,
    callback=temporizador
)