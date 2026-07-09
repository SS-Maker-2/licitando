import requests
import json
import time
import logging
from datetime import datetime, timezone, timedelta
from db import Database
from alertas import enviar_alerta_whatsapp
from filtros import licitacion_es_relevante

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

CHILE_TZ = timezone(timedelta(hours=-3))
API_BASE = "https://api.buscador.mercadopublico.cl/compra-agil"


def hora_chile():
    return datetime.now(CHILE_TZ)

def es_horario_activo():
    ahora = hora_chile()
    if ahora.weekday() >= 5:
        return False
    return 8 <= ahora.hour < 20

def get_intervalo_dinamico():
    import random
    ahora = hora_chile()
    hora = ahora.hour + ahora.minute / 60
    if 8 <= hora < 9:
        return random.randint(5, 10) * 60
    elif 9 <= hora < 13:
        return random.randint(3, 5) * 60
    elif 13 <= hora < 18.5:
        return random.randint(5, 10) * 60
    elif 18.5 <= hora < 20:
        return random.randint(15, 30) * 60
    else:
        return 60 * 60

def obtener_keywords_remotas(config):
    """Lee palabras_clave/palabras_excluir desde Supabase (compartido con el panel web).
    Si falla, usa las del config.json local como respaldo."""
    try:
        url = config.get('supabase_url')
        key = config.get('supabase_key')
        if url and key:
            r = requests.get(
                f'{url}/rest/v1/app_config',
                params={'id': 'eq.1', 'select': 'palabras_clave,palabras_excluir'},
                headers={'apikey': key, 'Authorization': f'Bearer {key}'},
                timeout=10
            )
            if r.ok:
                data = r.json()
                if data:
                    incluir = data[0].get('palabras_clave') or config.get('palabras_clave', [])
                    excluir = data[0].get('palabras_excluir') or config.get('palabras_excluir', [])
                    return incluir, excluir
    except Exception as e:
        logger.error(f"Error obteniendo keywords de Supabase: {e}")
    return config.get('palabras_clave', []), config.get('palabras_excluir', [])

def get_compras_agiles(palabras):
    """Obtiene Compras Ágiles publicadas hoy desde el buscador oficial"""
    try:
        ahora = hora_chile()
        # Buscar desde hace 2 días para no perder nada
        date_from = (ahora - timedelta(days=2)).strftime('%Y-%m-%d')
        date_to = ahora.strftime('%Y-%m-%d')

        todas = []
        for palabra in palabras:
            try:
                params = {
                    'date_from': date_from,
                    'date_to': date_to,
                    'keywords': palabra,
                    'order_by': 'recent',
                    'status': '2',  # Solo publicadas
                    'page_number': 1,
                }
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36',
                    'Accept': 'application/json, text/plain, */*',
                    'Accept-Language': 'es-US,es-419;q=0.9,es;q=0.8',
                    'Origin': 'https://buscador.mercadopublico.cl',
                    'Referer': 'https://buscador.mercadopublico.cl/',
                    'sec-ch-ua': '"Chromium";v="146", "Not-A.Brand";v="24", "Google Chrome";v="146"',
                    'sec-ch-ua-mobile': '?0',
                    'sec-ch-ua-platform': '"Windows"',
                    'sec-fetch-dest': 'empty',
                    'sec-fetch-mode': 'cors',
                    'sec-fetch-site': 'same-site',
                    'x-api-key': 'e93089e4-437c-4723-b343-4fa20045e3bc',
                }
                response = requests.get(API_BASE, params=params, headers=headers, timeout=30)
                response.raise_for_status()
                data = response.json()
                resultados = data.get('payload', {}).get('resultados', [])
                todas.extend(resultados)
                logger.info(f"Keyword '{palabra}': {len(resultados)} resultados")
                time.sleep(0.5)
            except Exception as e:
                logger.error(f"Error buscando '{palabra}': {e}")
                continue

        # Deduplicar por código
        vistos = set()
        unicas = []
        for r in todas:
            codigo = r.get('codigo', '')
            if codigo and codigo not in vistos:
                vistos.add(codigo)
                unicas.append(r)

        logger.info(f"Total Compras Ágiles únicas: {len(unicas)}")
        return unicas

    except Exception as e:
        logger.error(f"Error consultando buscador: {e}")
        return []

def parsear_compra_agil(item):
    """Convierte el formato del buscador al formato de nuestra DB"""
    codigo = item.get('codigo', '')
    monto = item.get('monto_disponible', 0)
    if monto:
        monto_str = f"${int(monto):,.0f}".replace(",", ".")
    else:
        monto_str = "No especificado"

    link = f"https://buscador.mercadopublico.cl/compra-agil/{codigo}"

    return {
        'codigo': codigo,
        'nombre': item.get('nombre', '')[:500],
        'organismo': item.get('organismo', '')[:200],
        'cierre': item.get('fecha_cierre', ''),
        'monto': monto_str,
        'link': link,
        'region': item.get('region', ''),
        'tipo': 'compra_agil',
        'fecha_scraping': hora_chile().isoformat(),
        'alerta_enviada': False,
        'es_relevante': True,
        'prioridad': 'alta',
        'ganador': None,
        'precio_ganador': None,
    }

def procesar_licitaciones(listado, config, db):
    nuevas = 0
    alertas_enviadas = 0

    for item in listado:
        codigo = item.get('codigo', '')
        if not codigo:
            continue

        if db.existe_licitacion(codigo):
            continue

        lic = parsear_compra_agil(item)
        if not licitacion_es_relevante(lic, config):
            continue
        db.guardar_licitacion(lic)
        nuevas += 1
        logger.info(f"Nueva Compra Ágil: {lic['nombre'][:60]}")

        if config.get('twilio_sid') and config.get('mi_whatsapp'):
            exito = enviar_alerta_whatsapp(lic, config)
            if exito:
                alertas_enviadas += 1
                db.marcar_alerta_enviada(codigo)

    logger.info(f"Ciclo: {len(listado)} revisadas, {nuevas} nuevas, {alertas_enviadas} alertas")
    return nuevas

def run_monitor():
    with open('config.json', 'r', encoding='utf-8') as f:
        config = json.load(f)

    db = Database(config.get('supabase_url'), config.get('supabase_key'))
    logger.info("Licitando iniciado — Buscador Compra Ágil")
    logger.info(f"Hora Chile: {hora_chile().strftime('%H:%M')} — Horario: 08:00-20:00 L-V")

    while True:
        try:
            # Re-leer config cada ciclo para capturar cambios del panel
            with open('config.json', 'r', encoding='utf-8') as f:
                config = json.load(f)
            palabras, palabras_excluir = obtener_keywords_remotas(config)
            config['palabras_clave'] = palabras
            config['palabras_excluir'] = palabras_excluir
            ahora = hora_chile()
            logger.info(f"Hora Chile: {ahora.strftime('%H:%M')} — Activo: {es_horario_activo()} — Keywords: {palabras}")
            if es_horario_activo():
                logger.info("Consultando Compras Ágiles...")
                listado = get_compras_agiles(palabras)
                if listado:
                    procesar_licitaciones(listado, config, db)
                else:
                    logger.warning("Sin resultados en este ciclo")
                intervalo = get_intervalo_dinamico()
                logger.info(f"Proxima revision en {intervalo//60} minutos")
            else:
                logger.info(f"Fuera de horario ({ahora.strftime('%H:%M')}) — durmiendo 1h")
                intervalo = 60 * 60
        except Exception as e:
            logger.error(f"Error: {e}")
            intervalo = 60 * 5
        time.sleep(intervalo)

if __name__ == "__main__":
    run_monitor()
