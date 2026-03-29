import logging
from twilio.rest import Client

logger = logging.getLogger(__name__)

def formatear_mensaje(licitacion):
    """Formatea el mensaje de WhatsApp con los datos de la licitación"""
    nombre = licitacion.get('nombre', 'Sin nombre')[:80]
    organismo = licitacion.get('organismo', 'Desconocido')[:60]
    cierre = licitacion.get('cierre', 'No especificado')
    monto = licitacion.get('monto', 'No especificado')
    codigo = licitacion.get('codigo', '')
    link = licitacion.get('link', 'https://www.mercadopublico.cl')
    
    mensaje = f"""🔔 *Nueva Compra Ágil Detectada*

📋 *{nombre}*

🏛️ {organismo}
💰 Monto: {monto}
📅 Cierre: {cierre}
🔢 Código: {codigo}

🔗 {link}

_Enviado por tu Monitor ChileCompra_"""
    
    return mensaje

def enviar_alerta_whatsapp(licitacion, config):
    """
    Envía alerta por WhatsApp usando Twilio.
    
    config debe tener:
    - twilio_sid: Account SID de Twilio
    - twilio_token: Auth Token de Twilio
    - twilio_numero: Número Twilio WhatsApp (ej: +14155238886)
    - mi_whatsapp: Tu número (ej: +56912345678)
    """
    try:
        account_sid = config.get('twilio_sid')
        auth_token = config.get('twilio_token')
        from_number = config.get('twilio_numero', '+14155238886')  # Sandbox por defecto
        to_number = config.get('mi_whatsapp')
        
        if not all([account_sid, auth_token, to_number]):
            logger.warning("Twilio no configurado, saltando alerta WhatsApp")
            return False
        
        client = Client(account_sid, auth_token)
        mensaje = formatear_mensaje(licitacion)
        
        message = client.messages.create(
            body=mensaje,
            from_=f'whatsapp:{from_number}',
            to=f'whatsapp:{to_number}'
        )
        
        logger.info(f"✅ WhatsApp enviado: {message.sid} para licitación {licitacion.get('codigo')}")
        return True
    
    except Exception as e:
        logger.error(f"❌ Error enviando WhatsApp: {e}")
        return False

def enviar_resumen_diario(licitaciones_nuevas, config):
    """Envía un resumen diario si hay licitaciones relevantes del día"""
    if not licitaciones_nuevas:
        return
    
    try:
        account_sid = config.get('twilio_sid')
        auth_token = config.get('twilio_token')
        from_number = config.get('twilio_numero', '+14155238886')
        to_number = config.get('mi_whatsapp')
        
        if not all([account_sid, auth_token, to_number]):
            return
        
        client = Client(account_sid, auth_token)
        
        resumen = f"📊 *Resumen del día - ChileCompra*\n\n"
        resumen += f"Se encontraron *{len(licitaciones_nuevas)} licitaciones relevantes* hoy:\n\n"
        
        for i, lic in enumerate(licitaciones_nuevas[:5], 1):
            resumen += f"{i}. {lic.get('nombre', '')[:50]}...\n"
            resumen += f"   💰 {lic.get('monto', 'N/A')} | 📅 {lic.get('cierre', 'N/A')}\n\n"
        
        if len(licitaciones_nuevas) > 5:
            resumen += f"_...y {len(licitaciones_nuevas) - 5} más. Ver panel completo._"
        
        client.messages.create(
            body=resumen,
            from_=f'whatsapp:{from_number}',
            to=f'whatsapp:{to_number}'
        )
        
        logger.info("✅ Resumen diario enviado")
    
    except Exception as e:
        logger.error(f"❌ Error enviando resumen: {e}")
