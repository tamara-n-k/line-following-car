from machine import Pin, Timer

botton = Pin(25, Pin.IN, Pin.PULL_UP)
led = Pin(22, Pin.OUT)

def interruption(timer):
    led.value(not led.value())

botton.irq(
    trigger=Pin.IRQ_FALLING,
    handler=interruption
)