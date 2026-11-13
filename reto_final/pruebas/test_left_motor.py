from machine import Pin, PWM
# Right motor (OUT1/OUT2): forced OFF
Pin(21, Pin.OUT).value(0); Pin(19, Pin.OUT).value(0)
PWM(Pin(5), freq=1000).duty(0)
# Left motor (OUT1/OUT2): full speed
in3 = Pin(23, Pin.OUT); in4 = Pin(22, Pin.OUT)
enb = PWM(Pin(18), freq=1000)
in3.value(1); in4.value(0); enb.duty(1023)
