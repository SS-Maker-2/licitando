import logging
logger = logging.getLogger(__name__)

PALABRAS_INCLUIR = [
    "señaletica",
    "señalética",
    "señaleticas",
    "señaléticas",
    "letrero",
    "letreros",
    "señalizacion",
]

PALABRAS_EXCLUIR = [
    "software", "capacitacion", "consultoria",
    "reloj", "cuaderno", "computador", "notebook",
    "impresora", "farmacia", "medicamento", "alimento",
    "aseo", "limpieza", "transporte escolar",
    "combustible", "compactador", "compactadora",
]

def licitacion_es_relevante(licitacion, config):
    """Solo busca en el NOMBRE de la licitación"""
    nombre = (licitacion.get("nombre") or "").lower()
    if not nombre:
        return False
    excluir_lista = config.get('palabras_excluir', PALABRAS_EXCLUIR)
    incluir_lista = config.get('palabras_clave', PALABRAS_INCLUIR)
    for excluir in excluir_lista:
        if excluir in nombre:
            logger.debug(f"Excluida por '{excluir}': {nombre[:60]}")
            return False
    for incluir in incluir_lista:
        if incluir in nombre:
            logger.info(f"Relevante por '{incluir}': {nombre[:60]}")
            return True
    return False
