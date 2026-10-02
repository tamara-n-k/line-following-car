from machine import ADC, Pin
from time import sleep

pot1 = ADC(Pin(34))
pot2 = ADC(Pin(25))

while True:
    value1 = pot1.read()
    value2 = pot2.read()
    print("potentiometre1:", value1)
    print("potentiometre2:", value2)

    sleep(0.5)