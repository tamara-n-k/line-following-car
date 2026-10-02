from machine import Pin
from time import sleep

boton = Pin(27, Pin.IN, Pin.PULL_UP)

while True:
    estado = boton.value()
    if estado == 1:
        print("Boton presionado")
    else:
        print("Boton libre")
    sleep(0.5)