"""
Clasificador de AgroIQ.

Carga el modelo YOLO entrenado y clasifica una imagen en una de las
5 categorías definidas en categorias.py. Funciona con modelos de
detección (cajas) y también de clasificación (imagen completa).
"""

import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from ultralytics import YOLO

from procesamiento.categorias import Categoria, obtener


@dataclass
class Resultado:
    categoria: Categoria     # categoría detectada
    confianza: float         # entre 0 y 1
    caja: tuple | None       # (x1, y1, x2, y2) en la imagen analizada; None si el modelo es de clasificación
    tiempo_ms: float         # tiempo de inferencia en milisegundos


def recortar_zona(imagen, fraccion):
    """
    Recorta el cuadrado central (zona de inspección) de la imagen.
    Devuelve el recorte y la posición (x1, y1) de su esquina superior
    izquierda, para poder dibujar los resultados sobre la imagen completa.
    """
    alto, ancho = imagen.shape[:2]
    lado = int(min(alto, ancho) * fraccion)
    x1, y1 = (ancho - lado) // 2, (alto - lado) // 2
    return imagen[y1:y1 + lado, x1:x1 + lado], (x1, y1)


class Clasificador:
    def __init__(self, ruta_modelo, confianza_min=0.5, tamano=640, dispositivo=None):
        """
        ruta_modelo: archivo .pt entrenado (ej. modelos/best.pt).
        confianza_min: confianza mínima para aceptar una detección.
        tamano: tamaño de imagen con el que se entrenó el modelo.
        dispositivo: "cpu", "0" (GPU) o None para que Ultralytics elija.
        """
        ruta = Path(ruta_modelo)
        if not ruta.exists():
            raise FileNotFoundError(
                f"No se encontró el modelo en '{ruta}'. "
                "Copia el best.pt entrenado en la carpeta modelos/."
            )

        self.modelo = YOLO(str(ruta))
        self.confianza_min = confianza_min
        self.tamano = tamano
        self.dispositivo = dispositivo
        self.version = ruta.name   # se registra con cada resultado

        # Advertir si el modelo tiene clases que no están en categorias.py
        desconocidas = [n for n in self.modelo.names.values() if obtener(n) is None]
        if desconocidas:
            print(f"[Clasificador] Advertencia: clases sin categoría definida: {desconocidas}")

        # Calentamiento: la primera inferencia siempre es lenta
        self.clasificar(np.zeros((tamano, tamano, 3), dtype=np.uint8))

    def clasificar(self, imagen):
        """
        Clasifica una imagen. Devuelve un Resultado con la categoría de
        mayor confianza, o None si no hay ninguna palta con confianza suficiente.
        """
        inicio = time.perf_counter()
        r = self.modelo.predict(
            source=imagen,
            conf=self.confianza_min,
            imgsz=self.tamano,
            device=self.dispositivo,
            verbose=False,
        )[0]
        tiempo_ms = (time.perf_counter() - inicio) * 1000

        # Modelo de clasificación (imagen completa)
        if r.probs is not None:
            confianza = float(r.probs.top1conf)
            categoria = obtener(r.names[int(r.probs.top1)])
            if categoria is None or confianza < self.confianza_min:
                return None
            return Resultado(categoria, confianza, None, tiempo_ms)

        # Modelo de detección (cajas): se toma la de mayor confianza
        if r.boxes is None or len(r.boxes) == 0:
            return None

        mejor = None
        for clase, conf, caja in zip(r.boxes.cls.tolist(),
                                     r.boxes.conf.tolist(),
                                     r.boxes.xyxy.tolist()):
            categoria = obtener(r.names[int(clase)])
            if categoria is None:
                continue
            if mejor is None or conf > mejor.confianza:
                mejor = Resultado(categoria, float(conf),
                                  tuple(int(v) for v in caja), tiempo_ms)
        return mejor