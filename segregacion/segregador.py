"""
Segregación de AgroIQ.

Se comunica con el Arduino por el puerto USB y le envía una letra
por cada palta confirmada:
  M -> merma   (LED rojo + servo)
  O -> óptima  (LED verde)

Si el Arduino no está conectado, el sistema sigue funcionando sin él.
"""

import time

import serial
from serial import SerialException


class Segregador:
    def __init__(self, puerto, baudios=9600, timeout_listo=5.0, habilitado=True):
        """
        puerto: puerto del Arduino (ej. "COM6" en Windows).
        baudios: debe coincidir con Serial.begin() del Arduino (9600).
        timeout_listo: segundos de espera para recibir "LISTO" al conectar.
        habilitado: False para usar el sistema sin Arduino.
        """
        self.puerto = puerto
        self.baudios = baudios
        self.timeout_listo = timeout_listo
        self.habilitado = habilitado
        self.conectado = False
        self._serial = None

    def conectar(self):
        """Abre el puerto y espera a que el Arduino envíe LISTO."""
        if not self.habilitado:
            print("[Segregador] Deshabilitado en config.py")
            return False

        try:
            self._serial = serial.Serial(self.puerto, self.baudios, timeout=0.1)
        except SerialException as error:
            print(f"[Segregador] No se pudo abrir {self.puerto}: {error}")
            print("[Segregador] Se continúa sin Arduino.")
            return False

        # Al abrir el puerto, el Arduino se reinicia y envía LISTO al arrancar
        limite = time.time() + self.timeout_listo
        while time.time() < limite:
            if self._leer_linea() == "LISTO":
                self.conectado = True
                print(f"[Segregador] Arduino listo en {self.puerto}")
                return True

        # El puerto está abierto aunque no llegó LISTO: se intenta enviar igual
        print(f"[Segregador] El Arduino no respondió LISTO en {self.timeout_listo:.0f} s; "
              "revisa que el programa esté cargado.")
        self.conectado = True
        return True

    def enviar(self, es_merma):
        """Envía M (merma) u O (óptima). No espera a que el servo termine."""
        if not self.conectado:
            return False

        self._mostrar_respuestas()
        comando = b"M" if es_merma else b"O"
        try:
            self._serial.write(comando)
            self._serial.flush()
            return True
        except SerialException as error:
            print(f"[Segregador] Error al enviar ({error}). Se desactiva el Arduino.")
            self.cerrar()
            return False

    def cerrar(self):
        """Cierra el puerto."""
        self.conectado = False
        if self._serial is not None:
            try:
                self._serial.close()
            except SerialException:
                pass
            self._serial = None

    # ------------------------------------------------------------
    # Lógica interna
    # ------------------------------------------------------------
    def _leer_linea(self):
        try:
            return self._serial.readline().decode("utf-8", errors="ignore").strip()
        except SerialException:
            return ""

    def _mostrar_respuestas(self):
        """Muestra en consola lo que respondió el Arduino (OK M, OK O...)."""
        try:
            while self._serial is not None and self._serial.in_waiting:
                linea = self._leer_linea()
                if linea:
                    print(f"[Arduino] {linea}")
        except SerialException:
            pass