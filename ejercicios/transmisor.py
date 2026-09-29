from machine import UART, Pin
from time import sleep

uart = UART(
    2,
    baudrate=9600,
    tx=Pin(17),
    rx=Pin(16)
)

while True:
    if uart.any():
        mensaje = uart.readline()
        if mensaje:
            texto = mensaje.decode().strip()
            print("B:", texto)
            uart.write("Willst du Stress?")

    sleep(0.1)