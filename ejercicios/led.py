from machine import Pin
import time

# GPIO 2 is the onboard LED on 90% of ESP32 boards
led = Pin(17, Pin.OUT)

for i in range(10):
    led.value(not led.value())
    print(f"Blink count: {i + 1}")
    time.sleep(0.5)