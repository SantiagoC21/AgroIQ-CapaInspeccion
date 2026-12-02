"""
Configuración de AgroIQ.

Edita este archivo para adaptar el sistema al lugar donde se ejecuta.
No es necesario tocar el resto del código.
"""

from pathlib import Path

# ------------------------------------------------------------
# Rutas del proyecto
# ------------------------------------------------------------
RAIZ = Path(__file__).resolve().parent

# ------------------------------------------------------------
# Cámara (capa de captura)
# ------------------------------------------------------------
# IP Webcam -> "http://IP_DEL_CELULAR:8080/video"
# DroidCam  -> "http://IP_DEL_CELULAR:4747/video"
# Webcam de la laptop -> 0
CAMARA_FUENTE = "http://192.168.0.9:8080/video"
CAMARA_REINTENTO_SEG = 2.0
CAMARA_TIMEOUT_MS = 5000

# ------------------------------------------------------------
# Modelo (capa de procesamiento)
# ------------------------------------------------------------
MODELO_RUTA = RAIZ / "modelos" / "best.pt"
MODELO_CONFIANZA_MIN = 0.5     # confianza mínima para aceptar una detección
MODELO_TAMANO = 640            # tamaño de imagen usado al entrenar
MODELO_DISPOSITIVO = None      # None: automático | "cpu" | "0" (GPU)

# Modo demo: las categorías se asignan con el teclado, sin modelo.
# Se activa solo si no existe el modelo, o forzándolo con True.
MODO_DEMO = True
TECLAS_DEMO = {"1": "dano_piel", "2": "dano_mecanico", "3": "asfixia", "4": "optima"}

# ------------------------------------------------------------
# Estabilizador (contar cada palta una sola vez)
# ------------------------------------------------------------
ESTAB_FRAMES_CONFIRMACION = 5  # imágenes con palta necesarias para decidir
ESTAB_FRAMES_AUSENCIA = 8      # imágenes sin palta para considerar que salió

# ------------------------------------------------------------
# Ventana de visualización
# ------------------------------------------------------------
VENTANA_NOMBRE = "AgroIQ"
MOSTRAR_FPS = True
ZONA_INSPECCION = 0.6          # fracción del lado menor de la imagen

# ------------------------------------------------------------
# Teclas
# ------------------------------------------------------------
TECLA_SALIR = "q"
TECLA_FOTO = "f"
TECLA_REINICIAR = "r"          # reinicia el conteo (lote nuevo)

# ------------------------------------------------------------
# Fotos para el dataset
# ------------------------------------------------------------
CARPETA_FOTOS = RAIZ / "dataset" / "fotos"


# ------------------------------------------------------------
# Segregación (Arduino)
# ------------------------------------------------------------
SEGREGACION_HABILITADA = True  # False para usar el sistema sin Arduino
ARDUINO_PUERTO = "COM6"        # el que muestra el Arduino IDE abajo a la derecha
ARDUINO_BAUDIOS = 9600         # igual que Serial.begin() en el .ino
ARDUINO_TIMEOUT_LISTO = 5.0    # segundos de espera al conectar