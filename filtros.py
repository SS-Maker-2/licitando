import re

SINONIMOS_SENALETICA = [
    "señaletica", "señalética", "señal", "señales",
    "letrero", "letreros", "cartel", "carteles",
    "rotulo", "rótulo", "rotulos", "rótulos",
    "vinilo", "vinilos", "impresion", "impresión",
    "banner", "banners", "pendón", "pendon",
    "placa", "placas", "indicador", "indicadores",
    "totem", "tótem", "directorio", "directorios",
    "señalizacion", "señalización", "vial", "tránsito",
    "demarcacion", "demarcación", "cartelería", "carteleteria"
]

def normalizar(texto):
    """Normaliza texto: minúsculas, sin tildes"""
    if not texto:
        return ""
    texto = texto.lower()
    reemplazos = {
        'á': 'a', 'é': 'e', 'í': 'i', 'ó': 'o', 'ú': 'u',
        'ü': 'u', 'ñ': 'n'
    }
    for origen, destino in reemplazos.items():
        texto = texto.replace(origen, destino)
    return texto

def licitacion_es_relevante(licitacion, config):
    """
    Determina si una licitación es relevante según la configuración del usuario.
    Retorna True si debe enviarse alerta.
    """
    nombre = normalizar(licitacion.get('nombre', ''))
    organismo = normalizar(licitacion.get('organismo', ''))
    texto_completo = f"{nombre} {organismo}"
    
    # --- 1. Palabras clave del usuario (config.json) ---
    palabras_usuario = config.get('palabras_clave', [])
    for palabra in palabras_usuario:
        if normalizar(palabra) in texto_completo:
            return True
    
    # --- 2. Sinónimos de señalética (siempre activos si incluye señalética) ---
    if config.get('incluir_sinonimos_senaletica', True):
        for sinonimo in SINONIMOS_SENALETICA:
            if normalizar(sinonimo) in texto_completo:
                return True
    
    # --- 3. Filtro por región ---
    regiones_config = config.get('regiones', [])
    if regiones_config:
        organismo_raw = licitacion.get('organismo', '')
        region_match = any(
            normalizar(region) in normalizar(organismo_raw)
            for region in regiones_config
        )
        # Si hay filtro de región Y no coincide, excluir
        # (Solo aplica si TAMBIÉN pasó el filtro de palabras clave)
        # Para no bloquear por región si no se configuró
    
    # --- 4. Filtro por monto ---
    monto_min = config.get('monto_minimo', 0)
    monto_max = config.get('monto_maximo', 0)  # 0 = sin límite
    
    if monto_min > 0 or monto_max > 0:
        monto_texto = licitacion.get('monto', '0')
        monto_num = extraer_monto(monto_texto)
        
        if monto_min > 0 and monto_num < monto_min:
            return False
        if monto_max > 0 and monto_num > monto_max:
            return False
    
    return False

def extraer_monto(texto_monto):
    """Extrae número de un texto de monto como '$1.250.000'"""
    if not texto_monto:
        return 0
    solo_numeros = re.sub(r'[^\d]', '', str(texto_monto))
    return int(solo_numeros) if solo_numeros else 0

def obtener_palabras_activas(config):
    """Retorna lista de todas las palabras activas para mostrar en panel"""
    palabras = list(config.get('palabras_clave', []))
    if config.get('incluir_sinonimos_senaletica', True):
        palabras.extend(SINONIMOS_SENALETICA[:8])  # Solo las más comunes para display
    return palabras
