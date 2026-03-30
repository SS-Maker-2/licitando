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
API_TICKET = "B079F996-F069-4956-9758-6B7D3A75DA48"
API_BASE = "https://api.mercadopublico.cl/servicios/v1/publico/licitaciones.json"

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

def get_licitaciones_api():
    """Obtiene licitaciones publicadas desde la API oficial de ChileCompra"""
    try:
        params = {
            'ticket': API_TICKET,
            'estado': 'publicada',
        }
        response = requests.get(API_BASE, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()

        if data.get('Codigo') == 404:
            logger.error("API: Recurso no encontrado")
            return []

        listado = data.get('Listado', [])
        logger.info(f"API: {len(listado)} licitaciones obtenidas")
        return listado

    except Exception as e:
        logger.error(f"Error consultando API: {e}")
        return []

def get_detalle_licitacion(codigo):
    """Obtiene el detalle completo de una licitación por código"""
    try:
        params = {
            'ticket': API_TICKET,
            'codigo': codigo,
        }
        response = requests.get(API_BASE, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()
        listado = data.get('Listado', [])
        if listado:
            return listado[0]
        return None
    except Exception as e:
        logger.error(f"Error obteniendo detalle {codigo}: {e}")
        return None

def parsear_licitacion(item, detalle=None):
    """Convierte el formato de la API al formato de nuestra DB"""
    d = detalle or item
    comprador = d.get('Comprador', {})
    fechas = d.get('Fechas', {})
    adj = d.get('Adjudicacion')

    # Monto
    monto_raw = d.get('MontoEstimado')
    if monto_raw:
        monto = f"${int(monto_raw):,.0f}".replace(",", ".")
    else:
        monto = "No especificado"

    # Fecha cierre
    cierre = fechas.get('FechaCierre') or item.get('FechaCierre', '')

    # Link
    codigo = item.get('CodigoExterno', '')
    link = f"https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?qs={codigo}"

    # Región
    region = comprador.get('RegionUnidad', '')

    # Ganador si está adjudicado
    ganador = None
    precio_ganador = None
    if adj:
        oferentes = adj.get('Oferentes', [])
        if oferentes:
            ganador = oferentes[0].get('NombreProveedor', '')
            precio_ganador = str(oferentes[0].get('MontoTotal', ''))

    return {
        'codigo': codigo,
        'nombre': d.get('Nombre', item.get('Nombre', ''))[:500],
        'organismo': comprador.get('NombreOrganismo', '')[:200],
        'cierre': cierre,
        'monto': monto,
        'link': link,
        'region': region,
        'tipo': d.get('Tipo', 'L1'),
        'fecha_scraping': hora_chile().isoformat(),
        'alerta_enviada': False,
        'es_relevante': False,
        'prioridad': 'media',
        'ganador': ganador,
        'precio_ganador': precio_ganador,
    }

def procesar_licitaciones(listado, config, db):
    nuevas = 0
    alertas_enviadas = 0

    for item in listado:
        codigo = item.get('CodigoExterno', '')
        if not codigo:
            continue

        if db.existe_licitacion(codigo):
            continue

        # Obtener detalle completo para licitaciones nuevas
        detalle = get_detalle_licitacion(codigo)
        time.sleep(0.3)  # Respetar rate limit API

        lic = parsear_licitacion(item, detalle)
        db.guardar_licitacion(lic)
        nuevas += 1

        if licitacion_es_relevante(lic, config):
            logger.info(f"Relevante: {lic['nombre'][:60]}")
            lic['es_relevante'] = True
            if config.get('twilio_sid') and config.get('mi_whatsapp'):
                exito = enviar_alerta_whatsapp(lic, config)
                if exito:
                    alertas_enviadas += 1
                    db.marcar_alerta_enviada(codigo)

    logger.info(f"Ciclo: {len(listado)} obtenidas, {nuevas} nuevas, {alertas_enviadas} alertas")
    return nuevas

def run_monitor():
    with open('config.json', 'r', encoding='utf-8') as f:
        config = json.load(f)

    db = Database(config.get('supabase_url'), config.get('supabase_key'))
    logger.info("Licitando API iniciado")
    logger.info(f"Hora Chile: {hora_chile().strftime('%H:%M')} — Horario activo: 08:00-20:00 L-V")
    logger.info(f"Palabras clave: {config.get('palabras_clave', [])}")

    while True:
        try:
            ahora = hora_chile()
            logger.info(f"Hora Chile: {ahora.strftime('%H:%M')} — Activo: {es_horario_activo()}")
            if es_horario_activo():
                logger.info("Consultando API ChileCompra...")
                listado = get_licitaciones_api()
                if listado:
                    procesar_licitaciones(listado, config, db)
                else:
                    logger.warning("API no devolvio licitaciones")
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
