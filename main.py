"""
AgroIQ - Punto de entrada (captura + procesamiento).

Teclas:
  f   -> guardar la imagen actual en dataset/fotos
  r   -> reiniciar el conteo (lote nuevo)
  1-5 -> (solo modo demo) asignar una categoría manualmente
  q   -> salir
"""

import time
from collections import Counter
from datetime import datetime

import cv2
import numpy as np

from segregacion.segregador import Segregador

import config
from captura.camara import Camara
from procesamiento.categorias import CATEGORIAS, obtener
from procesamiento.clasificador import Clasificador, recortar_zona
from procesamiento.estabilizador import (
    CONFIRMADA, OBSERVANDO, Confirmacion, Estabilizador,
)

FUENTE = cv2.FONT_HERSHEY_SIMPLEX
BLANCO, AMARILLO, CIAN = (255, 255, 255), (0, 255, 255), (255, 255, 0)


# ------------------------------------------------------------
# Dibujo en pantalla
# ------------------------------------------------------------
def texto(imagen, mensaje, posicion, color=BLANCO, escala=0.6):
    """Texto con contorno negro, legible sobre cualquier fondo."""
    cv2.putText(imagen, mensaje, posicion, FUENTE, escala, (0, 0, 0), 4)
    cv2.putText(imagen, mensaje, posicion, FUENTE, escala, color, 2)


def dibujar_zona(imagen, estabilizador):
    """Dibuja la zona de inspección con un color y mensaje según el estado."""
    alto, ancho = imagen.shape[:2]
    lado = int(min(alto, ancho) * config.ZONA_INSPECCION)
    x1, y1 = (ancho - lado) // 2, (alto - lado) // 2

    if estabilizador.estado == OBSERVANDO:
        actual, total = estabilizador.progreso
        color, mensaje = AMARILLO, f"Analizando {actual}/{total}"
    elif estabilizador.estado == CONFIRMADA:
        color, mensaje = estabilizador.ultima.categoria.color, "Retire la palta"
    else:
        color, mensaje = BLANCO, "Enfoque el producto dentro del recuadro"

    cv2.rectangle(imagen, (x1, y1), (x1 + lado, y1 + lado), color, 2)
    texto(imagen, mensaje, (x1, y1 - 10), color)


def dibujar_deteccion(imagen, resultado, desplazamiento):
    """Dibuja la caja de la palta detectada sobre la imagen completa."""
    if resultado.caja is None:
        return
    ox, oy = desplazamiento
    x1, y1, x2, y2 = resultado.caja
    color = resultado.categoria.color
    cv2.rectangle(imagen, (x1 + ox, y1 + oy), (x2 + ox, y2 + oy), color, 2)
    texto(imagen, f"{resultado.categoria.nombre} {resultado.confianza:.0%}",
          (x1 + ox, y2 + oy + 20), color, 0.5)


def dibujar_panel(imagen, camara, conteo, ultima, ms_inferencia, modo_demo):
    """Panel de información en la esquina superior izquierda."""
    y = 25
    if modo_demo:
        texto(imagen, "MODO DEMO (teclas 1-5)", (10, y), AMARILLO)
        y += 30
    if config.MOSTRAR_FPS:
        info = f"FPS: {camara.fps:.1f}"
        if ms_inferencia is not None:
            info += f" | Inferencia: {ms_inferencia:.0f} ms"
        texto(imagen, info, (10, y), CIAN)
        y += 30

    if ultima is not None:
        c = ultima.categoria
        texto(imagen, f"Ultima: {c.nombre} ({ultima.confianza:.0%}) -> {c.destino}",
              (10, y), c.color)
        y += 30

    total = sum(conteo.values())
    merma = sum(conteo[k] for k, c in CATEGORIAS.items() if c.es_merma)
    porcentaje = merma / total * 100 if total else 0
    texto(imagen, f"Total: {total} | Merma: {merma} ({porcentaje:.0f}%)", (10, y))
    y += 25
    for clave, categoria in CATEGORIAS.items():
        texto(imagen, f"  {categoria.nombre}: {conteo[clave]}",
              (10, y), categoria.color, 0.5)
        y += 22


def pantalla_sin_video():
    imagen = np.zeros((480, 640, 3), dtype=np.uint8)
    texto(imagen, "Sin video: reconectando...", (110, 230), (0, 0, 255), 0.9)
    texto(imagen, f"Fuente: {config.CAMARA_FUENTE}", (20, 280), (200, 200, 200), 0.5)
    return imagen


# ------------------------------------------------------------
# Acciones
# ------------------------------------------------------------
def guardar_foto(imagen):
    """Guarda la imagen original (sin dibujos) con fecha y hora."""
    config.CARPETA_FOTOS.mkdir(parents=True, exist_ok=True)
    nombre = datetime.now().strftime("palta_%Y%m%d_%H%M%S_%f")[:-3] + ".jpg"
    ruta = config.CARPETA_FOTOS / nombre
    cv2.imwrite(str(ruta), imagen)
    return ruta


def cargar_clasificador():
    """Carga el modelo; si no existe o se fuerza el modo demo, devuelve None."""
    if config.MODO_DEMO:
        print("MODO DEMO activado en config.py")
        return None
    try:
        print(f"Cargando modelo {config.MODELO_RUTA.name} ...")
        return Clasificador(
            ruta_modelo=config.MODELO_RUTA,
            confianza_min=config.MODELO_CONFIANZA_MIN,
            tamano=config.MODELO_TAMANO,
            dispositivo=config.MODELO_DISPOSITIVO,
        )
    except FileNotFoundError as error:
        print(error)
        print("Iniciando en MODO DEMO: usa las teclas 1-5 para asignar categorías.")
        return None


def registrar(confirmacion, conteo, segregador):
    """Se ejecuta UNA vez por cada palta confirmada."""
    c = confirmacion.categoria
    conteo[c.clave] += 1
    tipo = "MERMA" if c.es_merma else "OPTIMA"
    print(f"[{confirmacion.fecha_hora:%H:%M:%S}] {c.nombre} "
          f"({confirmacion.confianza:.0%}, {confirmacion.votos}/{confirmacion.total_votos} votos)"
          f" -> {tipo} | destino: {c.destino}")

    # Segregación: M si es merma, O si es óptima
    segregador.enviar(c.es_merma)

    # Aquí se conectará después el backend


# ------------------------------------------------------------
# Programa principal
# ------------------------------------------------------------
def main():
    clasificador = cargar_clasificador()
    modo_demo = clasificador is None
    estabilizador = Estabilizador(
        frames_confirmacion=config.ESTAB_FRAMES_CONFIRMACION,
        frames_ausencia=config.ESTAB_FRAMES_AUSENCIA,
    )
    conteo = Counter()
    ms_inferencia = None

    segregador = Segregador(
        puerto=config.ARDUINO_PUERTO,
        baudios=config.ARDUINO_BAUDIOS,
        timeout_listo=config.ARDUINO_TIMEOUT_LISTO,
        habilitado=config.SEGREGACION_HABILITADA,
    )
    segregador.conectar()

    camara = Camara(
        fuente=config.CAMARA_FUENTE,
        reintento_seg=config.CAMARA_REINTENTO_SEG,
        timeout_ms=config.CAMARA_TIMEOUT_MS,
    )
    camara.iniciar()
    cv2.namedWindow(config.VENTANA_NOMBRE, cv2.WINDOW_NORMAL)
    print(f"Conectando a {config.CAMARA_FUENTE} ...")

    try:
        while True:
            ok, frame = camara.leer()
            confirmacion = None

            if ok:
                vista = frame.copy()

                # Procesamiento: clasificar solo la zona de inspección
                if clasificador is not None:
                    recorte, desplazamiento = recortar_zona(frame, config.ZONA_INSPECCION)
                    resultado = clasificador.clasificar(recorte)
                    confirmacion = estabilizador.actualizar(resultado)
                    if resultado is not None:
                        ms_inferencia = resultado.tiempo_ms
                        dibujar_deteccion(vista, resultado, desplazamiento)

                dibujar_zona(vista, estabilizador)
                dibujar_panel(vista, camara, conteo, estabilizador.ultima,
                              ms_inferencia, modo_demo)
            else:
                vista = pantalla_sin_video()

            cv2.imshow(config.VENTANA_NOMBRE, vista)
            tecla = cv2.waitKey(15) & 0xFF
            caracter = chr(tecla) if tecla != 255 else ""

            # Salir con la tecla o al cerrar la ventana
            if caracter == config.TECLA_SALIR:
                break
            if cv2.getWindowProperty(config.VENTANA_NOMBRE, cv2.WND_PROP_VISIBLE) < 1:
                break

            if caracter == config.TECLA_FOTO and ok:
                print(f"Foto guardada: {guardar_foto(frame).name}")

            if caracter == config.TECLA_REINICIAR:
                conteo.clear()
                estabilizador.reiniciar()
                estabilizador.ultima = None
                print("Conteo reiniciado (lote nuevo)")

            # Modo demo: la tecla simula la confirmación de una palta
            if modo_demo and caracter in config.TECLAS_DEMO:
                categoria = obtener(config.TECLAS_DEMO[caracter])
                confirmacion = Confirmacion(categoria, 1.0, 1, 1, datetime.now())
                estabilizador.ultima = confirmacion

            if confirmacion is not None:
                registrar(confirmacion, conteo, segregador)

    finally:
        camara.detener()
        segregador.cerrar()
        cv2.destroyAllWindows()
        print(f"Programa finalizado. Total de paltas: {sum(conteo.values())}")


if __name__ == "__main__":
    main()