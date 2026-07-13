import os
import logging
import requests
from twilio.rest import Client
logger = logging.getLogger(__name__)

PANEL_URL = "https://licitando-production.up.railway.app"
META_WA_API = "https://graph.facebook.com/v21.0"


def _destinatarios(config):
    """Todos los números a los que se debe avisar: el principal + adicionales."""
    nums = []
    principal = config.get('mi_whatsapp')
    if principal:
        nums.append(principal)
    for n in (config.get('mi_whatsapp_adicionales') or []):
        if n and n not in nums:
            nums.append(n)
    return nums


def _formatear_cierre(cierre_raw):
    try:
        from datetime import datetime
        dt = datetime.fromisoformat((cierre_raw or '').replace('Z', ''))
        dias = (dt - datetime.now()).days
        return dt.strftime('%d/%m/%Y %H:%M') + (' HOY' if dias < 1 else f' ({dias}d)')
    except Exception:
        return cierre_raw or 'No especificado'


def _enviar_meta_template(to_number, template_name, body_params, button_param=None):
    """Envia un mensaje de plantilla aprobada via WhatsApp Cloud API (Meta).
    Los mensajes de plantilla funcionan siempre (no dependen de que el cliente
    haya escrito antes), a diferencia del texto libre."""
    token = os.environ.get('META_WA_TOKEN')
    phone_id = os.environ.get('META_WA_PHONE_ID')
    if not token or not phone_id or not to_number:
        return False
    to_clean = (to_number or '').replace('+', '').replace(' ', '')
    components = [{
        'type': 'body',
        'parameters': [{'type': 'text', 'text': str(p)} for p in body_params]
    }]
    if button_param:
        components.append({
            'type': 'button', 'sub_type': 'url', 'index': '0',
            'parameters': [{'type': 'text', 'text': str(button_param)}]
        })
    try:
        r = requests.post(
            f'{META_WA_API}/{phone_id}/messages',
            headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'},
            json={
                'messaging_product': 'whatsapp',
                'to': to_clean,
                'type': 'template',
                'template': {'name': template_name, 'language': {'code': 'es'}, 'components': components}
            },
            timeout=15
        )
        if r.ok:
            logger.info(f"✅ WhatsApp (Meta) enviado: {template_name} a {to_clean}")
            return True
        logger.error(f"❌ Error Meta WhatsApp ({template_name}): {r.status_code} {r.text}")
        return False
    except Exception as e:
        logger.error(f"❌ Error enviando por Meta WhatsApp: {e}")
        return False

def formatear_mensaje(licitacion):
    nombre = licitacion.get('nombre', 'Sin nombre')[:80]
    organismo = licitacion.get('organismo', 'Desconocido')[:60]
    monto = licitacion.get('monto', 'No especificado')
    
    # Formatear fecha de cierre legible
    cierre_raw = licitacion.get('cierre', '')
    try:
        from datetime import datetime
        dt = datetime.fromisoformat(cierre_raw.replace('Z',''))
        dias = (dt - datetime.now()).days
        cierre = dt.strftime('%d/%m/%Y %H:%M') + (' ⚠️ HOY' if dias < 1 else f' ({dias}d)')
    except:
        cierre = cierre_raw or 'No especificado'
    codigo = licitacion.get('codigo', '')
    
    # Link directo al panel en vez de Mercado Público
    link_panel = f"{PANEL_URL}/detalle/{codigo}"
    link_mp = licitacion.get('link', 'https://www.mercadopublico.cl')
    
    mensaje = f"""🔔 *Nueva Compra Ágil Detectada*

📋 *{nombre}*

🏛️ {organismo}
💰 {monto}
⏳ Cierra: {cierre}
🔢 {codigo}

🖥️ *Ver en panel:*
{link_panel}

🔗 *Mercado Público →*
{link_mp}

_Licitando — Monitor ChileCompra_"""
    
    return mensaje

def enviar_alerta_whatsapp(licitacion, config):
    destinatarios = _destinatarios(config)
    if not destinatarios:
        return False

    nombre = licitacion.get('nombre', 'Sin nombre')[:80]
    organismo = licitacion.get('organismo', 'Desconocido')[:60]
    monto = licitacion.get('monto', 'No especificado')
    cierre = _formatear_cierre(licitacion.get('cierre', ''))
    codigo = licitacion.get('codigo', '')

    exito_alguno = False
    for to_number in destinatarios:
        # 1) Meta WhatsApp Cloud API (plantilla aprobada, no depende de sandbox ni de ventana de 24h)
        if _enviar_meta_template(to_number, 'nueva_licitacion_v2', [nombre, organismo, monto, cierre, codigo], button_param=codigo):
            exito_alguno = True
            continue

        # 2) Fallback: Twilio sandbox (solo funciona para el número principal conectado al sandbox)
        try:
            account_sid = config.get('twilio_sid')
            auth_token = config.get('twilio_token')
            from_number = config.get('twilio_numero', '+14155238886')

            if not all([account_sid, auth_token]):
                logger.warning("Twilio no configurado, saltando alerta WhatsApp")
                continue

            client = Client(account_sid, auth_token)
            mensaje = formatear_mensaje(licitacion)

            message = client.messages.create(
                body=mensaje,
                from_=f'whatsapp:{from_number}',
                to=f'whatsapp:{to_number}'
            )

            logger.info(f"✅ WhatsApp (Twilio fallback) enviado: {message.sid} para licitación {codigo}")
            exito_alguno = True

        except Exception as e:
            logger.error(f"❌ Error enviando WhatsApp a {to_number}: {e}")

    return exito_alguno

def enviar_alerta_resultado(licitacion, ganamos, ganador_nombre, ganador_monto, config):
    """Alerta prioritaria: se resolvió una licitación donde postulamos."""
    destinatarios = _destinatarios(config)
    if not destinatarios:
        return False

    nombre = licitacion.get('nombre', 'Sin nombre')[:80]
    organismo = licitacion.get('organismo', 'Desconocido')[:60]
    codigo = licitacion.get('codigo', '')
    monto_fmt = f"${int(ganador_monto):,.0f}".replace(',', '.') if ganador_monto else 'No informado'

    exito_alguno = False
    for to_number in destinatarios:
        # 1) Meta WhatsApp Cloud API (plantilla aprobada)
        if ganamos:
            if _enviar_meta_template(to_number, 'resultado_ganado_v2', [nombre, organismo, codigo], button_param=codigo):
                exito_alguno = True
                continue
        else:
            if _enviar_meta_template(to_number, 'resultado_perdido_v2', [nombre, organismo, codigo, ganador_nombre or 'No informado', monto_fmt], button_param=codigo):
                exito_alguno = True
                continue

        # 2) Fallback: Twilio sandbox
        try:
            account_sid = config.get('twilio_sid')
            auth_token = config.get('twilio_token')
            from_number = config.get('twilio_numero', '+14155238886')

            if not all([account_sid, auth_token]):
                logger.warning("Twilio no configurado, saltando alerta de resultado")
                continue

            link_panel = f"{PANEL_URL}/detalle/{codigo}"
            if ganamos:
                titulo = "🏆 *¡GANASTE UNA LICITACIÓN!*"
                detalle = "¡Felicitaciones! Fuiste seleccionado como proveedor."
            else:
                titulo = "❌ *Licitación adjudicada a otro proveedor*"
                detalle = f"Ganador: *{ganador_nombre or 'No informado'}*"
                if ganador_monto:
                    detalle += f"\nMonto: ${int(ganador_monto):,.0f}".replace(',', '.')

            mensaje = f"""{titulo}

📋 *{nombre}*

🏛️ {organismo}
🔢 {codigo}

{detalle}

🖥️ *Ver en panel:*
{link_panel}

_Licitando — Monitor ChileCompra_"""

            client = Client(account_sid, auth_token)
            message = client.messages.create(
                body=mensaje,
                from_=f'whatsapp:{from_number}',
                to=f'whatsapp:{to_number}'
            )
            logger.info(f"✅ Alerta de resultado (Twilio fallback) enviada: {message.sid} para {codigo} (ganamos={ganamos})")
            exito_alguno = True
        except Exception as e:
            logger.error(f"❌ Error enviando alerta de resultado a {to_number}: {e}")

    return exito_alguno

def enviar_resumen_turno(fecha_str, nuevas_hoy, alertas_hoy, config):
    """Mensaje de "fin de turno" que se manda de lunes a viernes cuando el
    scraper deja de estar activo por el día (20:00)."""
    destinatarios = _destinatarios(config)
    if not destinatarios:
        return False
    exito_alguno = False
    for to_number in destinatarios:
        if _enviar_meta_template(to_number, 'fin_turno_licitaciones_v1', [fecha_str, str(nuevas_hoy), str(alertas_hoy)]):
            exito_alguno = True
        else:
            logger.warning(f"No se pudo enviar el resumen de fin de turno a {to_number}")
    return exito_alguno
