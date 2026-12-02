"""
Estabilizador de AgroIQ.

El video entrega varias imágenes por segundo, así que la misma palta
aparece muchas veces. Este módulo confirma la categoría de cada palta
una sola vez:

  1. ESPERANDO   -> no hay palta en la zona de inspección.
  2. OBSERVANDO  -> apareció una palta; se acumulan votos de varias imágenes.
  3. CONFIRMADA  -> se decidió la categoría (se emite UNA vez) y se espera
                    a que la palta salga de la zona antes de contar otra.
"""

from collections import Counter
from dataclasses import dataclass
from datetime import datetime

from procesamiento.categorias import Categoria

ESPERANDO = "ESPERANDO"
OBSERVANDO = "OBSERVANDO"
CONFIRMADA = "CONFIRMADA"


@dataclass
class Confirmacion:
    categoria: Categoria   # categoría ganadora por mayoría de votos
    confianza: float       # confianza promedio de los votos ganadores
    votos: int             # cuántos votos obtuvo la categoría ganadora
    total_votos: int       # cuántos votos se evaluaron
    fecha_hora: datetime   # momento de la confirmación


class Estabilizador:
    def __init__(self, frames_confirmacion=5, frames_ausencia=8):
        """
        frames_confirmacion: imágenes con palta necesarias para decidir.
        frames_ausencia: imágenes seguidas sin palta para considerar que salió.
        """
        self.frames_confirmacion = frames_confirmacion
        self.frames_ausencia = frames_ausencia
        self.estado = ESPERANDO
        self._votos = []
        self._ausencias = 0
        self.ultima = None     # última Confirmacion emitida

    @property
    def progreso(self):
        """Votos acumulados y necesarios, para mostrar 'Analizando 3/5'."""
        return len(self._votos), self.frames_confirmacion

    def actualizar(self, resultado):
        """
        Recibe el Resultado del clasificador (o None si no hay palta).
        Devuelve una Confirmacion SOLO en el momento en que se decide la
        categoría de una palta nueva; en cualquier otro caso devuelve None.
        """
        if resultado is None:
            return self._sin_palta()

        self._ausencias = 0

        if self.estado == ESPERANDO:
            self.estado = OBSERVANDO
            self._votos = [resultado]
            return None

        if self.estado == OBSERVANDO:
            self._votos.append(resultado)
            if len(self._votos) >= self.frames_confirmacion:
                return self._confirmar()
            return None

        # CONFIRMADA: la palta ya se contó y sigue en la zona
        return None

    def reiniciar(self):
        """Vuelve al estado inicial (por ejemplo, al abrir un lote nuevo)."""
        self.estado = ESPERANDO
        self._votos = []
        self._ausencias = 0

    # ------------------------------------------------------------
    # Lógica interna
    # ------------------------------------------------------------
    def _sin_palta(self):
        if self.estado == ESPERANDO:
            return None

        self._ausencias += 1
        if self._ausencias >= self.frames_ausencia:
            # La palta salió de la zona (antes o después de confirmarse)
            self.reiniciar()
        return None

    def _confirmar(self):
        conteo = Counter(v.categoria.clave for v in self._votos)
        clave_ganadora, votos = conteo.most_common(1)[0]
        ganadores = [v for v in self._votos if v.categoria.clave == clave_ganadora]

        self.ultima = Confirmacion(
            categoria=ganadores[0].categoria,
            confianza=sum(v.confianza for v in ganadores) / len(ganadores),
            votos=votos,
            total_votos=len(self._votos),
            fecha_hora=datetime.now(),
        )
        self.estado = CONFIRMADA
        self._votos = []
        return self.ultima