from machine import DAC, Pin
form time import sleep

dac = DAC(Pin(25))
while True:
    dac.write(0)
    sleep(2)
    dac.write(128)
    sleep(2)
    dac.write(255)
    sleep(2)