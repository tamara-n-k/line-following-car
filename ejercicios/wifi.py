import network
from machine import ADC, Pin
import time, socket

pot = ADC(Pin(34))

ap = network.WLAN(network.AP_IF)
ap.active(True)
ap.config(essid='Deutschland', password = 'Munchen')

ip = ap.ifconfig()[0]
print("Conectarse a la red ESP32-Equipo01")
print("Abrir en el navegador: http://" + ip)

servidor = socket.socket()
servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
servidor.bind(("0.0.0.0",80))
servidor.listen(1)

while True:
    cliente, direccion = servidor.accept()
    valor = pot.read()
    porcentaje = valor * 100 / 4095
    peticion = cliente.recv(1024)
 
    html = """<html><body>
        <h1>Potentiometro ESP32</h1>
        <h2>ADC: {}</h2>.format(valor)
        <h2></h2>.format(porcentaje)
        </body></html>"""
    respuesta = ("HTTP/1.1 200 OK\r\n"
              "Content-Type: text/html; charset=utf-8\r\n"
              "Connection: close\r\n\r\n" + html)
    cliente.sendall(respuesta.encode())
    cliente.close()