import requests
from bs4 import BeautifulSoup
import json
import time
import logging
from datetime import datetime, timezone, timedelta
from db import Database
from alertas import enviar_alerta_whatsapp
from filtros import licitacion_es_relevante

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'es-CL,es;q=0.9',
    'Referer': 'https://www.mercadopublico.cl/',
}

BASE_URL = "https://www.mercadopublico.cl/Procurement/Modules/RFB/ListadoCotizacion.aspx"

CHILE_TZ = timezone(timedelta(hours=-3))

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

def scrape_compra_agil(pagina=1):
    try:
        params = {'estado': 'publicado', 'pagina': pagina}
        session = requests.Session()
        response = session.get(BASE_URL, headers=HEADERS, params=params, timeout=30)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        licitaciones = []
        tabla = soup.find('table', {'id': 'grdCotizacion'}) or soup.find('table', class_='gridview')
        if not tabla:
            logger.warning("No se encontro tabla principal, intentando datos abiertos...")
            return scrape_datos_abiertos()
        filas = tabla.find_all('tr')[1:]
        for fila in filas:
            celdas = fila.find_all('td')
            if len(celdas) < 4:
                continue
            try:
                codigo = celdas[0].get_text(strip=True)
                nombre = celdas[1].get_text(strip=True)
                organismo = celdas[2].get_text(strip=True)
                cierre = celdas[3].get_text(strip=True)
                link_tag = celdas[1].find('a')
                link = f"https://www.mercadopublico.cl{link_tag['href']}" if link_tag else ""
                monto_tag = celdas[4] if len(celdas) > 4 else None
                monto = monto_tag.get_text(strip=True) if monto_tag else "No especificado"
                licitaciones.append({
                    'codigo': codigo,
                    'nombre': nombre,
                    'organismo': organismo,
                    'cierre': cierre,
                    'monto': monto,
                    'link': link,
                    'fecha_scraping': hora_chile().isoformat(),
                    'tipo': 'compra_agil'
                })
            except Exception as e:
                logger.error(f"Error procesando fila: {e}")
                continue
        return licitaciones
    except requests.RequestException as e:
        logger.error(f"Error de red al scrapear: {e}")
        return scrape_datos_abiertos()

def scrape_datos_abiertos():
    try:
        import csv
        import io
        url_csv = "https://datos-abiertos.chilecompra.cl/descargas/compra-agil"
        response = requests.get(url_csv, headers=HEADERS, timeout=60)
        response.raise_for_status()
        contenido = response.content.decode('utf-8-sig', errors='replace')
        reader = csv.DictReader(io.StringIO(contenido))
        licitaciones = []
        for row in reader:
            licitaciones.append({
                'codigo': row.get('CodigoBIP', row.get('Codigo', '')),
                'nombre': row.get('Nombre', row.get('Descripcion', '')),
                'organismo': row.get('NombreOrganismo', row.get('Organismo', '')),
                'cierre': row.get('FechaCierre', ''),
                'monto': row.get('MontoEstimado', 'No especificado'),
                'link': f"https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?qs={row.get('CodigoBIP', '')}",
                'fecha_scraping': hora_chile().isoformat(),
                'tipo': 'compra_agil'
            })
        logger.info(f"Datos abiertos: {len(licitaciones)} licitaciones descargadas")
        return licitaciones
    except Exception as e:
        logger.error(f"Error en datos abiertos: {e}")
        return []

def procesar_licitaciones(licitaciones, config, db):
    nuevas = 0
    alertas_enviadas = 0
    for lic in licitaciones:
        if not lic.get('codigo'):
            continue
        if db.existe_licitacion(lic['codigo']):
            continue
        db.guardar_licitacion(lic)
        nuevas += 1
        if licitacion_es_relevante(lic, config):
            logger.info(f"Licitacion relevante: {lic['nombre']}")
            if config.get('twilio_sid') and config.get('mi_whatsapp'):
                exito = enviar_alerta_whatsapp(lic, config)
                if exito:
                    alertas_enviadas += 1
                    db.marcar_alerta_enviada(lic['codigo'])
    logger.info(f"Ciclo: {len(licitaciones)} encontradas, {nuevas} nuevas, {alertas_enviadas} alertas")
    return nuevas

def run_monitor():
    with open('config.json', 'r', encoding='utf-8') as f:
        config = json.load(f)
    db = Database(config.get('supabase_url'), config.get('supabase_key'))
    logger.info("Licitando iniciado")
    logger.info(f"Hora Chile actual: {hora_chile().strftime('%H:%M')} — Horario activo: 08:00-20:00 L-V")
    logger.info(f"Palabras clave: {config.get('palabras_clave', [])}")
    while True:
        try:
            ahora = hora_chile()
            logger.info(f"Hora Chile: {ahora.strftime('%H:%M')} — Activo: {es_horario_activo()}")
            if es_horario_activo():
                logger.info("Iniciando ciclo de scraping...")
                licitaciones = scrape_compra_agil()
                if licitaciones:
                    procesar_licitaciones(licitaciones, config, db)
                else:
                    logger.warning("Sin licitaciones en este ciclo")
                intervalo = get_intervalo_dinamico()
                logger.info(f"Proxima revision en {intervalo//60} minutos")
            else:
                logger.info(f"Fuera de horario ({ahora.strftime('%H:%M')} hora Chile) — durmiendo 1h")
                intervalo = 60 * 60
        except Exception as e:
            logger.error(f"Error: {e}")
            intervalo = 60 * 5
        time.sleep(intervalo)

if __name__ == "__main__":
    run_monitor()
