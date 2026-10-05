from machine import ADC, DAC, Pin, PWM
from time import sleep

pot1 = ADC(Pin(35)) # temperature
pot2 = ADC(Pin(34)) # quality

dac = DAC(Pin(25))

red_led = Pin(12, Pin.OUT)
green_led = Pin(14, Pin.OUT)

ventilator1 = PWM(Pin(16), freq=1000)
ventilator2 = PWM(Pin(17), freq=1000)

botton = Pin(32, Pin.IN, Pin.PULL_UP)

def read_values():
    quality = 100 / 4095 * pot2.read()
    temperature = 50 / 4095 * pot1.read()
    dac_val = int((temperature / 50) * 255)
    dac.write(dac_val)
    print(f"Temperatura: {temperature:.2f} °C | Valor Digital DAC: {dac_val} (0-255) | Calidad Aire: {quality:.2f} %")
    return temperature, quality

def set_duty_percent(pwm_obj, percent):
    duty = int((percent / 100) * 65535)
    pwm_obj.duty_u16(duty)

def set_outputs(p1_percent, p2_percent, alarm_on):
    set_duty_percent(ventilator1, p1_percent)
    set_duty_percent(ventilator2, p2_percent)
    red_led.value(1 if alarm_on else 0)

def automatic_mode(temperature, quality):
    green_led.value(1)
    
    if quality < 20: # when air quality below 20, the pwms will always be turned on
        set_outputs(100, 100, True)
    elif temperature < 20:
        set_outputs(0, 0, False)# as soon as air quality goes above 20 and temperature below 20, we turn it off
    elif temperature < 30:
        set_outputs(50, 0, False)
    elif temperature < 40:
        set_outputs(75, 50, False)
    else:
        set_outputs(100, 100, False)

def manual_mode(quality):
    green_led.value(0)
    
    if quality < 20:
        set_outputs(100, 100, True)
    else:
        set_outputs(50, 50, False)
# initialize
is_automatic = True
last_button_state = botton.value()

# begin serial loop
while True:
    current_botton_state = botton.value()
    if current_botton_state == 1 and last_button_state == 0:
        is_automatic = not is_automatic
        
    last_button_state = current_botton_state
        
    temperature, quality = read_values()
    if is_automatic:
        print("Automatic Mode")
        automatic_mode(temperature, quality)
    else:
        print("Manual Mode")
        manual_mode(quality)
    sleep(0.5)
    