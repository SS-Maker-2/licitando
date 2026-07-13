import requests
import json
import time
import logging
from datetime import datetime, timezone, timedelta
from db import Database
from alertas import enviar_alerta_whatsapp, enviar_alerta_resultado, enviar_resumen_turno
from filtros import licitacion_es_relevante

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

CHILE_TZ = timezone(timedelta(hours=-3))
API_BASE = "https://api.buscador.mercadopublico.cl/compra-agil"

# Mercado Público no entrega la región ni en la búsqueda ni en la ficha detallada.
# Se infiere desde el nombre de la comuna (dirección de entrega / organismo).
REGIONES_NUM = {
    'i': 'Tarapacá', 'ii': 'Antofagasta', 'iii': 'Atacama', 'iv': 'Coquimbo',
    'v': 'Valparaíso', 'vi': "O'Higgins", 'vii': 'Maule', 'viii': 'Biobío',
    'ix': 'La Araucanía', 'x': 'Los Lagos', 'xi': 'Aysén', 'xii': 'Magallanes',
    'xiv': 'Los Ríos', 'xv': 'Arica y Parinacota', 'xvi': 'Ñuble',
}
COMUNA_REGION = {
    'arica':'Arica y Parinacota','camarones':'Arica y Parinacota','putre':'Arica y Parinacota','general lagos':'Arica y Parinacota',
    'iquique':'Tarapacá','alto hospicio':'Tarapacá','pozo almonte':'Tarapacá','camina':'Tarapacá','colchane':'Tarapacá','huara':'Tarapacá','pica':'Tarapacá',
    'antofagasta':'Antofagasta','mejillones':'Antofagasta','sierra gorda':'Antofagasta','taltal':'Antofagasta','calama':'Antofagasta','ollague':'Antofagasta','san pedro de atacama':'Antofagasta','tocopilla':'Antofagasta','maria elena':'Antofagasta',
    'copiapo':'Atacama','caldera':'Atacama','tierra amarilla':'Atacama','chanaral':'Atacama','diego de almagro':'Atacama','vallenar':'Atacama','alto del carmen':'Atacama','freirina':'Atacama','huasco':'Atacama',
    'la serena':'Coquimbo','coquimbo':'Coquimbo','andacollo':'Coquimbo','la higuera':'Coquimbo','paihuano':'Coquimbo','vicuna':'Coquimbo','illapel':'Coquimbo','canela':'Coquimbo','los vilos':'Coquimbo','salamanca':'Coquimbo','ovalle':'Coquimbo','combarbala':'Coquimbo','monte patria':'Coquimbo','punitaqui':'Coquimbo','rio hurtado':'Coquimbo',
    'valparaiso':'Valparaíso','vina del mar':'Valparaíso','concon':'Valparaíso','quintero':'Valparaíso','puchuncavi':'Valparaíso','casablanca':'Valparaíso','juan fernandez':'Valparaíso','isla de pascua':'Valparaíso','los andes':'Valparaíso','san esteban':'Valparaíso','calle larga':'Valparaíso','rinconada':'Valparaíso','quillota':'Valparaíso','la cruz':'Valparaíso','la calera':'Valparaíso','nogales':'Valparaíso','hijuelas':'Valparaíso','olmue':'Valparaíso','limache':'Valparaíso','san antonio':'Valparaíso','cartagena':'Valparaíso','el tabo':'Valparaíso','el quisco':'Valparaíso','algarrobo':'Valparaíso','santo domingo':'Valparaíso','san felipe':'Valparaíso','llaillay':'Valparaíso','catemu':'Valparaíso','panquehue':'Valparaíso','putaendo':'Valparaíso','santa maria':'Valparaíso','quilpue':'Valparaíso','villa alemana':'Valparaíso',
    'santiago':'Región Metropolitana','providencia':'Región Metropolitana','las condes':'Región Metropolitana','nunoa':'Región Metropolitana','la reina':'Región Metropolitana','vitacura':'Región Metropolitana','maipu':'Región Metropolitana','pudahuel':'Región Metropolitana','cerro navia':'Región Metropolitana','quinta normal':'Región Metropolitana','lo prado':'Región Metropolitana','estacion central':'Región Metropolitana','recoleta':'Región Metropolitana','independencia':'Región Metropolitana','conchali':'Región Metropolitana','huechuraba':'Región Metropolitana','quilicura':'Región Metropolitana','renca':'Región Metropolitana','san miguel':'Región Metropolitana','la cisterna':'Región Metropolitana','el bosque':'Región Metropolitana','pedro aguirre cerda':'Región Metropolitana','lo espejo':'Región Metropolitana','san joaquin':'Región Metropolitana','la granja':'Región Metropolitana','la pintana':'Región Metropolitana','san ramon':'Región Metropolitana','la florida':'Región Metropolitana','puente alto':'Región Metropolitana','pirque':'Región Metropolitana','san jose de maipo':'Región Metropolitana','cerrillos':'Región Metropolitana','lo barnechea':'Región Metropolitana','macul':'Región Metropolitana','penalolen':'Región Metropolitana','san bernardo':'Región Metropolitana','calera de tango':'Región Metropolitana','buin':'Región Metropolitana','paine':'Región Metropolitana','colina':'Región Metropolitana','lampa':'Región Metropolitana','til til':'Región Metropolitana','melipilla':'Región Metropolitana','alhue':'Región Metropolitana','curacavi':'Región Metropolitana','maria pinto':'Región Metropolitana','san pedro':'Región Metropolitana','talagante':'Región Metropolitana','el monte':'Región Metropolitana','isla de maipo':'Región Metropolitana','padre hurtado':'Región Metropolitana','pena flor':'Región Metropolitana',
    'rancagua':"O'Higgins",'machali':"O'Higgins",'graneros':"O'Higgins",'mostazal':"O'Higgins",'codegua':"O'Higgins",'requinoa':"O'Higgins",'rengo':"O'Higgins",'olivar':"O'Higgins",'doñihue':"O'Higgins",'coinco':"O'Higgins",'coltauco':"O'Higgins",'quinta de tilcoco':"O'Higgins",'malloa':"O'Higgins",'san vicente':"O'Higgins",'pichidegua':"O'Higgins",'peumo':"O'Higgins",'las cabras':"O'Higgins",'san fernando':"O'Higgins",'chimbarongo':"O'Higgins",'placilla':"O'Higgins",'nancagua':"O'Higgins",'chepica':"O'Higgins",'santa cruz':"O'Higgins",'lolol':"O'Higgins",'pumanque':"O'Higgins",'palmilla':"O'Higgins",'peralillo':"O'Higgins",'pichilemu':"O'Higgins",'la estrella':"O'Higgins",'litueche':"O'Higgins",'marchihue':"O'Higgins",'navidad':"O'Higgins",'paredones':"O'Higgins",
    'talca':'Maule','pelarco':'Maule','pencahue':'Maule','maule':'Maule','san clemente':'Maule','rio claro':'Maule','san rafael':'Maule','curico':'Maule','teno':'Maule','romeral':'Maule','molina':'Maule','sagrada familia':'Maule','hualane':'Maule','licanten':'Maule','vichuquen':'Maule','rauco':'Maule','linares':'Maule','yerbas buenas':'Maule','colbun':'Maule','longavi':'Maule','parral':'Maule','retiro':'Maule','villa alegre':'Maule','san javier':'Maule','constitucion':'Maule','empedrado':'Maule','curepto':'Maule',
    'chillan':'Ñuble','chillan viejo':'Ñuble','pinto':'Ñuble','san ignacio':'Ñuble','el carmen':'Ñuble','pemuco':'Ñuble','yungay':'Ñuble','bulnes':'Ñuble','quillon':'Ñuble','san carlos':'Ñuble','coihueco':'Ñuble','ninhue':'Ñuble','quirihue':'Ñuble','cobquecura':'Ñuble','trehuaco':'Ñuble','san nicolas':'Ñuble','ranquil':'Ñuble','portezuelo':'Ñuble',
    'concepcion':'Biobío','talcahuano':'Biobío','hualpen':'Biobío','chiguayante':'Biobío','san pedro de la paz':'Biobío','coronel':'Biobío','lota':'Biobío','penco':'Biobío','tome':'Biobío','hualqui':'Biobío','florida':'Biobío','santa juana':'Biobío','los angeles':'Biobío','laja':'Biobío','san rosendo':'Biobío','yumbel':'Biobío','cabrero':'Biobío','tucapel':'Biobío','antuco':'Biobío','quilleco':'Biobío','santa barbara':'Biobío','quilaco':'Biobío','mulchen':'Biobío','negrete':'Biobío','nacimiento':'Biobío','san rafael':'Biobío','lebu':'Biobío','arauco':'Biobío','curanilahue':'Biobío','los alamos':'Biobío','canete':'Biobío','contulmo':'Biobío','tirua':'Biobío',
    'temuco':'La Araucanía','padre las casas':'La Araucanía','vilcun':'La Araucanía','cunco':'La Araucanía','melipeuco':'La Araucanía','curarrehue':'La Araucanía','pucon':'La Araucanía','villarrica':'La Araucanía','freire':'La Araucanía','pitrufquen':'La Araucanía','gorbea':'La Araucanía','toltén':'La Araucanía','loncoche':'La Araucanía','angol':'La Araucanía','renaico':'La Araucanía','collipulli':'La Araucanía','lonquimay':'La Araucanía','curacautin':'La Araucanía','victoria':'La Araucanía','traiguen':'La Araucanía','lumaco':'La Araucanía','purén':'La Araucanía','los sauces':'La Araucanía','ercilla':'La Araucanía','carahue':'La Araucanía','nueva imperial':'La Araucanía','saavedra':'La Araucanía','teodoro schmidt':'La Araucanía','cholchol':'La Araucanía','galvarino':'La Araucanía','lautaro':'La Araucanía','perquenco':'La Araucanía',
    'valdivia':'Los Ríos','mariquina':'Los Ríos','lanco':'Los Ríos','los lagos':'Los Ríos','futrono':'Los Ríos','panguipulli':'Los Ríos','la union':'Los Ríos','rio bueno':'Los Ríos','paillaco':'Los Ríos','corral':'Los Ríos',
    'puerto montt':'Los Lagos','puerto varas':'Los Lagos','cochamo':'Los Lagos','calbuco':'Los Lagos','maullin':'Los Lagos','los muermos':'Los Lagos','fresia':'Los Lagos','frutillar':'Los Lagos','llanquihue':'Los Lagos','osorno':'Los Lagos','san pablo':'Los Lagos','purranque':'Los Lagos','rio negro':'Los Lagos','puyehue':'Los Lagos','puerto octay':'Los Lagos','san juan de la costa':'Los Lagos','castro':'Los Lagos','ancud':'Los Lagos','quemchi':'Los Lagos','dalcahue':'Los Lagos','curaco de velez':'Los Lagos','quinchao':'Los Lagos','puqueldon':'Los Lagos','chonchi':'Los Lagos','queilen':'Los Lagos','quellon':'Los Lagos','chaiten':'Los Lagos','futaleufu':'Los Lagos','hualaihue':'Los Lagos','palena':'Los Lagos',
    'coyhaique':'Aysén','lago verde':'Aysén','aysen':'Aysén','cisnes':'Aysén','guaitecas':'Aysén','cochrane':'Aysén','ohiggins':'Aysén','tortel':'Aysén','chile chico':'Aysén','rio ibañez':'Aysén',
    'punta arenas':'Magallanes','laguna blanca':'Magallanes','rio verde':'Magallanes','san gregorio':'Magallanes','porvenir':'Magallanes','primavera':'Magallanes','timaukel':'Magallanes','natales':'Magallanes','torres del paine':'Magallanes','cabo de hornos':'Magallanes','antartica':'Magallanes',
}

def _inferir_region(direccion_entrega, division_organismo, organismo=''):
    """Deriva la región desde datos indirectos, ya que Mercado Público no la
    entrega directamente. Prioriza señales confiables (mención explícita de
    región, o "MUNICIPALIDAD DE <comuna>" en el organismo comprador) antes de
    intentar adivinar por dirección, para no confundir nombres de calles con
    comunas homónimas de otra región (ej: calle "Constitución" vs la comuna)."""
    import re
    texto_completo = f'{division_organismo or ""} | {organismo or ""} | {direccion_entrega or ""}'.lower()

    m = re.search(r'\b(x[iv]{0,3}|i{1,3}|iv|v|vi{1,3}|ix)\s+regi[oó]n\b', texto_completo)
    if m:
        numeral = m.group(1).replace('í', 'i')
        if numeral in REGIONES_NUM:
            return REGIONES_NUM[numeral]
    if 'metropolitana' in texto_completo or re.search(r'\brm\b', texto_completo):
        return 'Región Metropolitana'

    # 1) "I. MUNICIPALIDAD DE <comuna>" / "MUNICIPIO DE <comuna>" en el organismo:
    #    la señal más confiable, porque el nombre de la comuna viene explícito.
    m = re.search(r'municipal(?:idad)?\s+de\s+([a-záéíóúñü]+(?:\s+[a-záéíóúñü]+){0,3})', texto_completo)
    if m:
        candidato = m.group(1).strip()
        palabras_cand = candidato.split(' ')
        for n in (len(palabras_cand), 3, 2, 1):
            frase = ' '.join(palabras_cand[:n])
            if frase in COMUNA_REGION:
                return COMUNA_REGION[frase]

    # 2) Palabras finales de la dirección de entrega (ahí suele ir la comuna/ciudad)
    direccion_norm = (direccion_entrega or '').lower()
    palabras_dir = re.findall(r'[a-záéíóúñü]+', direccion_norm)
    for n in (3, 2, 1):
        if len(palabras_dir) >= n:
            frase = ' '.join(palabras_dir[-n:])
            if frase in COMUNA_REGION:
                return COMUNA_REGION[frase]
    return ''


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

def _rut_normalizado(rut):
    return ''.join(ch for ch in (rut or '') if ch.isalnum()).upper()

def _ya_cerro(cierre_raw):
    """True si la fecha de cierre ya pasó (o no se pudo interpretar, para no
    perder el chequeo por un formato de fecha raro)."""
    if not cierre_raw:
        return True
    try:
        dt = datetime.fromisoformat(cierre_raw.replace('Z', '+00:00'))
        if dt.tzinfo is not None:
            dt = dt.astimezone(CHILE_TZ).replace(tzinfo=None)
        return dt <= hora_chile().replace(tzinfo=None)
    except ValueError:
        return True

def verificar_postulaciones(config):
    """Revisa en Mercado Público las licitaciones marcadas 'postulado' y detecta
    automáticamente si ya se resolvieron (ganamos o adjudicaron a otro proveedor)."""
    url = config.get('supabase_url')
    key = config.get('supabase_key')
    if not url or not key:
        return
    rut_empresa = _rut_normalizado(config.get('rut_empresa', ''))

    try:
        r = requests.get(
            f'{url}/rest/v1/licitaciones',
            params={'mi_estado': 'eq.postulado', 'tipo': 'eq.compra_agil',
                    'select': 'codigo,nombre,organismo,monto,cierre,link'},
            headers={'apikey': key, 'Authorization': f'Bearer {key}'},
            timeout=15
        )
        if not r.ok:
            return
        pendientes = r.json() or []
    except Exception as e:
        logger.error(f"Error consultando postulaciones pendientes: {e}")
        return

    if not pendientes:
        return

    pendientes = [p for p in pendientes if _ya_cerro(p.get('cierre'))]
    if not pendientes:
        logger.info("Postulaciones pendientes: ninguna ha cerrado todavía, nada que revisar")
        return
    logger.info(f"Verificando resultado de {len(pendientes)} postulacion(es) ya cerradas...")

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36',
        'Origin': 'https://buscador.mercadopublico.cl',
        'Referer': 'https://buscador.mercadopublico.cl/',
        'x-api-key': 'e93089e4-437c-4723-b343-4fa20045e3bc',
    }

    for lic in pendientes:
        codigo = lic.get('codigo')
        if not codigo:
            continue
        try:
            fr = requests.get(API_BASE, params={'action': 'ficha', 'code': codigo}, headers=headers, timeout=15)
            if not fr.ok:
                continue
            payload = fr.json().get('payload', {}) or {}
            proveedores = payload.get('proveedores_cotizando') or []
            seleccionado = next((p for p in proveedores if p.get('proveedor_seleccionado') == 1), None)

            resuelto = False
            ganamos = False
            ganador_nombre = None
            ganador_monto = None

            if seleccionado:
                resuelto = True
                rut_sel = _rut_normalizado(seleccionado.get('rut_proveedor', ''))
                ganamos = bool(rut_empresa) and rut_sel == rut_empresa
                ganador_nombre = seleccionado.get('razon_social', '')
                ganador_monto = seleccionado.get('monto_total')
            else:
                estado_txt = (payload.get('estado') or '').lower()
                if any(k in estado_txt for k in ('desierta', 'cancelada', 'revocada')):
                    resuelto = True

            if not resuelto:
                continue

            nuevo_estado = 'adjudicado' if ganamos else 'no_adj'
            update = {
                'mi_estado': nuevo_estado,
                'mi_estado_auto': True,
                'resultado_verificado_at': datetime.now(timezone.utc).isoformat(),
                'ganador': ganador_nombre,
                'precio_ganador': ganador_monto,
            }
            try:
                requests.patch(
                    f'{url}/rest/v1/licitaciones',
                    params={'codigo': f'eq.{codigo}'},
                    headers={'apikey': key, 'Authorization': f'Bearer {key}',
                             'Content-Type': 'application/json', 'Prefer': 'return=minimal'},
                    json=update, timeout=15
                )
            except Exception as e:
                logger.error(f"Error actualizando resultado de {codigo}: {e}")
                continue

            logger.info(f"Resultado detectado {codigo}: {'GANAMOS' if ganamos else 'perdimos'} ({ganador_nombre or 'desierta/cancelada'})")

            if config.get('mi_whatsapp'):
                enviado = enviar_alerta_resultado(lic, ganamos, ganador_nombre, ganador_monto, config)
                if enviado:
                    try:
                        requests.patch(
                            f'{url}/rest/v1/licitaciones',
                            params={'codigo': f'eq.{codigo}'},
                            headers={'apikey': key, 'Authorization': f'Bearer {key}',
                                     'Content-Type': 'application/json', 'Prefer': 'return=minimal'},
                            json={'notificado_resultado': True}, timeout=15
                        )
                    except Exception:
                        pass

            time.sleep(0.5)
        except Exception as e:
            logger.error(f"Error verificando postulacion {codigo}: {e}")
            continue

_BUSCADOR_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36',
    'Origin': 'https://buscador.mercadopublico.cl',
    'Referer': 'https://buscador.mercadopublico.cl/',
    'x-api-key': 'e93089e4-437c-4723-b343-4fa20045e3bc',
}

def _obtener_region(codigo):
    """Consulta la ficha de la licitación para inferir la región (no viene en
    el listado de búsqueda). Solo se llama para licitaciones nuevas y relevantes."""
    try:
        r = requests.get(API_BASE, params={'action': 'ficha', 'code': codigo}, headers=_BUSCADOR_HEADERS, timeout=15)
        if not r.ok:
            return ''
        payload = r.json().get('payload', {}) or {}
        direccion = payload.get('direccion_entrega', '')
        info_inst = payload.get('informacion_institucion') or {}
        division = info_inst.get('division', '')
        organismo = info_inst.get('organismo_comprador', '')
        return _inferir_region(direccion, division, organismo)
    except Exception as e:
        logger.error(f"Error obteniendo región de {codigo}: {e}")
        return ''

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
        lic['region'] = _obtener_region(codigo)
        db.guardar_licitacion(lic)
        nuevas += 1
        logger.info(f"Nueva Compra Ágil: {lic['nombre'][:60]}")

        if config.get('mi_whatsapp'):
            exito = enviar_alerta_whatsapp(lic, config)
            if exito:
                alertas_enviadas += 1
                db.marcar_alerta_enviada(codigo)

    logger.info(f"Ciclo: {len(listado)} revisadas, {nuevas} nuevas, {alertas_enviadas} alertas")
    return nuevas, alertas_enviadas

def run_monitor():
    with open('config.json', 'r', encoding='utf-8') as f:
        config = json.load(f)

    db = Database(config.get('supabase_url'), config.get('supabase_key'))
    logger.info("Licitando iniciado — Buscador Compra Ágil")
    logger.info(f"Hora Chile: {hora_chile().strftime('%H:%M')} — Horario: 08:00-20:00 L-V")

    contador_dia = {'fecha': None, 'nuevas': 0, 'alertas': 0, 'resumen_enviado': False}

    while True:
        try:
            # Re-leer config cada ciclo para capturar cambios del panel
            with open('config.json', 'r', encoding='utf-8') as f:
                config = json.load(f)
            palabras, palabras_excluir = obtener_keywords_remotas(config)
            config['palabras_clave'] = palabras
            config['palabras_excluir'] = palabras_excluir
            ahora = hora_chile()
            hoy = ahora.date()
            if contador_dia['fecha'] != hoy:
                contador_dia = {'fecha': hoy, 'nuevas': 0, 'alertas': 0, 'resumen_enviado': False}

            logger.info(f"Hora Chile: {ahora.strftime('%H:%M')} — Activo: {es_horario_activo()} — Keywords: {palabras}")
            verificar_postulaciones(config)
            if es_horario_activo():
                logger.info("Consultando Compras Ágiles...")
                listado = get_compras_agiles(palabras)
                if listado:
                    nuevas, alertas = procesar_licitaciones(listado, config, db)
                    contador_dia['nuevas'] += nuevas
                    contador_dia['alertas'] += alertas
                else:
                    logger.warning("Sin resultados en este ciclo")
                intervalo = get_intervalo_dinamico()
                logger.info(f"Proxima revision en {intervalo//60} minutos")
            else:
                logger.info(f"Fuera de horario ({ahora.strftime('%H:%M')}) — durmiendo 1h")
                intervalo = 60 * 60
                # Fin de turno: lunes a viernes, después de las 20:00, una vez por día
                if ahora.weekday() < 5 and ahora.hour >= 20 and not contador_dia['resumen_enviado']:
                    fecha_str = ahora.strftime('%d-%m')
                    if enviar_resumen_turno(fecha_str, contador_dia['nuevas'], contador_dia['alertas'], config):
                        contador_dia['resumen_enviado'] = True
                        logger.info(f"✅ Resumen de fin de turno enviado ({fecha_str})")
        except Exception as e:
            logger.error(f"Error: {e}")
            intervalo = 60 * 5
        time.sleep(intervalo)

if __name__ == "__main__":
    run_monitor()
