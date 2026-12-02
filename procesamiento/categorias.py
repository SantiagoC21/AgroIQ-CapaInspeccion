"""
Categorias de clasificacion de AgroIQ (version MVP).

Las claves deben coincidir EXACTAMENTE con la lista 'names' del data.yaml
usado para entrenar el modelo.

Dataset: Avocado Defect Detection (Roboflow Universe, CC BY 4.0)
  Black or Brown Spots -> dano_piel
  Good                 -> optima
  Physical Damage      -> dano_mecanico
  Suffocation          -> asfixia
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Categoria:
    clave: str        # nombre de la clase en el modelo
    nombre: str       # texto que se muestra en pantalla (sin tildes ni ñ)
    es_merma: bool    # True -> el Arduino recibe 'M'; False -> 'O'
    destino: str      # destino de valorizacion segun el articulo
    color: tuple      # color BGR para dibujar en OpenCV


CATEGORIAS = {
    "dano_piel": Categoria(
        clave="dano_piel",
        nombre="Dano de piel",
        es_merma=True,
        destino="Congelado",
        color=(0, 215, 255),      # amarillo
    ),
    "dano_mecanico": Categoria(
        clave="dano_mecanico",
        nombre="Dano mecanico",
        es_merma=True,
        destino="Aceite",
        color=(0, 0, 255),        # rojo
    ),
    "asfixia": Categoria(
        clave="asfixia",
        nombre="Asfixia",
        es_merma=True,
        destino="Aceite",         # PROVISIONAL: confirmar revisando las fotos de la clase
        color=(128, 0, 128),      # morado
    ),
    "optima": Categoria(
        clave="optima",
        nombre="Optima",
        es_merma=False,
        destino="Fresca de segunda",
        color=(0, 200, 0),        # verde
    ),
}


def obtener(clave: str) -> Categoria:
    """Devuelve la categoria de una clase del modelo."""
    if clave not in CATEGORIAS:
        raise KeyError(
            f"La clase '{clave}' no existe en CATEGORIAS. "
            f"Revisa que coincida con 'names' del data.yaml. "
            f"Claves validas: {list(CATEGORIAS)}"
        )
    return CATEGORIAS[clave]