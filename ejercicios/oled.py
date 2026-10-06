from machine import Pin, I2C, SPI
import ssd1306

# i2c = I2C(0, scl=Pin(22), sda=Pin(21), freq=100000)

# print([hex(x) for x in i2c.scan()])

spi = SPI(2, baudrate=1000000, polarity=0, phase=0, sck=Pin(18), mosi=Pin(23), miso=None)
dc = Pin(17)
res = Pin(16)
cs = Pin(5)

oled = ssd1306.SSD1306_I2C(128, 64, spi, dc, res, cs)

oled.fill(0)
oled.text("Microcontroladores", 0, 0)
oled.text("UNAL 2026", 0, 16)
oled.text("SPI funcionando", 0, 32)
oled.show()