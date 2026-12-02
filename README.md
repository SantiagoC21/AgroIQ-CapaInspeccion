# AgroIQ Edge — Estación de inspección

Prototipo funcional de la **estación de inspección edge** de AgroIQ, un sistema de visión artificial que clasifica la merma de palta Hass y simula su segregación física.

La estación captura video desde una cámara IP (celular o tablet), clasifica cada palta con un modelo YOLO, confirma una única decisión por palta y envía la orden de segregación a un circuito Arduino con servomotor.

> **Alcance:** prototipo académico desarrollado para una feria universitaria de proyectos (UNI). Implementa en una laptop la capa edge de la arquitectura propuesta; en el diseño completo esta capa corre en un dispositivo embebido (Jetson Orin Nano).

---

## Tabla de contenidos

- [Arquitectura](#arquitectura)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Requisitos](#requisitos)
- [Instalación](#instalación)
- [Configuración](#configuración)
- [Uso](#uso)
- [Capas del sistema](#capas-del-sistema)
- [Protocolo serial](#protocolo-serial)
- [Circuito de segregación](#circuito-de-segregación)
- [Integración con el backend](#integración-con-el-backend)
- [Solución de problemas](#solución-de-problemas)
- [Limitaciones](#limitaciones)
- [Créditos](#créditos)

---

## Arquitectura

```
┌──────────────┐  Wi-Fi   ┌──────────────────────────────────────────────┐  USB   ┌──────────────┐
│ Cámara IP    │ ───────► │                 Laptop (Python)              │ ─────► │   Arduino    │
│ (IP Webcam)  │  MJPEG   │                                              │ serial │ Servo + LEDs │
└──────────────┘          │  Captura ──► Procesamiento ──► Segregación   │        └──────────────┘
                          │  (OpenCV)    (YOLO + estabilizador) (pyserial)│
                          │                    │                         │
                          │                    ▼                         │
                          │             registrar()  ──► Backend (local) │
                          └──────────────────────────────────────────────┘
```

| Capa | Responsabilidad | Tecnología |
|---|---|---|
| **Captura** | Leer el video de la cámara IP sin retraso acumulado y reconectar ante cortes | OpenCV (FFMPEG), `threading` |
| **Procesamiento** | Clasificar la palta en la zona de inspección y confirmar una decisión por palta | Ultralytics YOLO, PyTorch |
| **Segregación simulada** | Desviar la merma con un servomotor y señalizar con LEDs | Arduino (C++), pyserial |

---

## Estructura del proyecto

```
agroiq-edge/
├── captura/
│   ├── __init__.py
│   └── camara.py            # Lector de cámara en hilo con reconexión automática
├── procesamiento/
│   ├── __init__.py
│   ├── categorias.py        # Categorías de merma, destino de valorización y colores
│   ├── clasificador.py      # Inferencia YOLO (clasificación o detección)
│   └── estabilizador.py     # Máquina de estados: una decisión por palta
├── segregacion/
│   ├── __init__.py
│   └── segregador.py        # Comunicación serial con el Arduino
├── arduino/
│   └── segregador/
│       └── segregador.ino   # Firmware: servo + LEDs
├── modelos/
│   └── best.pt              # Modelo entrenado (no incluido en el repositorio)
├── dataset/
│   └── fotos/               # Capturas guardadas con la tecla F
├── config.py                # Parámetros del sistema
├── main.py                  # Punto de entrada
└── requirements.txt
```

---

## Requisitos

### Hardware

| Componente | Detalle |
|---|---|
| Computadora | Windows 10/11. GPU NVIDIA opcional (acelera la inferencia) |
| Cámara | Celular o tablet Android con la app **IP Webcam**, en la misma red Wi-Fi |
| Microcontrolador | Arduino UNO o compatible (probado con UNO+WiFi R3 ATmega328P + ESP8266, CH340G) |
| Actuador | Servomotor SG90 |
| Señalización | LED rojo, LED verde y resistencias de 120–220 Ω |
| Otros | Protoboard, cables dupont, cable USB. Recomendado: capacitor de 470–1000 µF |

### Software

- Python 3.10 o superior
- Arduino IDE 2.x
- Driver **CH340** (solo para placas con ese chip USB)

---

## Instalación

### 1. Clonar el proyecto y crear el entorno virtual

```powershell
git clone <url-del-repositorio>
cd agroiq-edge
python -m venv venv
venv\Scripts\Activate.ps1
```

### 2. Instalar dependencias

```powershell
pip install -r requirements.txt
```

| Librería | Uso |
|---|---|
| `opencv-python` | Captura de video y dibujo en pantalla |
| `ultralytics` | Inferencia YOLO (instala PyTorch automáticamente) |
| `pyserial` | Comunicación USB con el Arduino |

### 3. (Opcional) Habilitar la GPU NVIDIA

Por defecto se instala PyTorch para CPU. Para usar la GPU, reemplázalo por la variante CUDA indicada en [pytorch.org](https://pytorch.org/get-started/locally/):

```powershell
pip uninstall -y torch torchvision
pip install torch torchvision --index-url https://download.pytorch.org/whl/cuXXX
```

Verificación:

```powershell
python -c "import torch; print(torch.__version__, torch.cuda.is_available())"
```

### 4. Cargar el firmware en el Arduino

1. Abrir `arduino/segregador/segregador.ino` en Arduino IDE.
2. Seleccionar la placa **Arduino Uno** y el puerto COM correspondiente.
3. Cargar el programa.
4. Verificar en el Monitor Serie (9600 baudios) que aparezca `LISTO`.

> **Placas UNO+WiFi (ATmega328P + ESP8266):** los interruptores DIP deben estar en **3 y 4 en ON** y el resto en OFF (conexión USB ↔ ATmega328P). Deben mantenerse así durante la ejecución, porque Python usa el mismo enlace USB.

### 5. Colocar el modelo

Copiar el modelo entrenado en `modelos/best.pt`. Si no existe, el sistema arranca automáticamente en **modo demo**.

---

## Configuración

Todos los parámetros están en `config.py`.

| Parámetro | Descripción | Valor por defecto |
|---|---|---|
| `CAMARA_FUENTE` | URL del stream de IP Webcam (o índice de cámara local) | `http://<ip>:8080/video` |
| `CAMARA_REINTENTO_SEG` | Espera entre intentos de reconexión | `2.0` |
| `CAMARA_TIMEOUT_MS` | Tiempo máximo de apertura/lectura del stream | `5000` |
| `MODELO_RUTA` | Ruta del modelo YOLO | `modelos/best.pt` |
| `MODELO_CONFIANZA_MIN` | Confianza mínima para aceptar una predicción | `0.5` |
| `MODELO_TAMANO` | Tamaño de imagen de inferencia (igual al de entrenamiento) | `640` |
| `MODELO_DISPOSITIVO` | `None` (automático), `"cpu"` o `0` (GPU) | `None` |
| `MODO_DEMO` | Simula clasificaciones con el teclado, sin modelo | `False` |
| `ESTAB_FRAMES_CONFIRMACION` | Frames consecutivos para confirmar una palta | `5` |
| `ESTAB_FRAMES_AUSENCIA` | Frames sin detección para dar por retirada la palta | `8` |
| `SEGREGACION_HABILITADA` | Activa o desactiva el Arduino | `True` |
| `ARDUINO_PUERTO` | Puerto serial del Arduino | `COM6` |
| `ARDUINO_BAUDIOS` | Velocidad serial (debe coincidir con el firmware) | `9600` |
| `ZONA_INSPECCION` | Fracción del frame usada como zona de inspección | `0.6` |

**Obtener la URL de la cámara:** abrir IP Webcam → *Iniciar servidor*. La app muestra la IP (por ejemplo `http://192.168.0.9:8080`); la URL del stream es esa dirección seguida de `/video`.

**Obtener el puerto del Arduino:** *Administrador de dispositivos* → *Puertos (COM y LPT)*.

> Para reducir la latencia del video, configurar IP Webcam a **640×480** y calidad de **50–60 %**.

---

## Uso

```powershell
venv\Scripts\Activate.ps1
python main.py
```

### Controles

| Tecla | Acción |
|---|---|
| `Q` | Salir |
| `F` | Guardar el frame actual en `dataset/fotos/` |
| `R` | Reiniciar contadores y estabilizador |
| `1`–`4` | *(Solo modo demo)* Simular la clasificación de una palta |

### Modo demo

Permite probar captura, interfaz y segregación sin modelo entrenado. Activar con `MODO_DEMO = True` o retirando `modelos/best.pt`.

| Tecla | Categoría simulada | Resultado en el Arduino |
|---|---|---|
| `1` | Daño de piel | Servo + LED rojo |
| `2` | Daño mecánico | Servo + LED rojo |
| `3` | Asfixia | Servo + LED rojo |
| `4` | Óptima | LED verde |

---

## Capas del sistema

### Captura (`captura/camara.py`)

La clase `Camara` lee el stream en un **hilo independiente** y conserva solo el frame más reciente. Así el procesamiento siempre trabaja sobre la imagen actual y no se acumula retraso aunque la inferencia sea más lenta que la cámara.

- Backend FFMPEG con timeouts de apertura y lectura.
- Búfer interno de 1 frame.
- Reconexión automática ante pérdida de señal.
- Medición de FPS.
- Uso como gestor de contexto (`with Camara(...) as cam:`).

```python
camara = Camara(config.CAMARA_FUENTE)
camara.iniciar()
ok, frame = camara.leer()
camara.detener()
```

### Procesamiento (`procesamiento/`)

**Categorías (`categorias.py`).** Define cada clase del modelo, si es merma y su destino de valorización:

| Clave | Nombre | ¿Merma? | Destino |
|---|---|---|---|
| `dano_piel` | Daño de piel | Sí | Congelado |
| `dano_mecanico` | Daño mecánico | Sí | Aceite |
| `asfixia` | Asfixia | Sí | Aceite *(provisional)* |
| `optima` | Óptima | No | Fresca de segunda |

> Las claves deben coincidir exactamente con la lista `names` del `data.yaml` usado para entrenar el modelo.

**Clasificador (`clasificador.py`).** Ejecuta la inferencia YOLO sobre la zona de inspección (recorte centrado del frame). Admite modelos de **clasificación** (`probs`) y de **detección** (`boxes`); en detección conserva la caja de mayor confianza. Al iniciar valida que el modelo exista, advierte sobre clases sin categoría y realiza una inferencia de calentamiento.

**Estabilizador (`estabilizador.py`).** Evita que una misma palta genere varias órdenes. Funciona como máquina de estados:

```
ESPERANDO ──(detección)──► OBSERVANDO ──(N frames, voto mayoritario)──► CONFIRMADA
    ▲                                                                       │
    └──────────────────────(M frames sin detección)─────────────────────────┘
```

Cada palta produce **una sola** confirmación, con la categoría ganadora y la confianza promedio de sus votos.

### Segregación simulada (`segregacion/segregador.py` + firmware)

La clase `Segregador` abre el puerto serial, espera la señal `LISTO` del Arduino y envía un comando por cada palta confirmada. El envío no bloquea el bucle de video. Si el Arduino no responde al iniciar, el sistema continúa sin segregación física.

El firmware recibe el comando y:

- **Merma (`M`):** enciende el LED rojo, gira el servo 90° para desviar, espera, regresa a 0° y apaga el LED.
- **Óptima (`O`):** enciende el LED verde durante 0.8 s.

---

## Protocolo serial

Comunicación a **9600 baudios**, un carácter por comando.

| Dirección | Mensaje | Significado |
|---|---|---|
| Arduino → PC | `LISTO` | Firmware iniciado |
| PC → Arduino | `M` | Palta de merma: activar desvío |
| PC → Arduino | `O` | Palta óptima: dejar pasar |
| Arduino → PC | `OK M` / `OK O` | Comando ejecutado |
| Arduino → PC | `ERROR: comando desconocido X` | Carácter no reconocido |

El firmware no distingue mayúsculas de minúsculas e ignora `\n`, `\r` y espacios, por lo que puede probarse manualmente desde el Monitor Serie.

---

## Circuito de segregación

| Componente | Pin Arduino | Conexión |
|---|---|---|
| Servo SG90: señal (naranja) | D9 | Directo |
| Servo SG90: alimentación (rojo) | 5V | Directo |
| Servo SG90: tierra (café) | GND | Directo |
| LED rojo (merma) | D7 | Ánodo → D7; cátodo → resistencia → GND |
| LED verde (óptima) | D6 | Ánodo → D6; cátodo → resistencia → GND |

Pines reservados: **D0 y D1** (comunicación serial con la PC).

> **Recomendado:** colocar un capacitor electrolítico de 470–1000 µF entre el + y el − del servo (pata negativa al −) para absorber el pico de corriente al moverse.

---

## Integración con el backend

El punto de integración con el backend es la función `registrar()` de `main.py`, que se ejecuta **una vez por palta confirmada**. Allí se dispone de:

| Dato | Origen |
|---|---|
| Categoría | `confirmacion.categoria` |
| ¿Es merma? / destino | `obtener(confirmacion.categoria)` |
| Confianza promedio | `confirmacion.confianza` |
| Votos (ganadores / totales) | `confirmacion.votos`, `confirmacion.total_votos` |
| Fecha y hora | `confirmacion.fecha_hora` |

El envío al backend (endpoint, formato y manejo de fallos de red) queda pendiente de definir con el equipo de backend.

---

## Solución de problemas

| Síntoma | Causa probable | Solución |
|---|---|---|
| `No se pudo abrir la cámara` | URL incorrecta o redes distintas | Verificar la IP en IP Webcam y que PC y celular estén en el mismo Wi-Fi |
| Video con retraso, avisos `[mjpeg] overread` | Resolución del stream demasiado alta | Bajar IP Webcam a 640×480 y calidad 50–60 % |
| `ModuleNotFoundError: segregacion...` | Falta un archivo o tiene extensión oculta `.txt` | Revisar los archivos con `Get-ChildItem segregacion` |
| El Arduino no aparece en Windows | Falta el driver CH340 o DIP mal configurado | Instalar el driver CH340 y colocar DIP 3 y 4 en ON |
| `PermissionError: Acceso denegado` en el puerto | Monitor Serie abierto u otro programa usando el puerto | Cerrar el Monitor Serie de Arduino IDE |
| El Arduino se desconecta al mover el servo | Pico de corriente del servo | Capacitor de 470–1000 µF, reducir el ángulo de desvío o alimentar el servo con 5 V externos (tierra común) |
| El modelo no reconoce una clase | Nombres distintos entre `data.yaml` y `categorias.py` | Igualar las claves de `CATEGORIAS` con `names` |

---

## Limitaciones

- Prototipo académico: no está validado en una línea de empaque real.
- La segregación es **simulada** (servo y LEDs); no desvía fruta físicamente.
- El modelo del MVP reconoce 3 tipos de merma; las categorías *calibre pequeño* y *plagas* del diseño completo no están incluidas.
- Solo se evalúa la superficie externa de la fruta; los defectos internos no son detectables con esta cámara.
- La exactitud depende de que la iluminación y el fondo se parezcan a los del entrenamiento.

---

## Créditos

- **Dataset base:** *Avocado Defect Detection*, Roboflow Universe (workspace `neurantechno-1yd1n`), licencia CC BY 4.0.
- **Referencia de defectos:** Hass Avocado Board, *Manual de Calidad del Aguacate*, sección 7: Defectos comunes de la fruta.
- Proyecto **AgroIQ**, Universidad Nacional de Ingeniería (UNI), Lima, Perú.
