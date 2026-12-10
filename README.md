# Microcontroladores 2026-2 · UNAL

Código MicroPython para ESP32 de la asignatura de Microcontroladores:
ejercicios de clase, Reto 1, Reto 2 y el Reto Final (carrito seguidor de
línea para la MICROS-RACE).
## Demo

El carrito del Reto Final recorriendo la pista de la MICROS-RACE
(10 de diciembre de 2026):



https://github.com/user-attachments/assets/62b24235-0dc5-4726-8c46-9f6c2b55b9f4


## Estructura

```
ejercicios/            Ejercicios básicos: GPIO, botón, interrupciones,
                       timer, ADC/DAC, UART, Wi-Fi, OLED
reto1/                 Reto 1: ejercicio 3, diagrama y tabla de pines
reto2/                 Reto 2: estación BMP180 con servidor web y OLED SH1106
reto_final/            Reto Final: carrito seguidor de línea
├── carrito_hy_s301.py   Programa principal (PID · HY-S301 · TB6612FNG)
├── carrito_simulado.py  Carrito con sensor simulado (sin sensor real)
├── simulador_sensor.py  Simulador de pista (también corre en el PC)
├── main.py              Arranque automático en el ESP32
├── calibracion/         Calibración de sensores (QTR-8RC, HY-S301)
├── pruebas/             Pruebas de motores, sensores y módulo de inicio
├── versiones_anteriores/ Versiones previas (L298N + QTR-8A / QTR-8RC)
└── docs/                Esquemático y diagrama de la PCB
```

## Hardware (Reto Final)

| Componente      | Modelo                       |
|-----------------|------------------------------|
| Microcontrolador| ESP32                        |
| Sensor de línea | HY-S301 (8 canales analógicos) |
| Driver motores  | TB6612FNG                    |
| Módulo de inicio| Ja-Bots                      |

Los pines están documentados en la cabecera de cada script y en
[`reto_final/docs/`](reto_final/docs/).

## Uso

El proyecto se trabaja con la extensión **MicroPico** de VS Code.

1. Para probar un script, ábrelo y usa *Run current file on Pico*.
2. Para que el carrito arranque solo, sube `carrito_hy_s301.py` y un
   `main.py` que lo importe a la raíz del ESP32.
3. `reto2/reto2_bmp180.py` necesita `sh1106.py` en el ESP32 (en la raíz o
   en `/lib`).

Antes de la primera carrera, sigue los pasos de la cabecera de
`reto_final/carrito_hy_s301.py` (sentido de motores y calibración con
`reto_final/calibracion/calibrar_manual_hy_s301.py`).

El simulador de pista también funciona en el PC:

```bash
python3 reto_final/simulador_sensor.py
```

## Créditos

`reto2/sh1106.py` es el driver SH1106 para MicroPython (licencia MIT,
ver la cabecera del archivo).
