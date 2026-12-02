"""
Capa de captura de AgroIQ.

Lee el video de la cámara del celular (IP Webcam o DroidCam) y entrega
siempre la imagen más reciente. Si la conexión se corta, reintenta
automáticamente sin detener el programa.
"""

import threading
import time

import cv2


class Camara:
    def __init__(self, fuente, reintento_seg=2.0, timeout_ms=5000):
        """
        fuente: URL del video (ej. "http://192.168.1.10:8080/video")
                o índice de una webcam local (ej. 0).
        reintento_seg: segundos de espera entre intentos de reconexión.
        timeout_ms: tiempo máximo para conectar o leer antes de considerar
                    que se perdió la conexión.
        """
        self.fuente = int(fuente) if str(fuente).isdigit() else fuente
        self.reintento_seg = reintento_seg
        self.timeout_ms = timeout_ms

        self.conectada = False
        self.fps = 0.0

        self._cap = None
        self._frame = None
        self._lock = threading.Lock()
        self._activo = False
        self._hilo = None

    # ------------------------------------------------------------
    # API pública (lo que usarán main.py y el procesamiento)
    # ------------------------------------------------------------
    def iniciar(self):
        """Inicia la lectura del video en segundo plano."""
        if self._activo:
            return
        self._activo = True
        self._hilo = threading.Thread(target=self._bucle_lectura, daemon=True)
        self._hilo.start()

    def leer(self):
        """
        Devuelve (True, imagen) con la imagen más reciente,
        o (False, None) si todavía no hay video o se perdió la conexión.
        """
        with self._lock:
            if self._frame is None:
                return False, None
            return True, self._frame.copy()

    def detener(self):
        """Detiene la lectura y libera la cámara."""
        self._activo = False
        if self._hilo is not None:
            self._hilo.join(timeout=self.reintento_seg + 1)
        self._desconectar()

    # Permite usar la clase con "with Camara(...) as cam:"
    def __enter__(self):
        self.iniciar()
        return self

    def __exit__(self, *args):
        self.detener()

    # ------------------------------------------------------------
    # Lógica interna
    # ------------------------------------------------------------
    def _conectar(self):
        if isinstance(self.fuente, str):
            # Cámara por red: se usa FFMPEG con límites de tiempo,
            # para que una conexión caída no congele el programa
            cap = cv2.VideoCapture(
                self.fuente,
                cv2.CAP_FFMPEG,
                [
                    cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, self.timeout_ms,
                    cv2.CAP_PROP_READ_TIMEOUT_MSEC, self.timeout_ms,
                ],
            )
        else:
            # Webcam local (útil para probar sin el celular)
            cap = cv2.VideoCapture(self.fuente)

        if not cap.isOpened():
            cap.release()
            return False

        # Guardar solo la imagen más reciente reduce el retraso del video
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self._cap = cap
        self.conectada = True
        return True

    def _desconectar(self):
        self.conectada = False
        self.fps = 0.0
        with self._lock:
            self._frame = None
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def _bucle_lectura(self):
        contador, inicio = 0, time.time()

        while self._activo:
            # 1. Si no hay conexión, intentar conectar
            if not self.conectada:
                if not self._conectar():
                    time.sleep(self.reintento_seg)
                    continue

            # 2. Leer la siguiente imagen
            ok, frame = self._cap.read()
            if not ok or frame is None:
                # Se perdió la conexión: liberar y reintentar
                self._desconectar()
                time.sleep(self.reintento_seg)
                continue

            # 3. Guardar la imagen más reciente
            with self._lock:
                self._frame = frame

            # 4. Calcular las imágenes por segundo recibidas
            contador += 1
            transcurrido = time.time() - inicio
            if transcurrido >= 1.0:
                self.fps = contador / transcurrido
                contador, inicio = 0, time.time()