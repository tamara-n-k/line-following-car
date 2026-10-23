
from machine import ADC, Pin, I2C, SPI
import network, socket, struct, time, json
import sh1106

# ---------------- Configuracion ----------------
AP_SSID = "ESP32-BMP180"
AP_PASSWORD = "micros2026"      # WPA2 exige minimo 8 caracteres

presion_min = 740.0             # hPa, alarma por presion baja
presion_max = 760.0             # hPa, alarma por presion alta

PERIODO_MS = 500                # periodo de lectura de sensores y OLED

# Rangos de color de la barra del potenciometro (tambien en el JS del HTML)
#   0 - 39 %  verde
#  40 - 74 %  amarillo
#  75 - 100 % rojo

# ---------------- Driver BMP180 ----------------
class BMP180:
    def __init__(self, i2c, addr=0x77, oss=0):
        self.i2c = i2c
        self.addr = addr
        self.oss = oss              # oversampling 0-3 (0 = igual que bmp180.py)
        # Coeficientes de calibracion (0xAA - 0xBF)
        cal = struct.unpack('>hhhHHHhhhhh', i2c.readfrom_mem(addr, 0xAA, 22))
        (self.AC1, self.AC2, self.AC3, self.AC4, self.AC5, self.AC6,
         self.B1, self.B2, self.MB, self.MC, self.MD) = cal

    def leer_temp_raw(self):
        self.i2c.writeto_mem(self.addr, 0xF4, b'\x2E')
        time.sleep_ms(5)
        msb, lsb = self.i2c.readfrom_mem(self.addr, 0xF6, 2)
        return (msb << 8) + lsb

    def leer_presion_raw(self):
        oss = self.oss
        self.i2c.writeto_mem(self.addr, 0xF4, bytes([0x34 + (oss << 6)]))
        time.sleep_ms(26)           # cubre el modo de oversampling mas largo
        msb, lsb, xlsb = self.i2c.readfrom_mem(self.addr, 0xF6, 3)
        return ((msb << 16) + (lsb << 8) + xlsb) >> (8 - oss)

    def leer(self):
        # Compensacion segun datasheet BMP180, seccion 3.5
        oss = self.oss
        UT = self.leer_temp_raw()
        X1 = ((UT - self.AC6) * self.AC5) >> 15
        X2 = int((self.MC << 11) / (X1 + self.MD))
        B5 = X1 + X2
        temp_c = ((B5 + 8) >> 4) / 10

        UP = self.leer_presion_raw()
        B6 = B5 - 4000
        X1 = (self.B2 * ((B6 * B6) >> 12)) >> 11
        X2 = (self.AC2 * B6) >> 11
        B3 = (((self.AC1 * 4 + X1 + X2) << oss) + 2) // 4
        X1 = (self.AC3 * B6) >> 13
        X2 = (self.B1 * ((B6 * B6) >> 12)) >> 16
        X3 = (X1 + X2 + 2) >> 2
        B4 = (self.AC4 * (X3 + 32768)) >> 15
        B7 = (UP - B3) * (50000 >> oss)
        p = (B7 * 2) // B4 if B7 < 0x80000000 else (B7 // B4) * 2
        X1 = ((p >> 8) * (p >> 8) * 3038) >> 16
        X2 = (-7357 * p) >> 16
        p = p + ((X1 + X2 + 3791) >> 4)
        return temp_c, p / 100  # °C, hPa

# ---------------- Hardware ----------------
pot = ADC(Pin(34))
pot.atten(ADC.ATTN_11DB)        # rango completo 0 - 3.3 V

i2c = I2C(0, scl=Pin(22), sda=Pin(21), freq=100000)

spi = SPI(2, baudrate=1000000, polarity=0, phase=0, sck=Pin(18), mosi=Pin(23), miso=None)
oled = sh1106.SH1106_SPI(128, 64, spi, Pin(17), Pin(16), Pin(5))
oled.sleep(False)

def iniciar_bmp():
    print("I2C:", [hex(x) for x in i2c.scan()])
    try:
        return BMP180(i2c)          # el BMP180 siempre usa la direccion 0x77
    except Exception as e:
        print("BMP180 error al iniciar:", repr(e))
    return None

bmp = iniciar_bmp()

# ---------------- Wi-Fi AP (WPA2) ----------------
ap = network.WLAN(network.AP_IF)
ap.active(True)
ap.config(essid=AP_SSID, password=AP_PASSWORD, authmode=network.AUTH_WPA2_PSK)
while not ap.active():
    time.sleep_ms(100)
ip = ap.ifconfig()[0]
print("Conectarse a la red", AP_SSID, "clave", AP_PASSWORD)
print("Abrir en el navegador: http://" + ip)

servidor = socket.socket()
servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
servidor.bind(("0.0.0.0", 80))
servidor.listen(2)
servidor.setblocking(False)     # no bloquear el lazo principal

# ---------------- Estado del sistema ----------------
pot_pct = 0
presion = None
temperatura = None
alarma = False
eventos = []                    # [(segundos, texto), ...] los mas recientes primero
t_inicio = time.ticks_ms()

def registrar(texto):
    seg = time.ticks_diff(time.ticks_ms(), t_inicio) // 1000
    eventos.insert(0, (seg, texto))
    del eventos[8:]
    print("[{} s] {}".format(seg, texto))

def leer_pot():
    total = 0
    for _ in range(8):          # promedio para reducir ruido
        total += pot.read()
    return round(total / 8 * 100 / 4095)

def actualizar():
    global pot_pct, presion, temperatura, alarma, bmp
    pot_pct = leer_pot()

    if bmp is None:
        bmp = iniciar_bmp()
    try:
        temperatura, presion = bmp.leer() if bmp else (None, None)
    except Exception as e:
        print("BMP180 error al leer:", repr(e))
        temperatura, presion = None, None
        bmp = None

    if presion is None:
        return
    fuera = presion < presion_min or presion > presion_max
    if fuera and not alarma:
        alarma = True
        tipo = "alta" if presion > presion_max else "baja"
        registrar("ALARMA POR PRESION {}: {:.1f} hPa".format(tipo, presion))
    elif not fuera and alarma:
        alarma = False
        registrar("Recuperado, NORMAL: {:.1f} hPa".format(presion))

def estado_html():
    if presion is None:
        return "ERROR SENSOR"
    return "ALARMA POR PRESIÓN" if alarma else "NORMAL"

def dibujar_oled():
    oled.fill(0)
    oled.text("Pot: {:3d} %".format(pot_pct), 0, 0)
    oled.rect(0, 10, 128, 6, 1)
    oled.fill_rect(0, 10, pot_pct * 128 // 100, 6, 1)
    if presion is None:
        oled.text("P: ---", 0, 20)
    else:
        oled.text("P: {:.1f} hPa".format(presion), 0, 20)
    oled.text("Min: {:.1f}".format(presion_min), 0, 30)
    oled.text("Max: {:.1f}".format(presion_max), 0, 40)
    if presion is None:
        oled.text("ERROR SENSOR", 0, 54)
    elif alarma:
        oled.fill_rect(0, 51, 128, 13, 1)
        oled.text("ALARMA", 40, 54, 0)
    else:
        oled.text("NORMAL", 40, 54)
    oled.show()

# ---------------- HTML ----------------
HTML = """<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ESP32 BMP180</title>
<style>
body{font-family:sans-serif;margin:0;padding:16px;background:#f2f4f7;color:#222}
h1{font-size:1.4em;margin:0 0 12px}
.card{background:#fff;border-radius:8px;padding:14px;margin-bottom:12px;box-shadow:0 1px 3px #0002}
.lbl{color:#666;font-size:.9em}
.val{font-size:1.8em;font-weight:bold}
.barra{height:26px;background:#ddd;border-radius:6px;overflow:hidden}
#bar{height:100%;width:0;transition:width .3s,background .3s}
#estado{font-size:1.5em;font-weight:bold;padding:10px;border-radius:6px;text-align:center;color:#fff}
.normal{background:#2e9d4b}.alarma{background:#d62828;animation:p 1s infinite}.error{background:#777}
@keyframes p{50%{opacity:.6}}
input{width:90px;padding:4px}
button{padding:5px 12px}
ul{padding-left:18px;margin:6px 0 0}
</style></head><body>
<h1>Supervisión de presión – ESP32</h1>

<div class="card"><div class="lbl">Potenciómetro (ADC1)</div>
<div class="val"><span id="pot">--</span> %</div>
<div class="barra"><div id="bar"></div></div>
<div class="lbl">Verde 0–39 % · Amarillo 40–74 % · Rojo 75–100 %</div></div>

<div class="card"><div class="lbl">Presión BMP180 (I2C)</div>
<div class="val"><span id="pres">--</span> hPa</div>
<div class="lbl">Temperatura: <span id="temp">--</span> °C</div></div>

<div class="card"><div class="lbl">Umbrales (alarma si la presión sale del rango)</div>
<p>Rango actual: <b id="rmin">--</b> – <b id="rmax">--</b> hPa</p>
Mín <input id="imin" type="number" step="0.1">
Máx <input id="imax" type="number" step="0.1">
<button onclick="guardar()">Aplicar</button> <span id="msg"></span></div>

<div class="card"><div class="lbl">Panel de alarmas</div>
<div id="estado" class="normal">--</div>
<ul id="eventos"></ul></div>

<script>
function color(p){return p<40?'#2e9d4b':(p<75?'#e9b200':'#d62828');}
let primera=true;
async function actualizar(){
  try{
    const d=await (await fetch('/datos')).json();
    document.getElementById('pot').textContent=d.pot;
    const b=document.getElementById('bar');
    b.style.width=d.pot+'%'; b.style.background=color(d.pot);
    document.getElementById('pres').textContent=d.presion===null?'---':d.presion.toFixed(1);
    document.getElementById('temp').textContent=d.temp===null?'---':d.temp.toFixed(1);
    document.getElementById('rmin').textContent=d.min.toFixed(1);
    document.getElementById('rmax').textContent=d.max.toFixed(1);
    if(primera){imin.value=d.min;imax.value=d.max;primera=false;}
    const e=document.getElementById('estado');
    e.textContent=d.estado;
    e.className=d.presion===null?'error':(d.alarma?'alarma':'normal');
    document.getElementById('eventos').innerHTML=
      d.eventos.map(x=>'<li>['+x[0]+' s] '+x[1]+'</li>').join('');
  }catch(err){document.getElementById('estado').textContent='SIN CONEXIÓN';}
}
async function guardar(){
  const r=await fetch('/umbral?min='+imin.value+'&max='+imax.value);
  document.getElementById('msg').textContent=r.ok?'Guardado':'Valores inválidos';
  actualizar();
}
setInterval(actualizar,1000); actualizar();
</script></body></html>"""

def datos_json():
    return json.dumps({
        "pot": pot_pct,
        "presion": None if presion is None else round(presion, 2),
        "temp": None if temperatura is None else round(temperatura, 1),
        "min": presion_min,
        "max": presion_max,
        "alarma": alarma,
        "estado": estado_html(),
        "eventos": eventos,
    })

def parametros(ruta):
    params = {}
    if "?" in ruta:
        for par in ruta.split("?", 1)[1].split("&"):
            if "=" in par:
                k, v = par.split("=", 1)
                params[k] = v
    return params

def responder(cliente, codigo, tipo, cuerpo):
    cliente.sendall("HTTP/1.1 {}\r\nContent-Type: {}; charset=utf-8\r\n"
                    "Cache-Control: no-store\r\nConnection: close\r\n\r\n".format(codigo, tipo))
    cliente.sendall(cuerpo.encode())

def atender(cliente):
    global presion_min, presion_max
    cliente.settimeout(2)
    try:
        linea = cliente.recv(1024).decode().split("\r\n", 1)[0]
        partes = linea.split(" ")
        ruta = partes[1] if len(partes) > 1 else "/"

        if ruta == "/":
            responder(cliente, "200 OK", "text/html", HTML)
        elif ruta.startswith("/datos"):
            responder(cliente, "200 OK", "application/json", datos_json())
        elif ruta.startswith("/umbral"):
            p = parametros(ruta)
            try:
                nuevo_min = float(p["min"])
                nuevo_max = float(p["max"])
                if nuevo_min >= nuevo_max:
                    raise ValueError
            except (KeyError, ValueError):
                responder(cliente, "400 Bad Request", "text/plain", "umbral invalido")
            else:
                presion_min, presion_max = nuevo_min, nuevo_max
                registrar("Umbral cambiado: {:.1f} - {:.1f} hPa".format(presion_min, presion_max))
                responder(cliente, "200 OK", "application/json", datos_json())
        else:
            responder(cliente, "404 Not Found", "text/plain", "no encontrado")
    except OSError:
        pass
    finally:
        cliente.close()

# ---------------- Lazo principal ----------------
registrar("Sistema iniciado, AP " + AP_SSID + " en " + ip)
ultimo = time.ticks_add(time.ticks_ms(), -PERIODO_MS)

while True:
    if time.ticks_diff(time.ticks_ms(), ultimo) >= PERIODO_MS:
        ultimo = time.ticks_ms()
        actualizar()
        dibujar_oled()

    try:
        cliente, direccion = servidor.accept()
    except OSError:
        cliente = None
    if cliente:
        atender(cliente)

    time.sleep_ms(10)
