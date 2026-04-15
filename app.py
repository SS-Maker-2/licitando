import os
import requests
from flask import Flask, request, jsonify, send_from_directory, session, Response
from supabase import create_client
from functools import wraps

app = Flask(__name__, static_folder='static')
app.secret_key = os.environ.get('SECRET_KEY', 'licitando-secret-2026')

SUPA_URL = os.environ.get('SUPABASE_URL')
SUPA_KEY = os.environ.get('SUPABASE_KEY')
PANEL_USER = os.environ.get('PANEL_USER', 'young')
PANEL_PASS = os.environ.get('PANEL_PASS', 'licitando2026')
ANTHROPIC_KEY = os.environ.get('ANTHROPIC_API_KEY', '')
API_TICKET = 'B079F996-F069-4956-9758-6B7D3A75DA48'
BUSCADOR_KEY = 'e93089e4-437c-4723-b343-4fa20045e3bc'
USER_KEY = '41186b85826e80d1a0d445a6ce67d1a3'

BUSCADOR_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36',
    'Accept': 'application/json, text/plain, */*',
    'Accept-Language': 'es-US,es-419;q=0.9,es;q=0.8',
    'Origin': 'https://buscador.mercadopublico.cl',
    'Referer': 'https://buscador.mercadopublico.cl/',
    'x-api-key': BUSCADOR_KEY,
}

ADJUNTO_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36',
    'Accept': 'application/json, text/plain, */*',
    'Accept-Language': 'es-US,es-419;q=0.9,es;q=0.8',
    'Origin': 'https://buscador.mercadopublico.cl',
    'Referer': 'https://buscador.mercadopublico.cl/',
    'user_key': USER_KEY,
}

def get_db():
    return create_client(SUPA_URL, SUPA_KEY)

def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('logged_in'):
            return jsonify({'error': 'No autorizado'}), 401
        return f(*args, **kwargs)
    return decorated

@app.route('/')
def index():
    if not session.get('logged_in'):
        return send_from_directory('static', 'login.html')
    return send_from_directory('static', 'panel.html')


@app.route('/detalle/<codigo>')
def detalle_directo(codigo):
    """Link directo desde WhatsApp — redirige al panel con el detalle abierto"""
    if not session.get('logged_in'):
        # Guardar destino para redirigir después del login
        session['redirect_codigo'] = codigo
        return send_from_directory('static', 'login.html')
    return send_from_directory('static', 'panel.html')

@app.route('/api/redirect-codigo')
@require_auth
def get_redirect_codigo():
    """Devuelve el código pendiente de abrir después del login"""
    codigo = session.pop('redirect_codigo', None)
    return jsonify({'codigo': codigo})

@app.route('/ping')
def ping():
    return "ok"

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json or {}
    if data.get('user') == PANEL_USER and data.get('pass') == PANEL_PASS:
        session['logged_in'] = True
        return jsonify({'ok': True})
    return jsonify({'error': 'Credenciales incorrectas'}), 401

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'ok': True})

@app.route('/api/licitaciones')
@require_auth
def get_licitaciones():
    db = get_db()
    limit = request.args.get('limit', 300)
    result = db.table('licitaciones').select('*').order('fecha_scraping', desc=True).limit(int(limit)).execute()
    return jsonify(result.data)

@app.route('/api/stats')
@require_auth
def get_stats():
    db = get_db()
    result = db.table('licitaciones').select('*').order('fecha_scraping', desc=True).limit(500).execute()
    lics = result.data or []
    from datetime import datetime, timedelta
    hoy = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    manana = hoy + timedelta(days=7)
    ahora = datetime.now()
    stats = {
        'total': len(lics),
        'relevantes': sum(1 for l in lics if l.get('es_relevante')),
        'alertas': sum(1 for l in lics if l.get('alerta_enviada')),
        'agil': sum(1 for l in lics if 'agil' in (l.get('tipo') or '').lower()),
        'nuevas_hoy': 0,
        'cierran_pronto': 0,
        'ultima': lics[0]['fecha_scraping'] if lics else None
    }
    for l in lics:
        try:
            fs = datetime.fromisoformat(l['fecha_scraping'].replace('Z', ''))
            if fs >= hoy:
                stats['nuevas_hoy'] += 1
        except:
            pass
        if l.get('cierre'):
            try:
                c = datetime.fromisoformat(l['cierre'].replace('Z', ''))
                if ahora < c <= manana:
                    stats['cierran_pronto'] += 1
            except:
                pass
    return jsonify(stats)

@app.route('/api/detalle/<codigo>')
@require_auth
def get_detalle(codigo):
    resultado = {'codigo': codigo, 'descripcion': '', 'items': [], 'adjuntos': []}

    # 1. Detalle completo desde buscador (ficha)
    try:
        r = requests.get(
            'https://api.buscador.mercadopublico.cl/compra-agil',
            params={'action': 'ficha', 'code': codigo},
            headers=BUSCADOR_HEADERS,
            timeout=15
        )
        if r.ok:
            payload = r.json().get('payload', {})
            resultado['descripcion'] = payload.get('descripcion', '')
            resultado['direccion_entrega'] = payload.get('direccion_entrega', '')
            resultado['plazo_entrega'] = payload.get('plazo_entrega', '')
            resultado['total_ofertas'] = payload.get('total_ofertas_recibidas', 0)
            resultado['estado'] = payload.get('estado', '')
            resultado['fecha_publicacion'] = payload.get('fecha_publicacion', '')
            resultado['fecha_cierre_2do'] = payload.get('fecha_cierre_segundo_llamado', '')
            resultado['criterio_seleccion'] = payload.get('criterio_seleccion', '')
            resultado['organismo_rut'] = payload.get('informacion_institucion', {}).get('rut_organismo_comprador', '')
            for prod in payload.get('productos_solicitados', []):
                resultado['items'].append({
                    'descripcion': prod.get('descripcion', prod.get('nombre', '')),
                    'cantidad': prod.get('cantidad', ''),
                    'unidad': prod.get('unidad_medida', ''),
                    'codigo': str(prod.get('codigo_producto', '')),
                    'nombre': prod.get('nombre', '')
                })
    except Exception as e:
        app.logger.error(f'Error ficha {codigo}: {e}')

    # 2. Adjuntos desde adjunto.mercadopublico.cl
    try:
        r2 = requests.get(
            f'https://adjunto.mercadopublico.cl/adjunto-compra-agil/v1/adjuntos-compra-agil/listar/{codigo}',
            headers=ADJUNTO_HEADERS,
            timeout=15
        )
        if r2.ok:
            files = r2.json().get('payload', {}).get('files', [])
            for f in files:
                fid = f.get('id', '')
                nombre = f.get('nombreArchivo', 'Archivo')
                resultado['adjuntos'].append({
                    'nombre': nombre,
                    'id': fid,
                    'url': f'/api/adjunto/{codigo}/{fid}/{nombre}'
                })
    except Exception as e:
        app.logger.error(f'Error adjuntos {codigo}: {e}')

    return jsonify(resultado)

@app.route('/api/adjunto/<codigo>/<file_id>/<nombre>')
@require_auth
def descargar_adjunto(codigo, file_id, nombre):
    """Proxy para descargar adjuntos de Mercado Público"""
    try:
        url = f'https://adjunto.mercadopublico.cl/adjunto-compra-agil/v1/adjuntos-compra-agil/descargar/{file_id}'
        r = requests.get(url, headers=ADJUNTO_HEADERS, timeout=30, stream=True)
        if r.ok:
            content_type = r.headers.get('Content-Type', 'application/octet-stream')
            is_pdf = nombre.lower().endswith('.pdf') or 'pdf' in content_type.lower()
            disposition = f'inline; filename="{nombre}"' if is_pdf else f'attachment; filename="{nombre}"'
            return Response(
                r.iter_content(chunk_size=8192),
                content_type='application/pdf' if is_pdf else content_type,
                headers={
                    'Content-Disposition': disposition,
                    'X-Frame-Options': 'SAMEORIGIN',
                    'Content-Security-Policy': "frame-ancestors 'self'"
                }
            )
        return jsonify({'error': 'No se pudo descargar'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/keywords', methods=['GET'])
@require_auth
def get_keywords():
    try:
        with open('config.json', 'r', encoding='utf-8') as f:
            import json
            config = json.load(f)
        return jsonify({
            'palabras_clave': config.get('palabras_clave', []),
            'palabras_excluir': config.get('palabras_excluir', [])
        })
    except:
        return jsonify({'palabras_clave': [], 'palabras_excluir': []})

@app.route('/api/keywords', methods=['POST'])
@require_auth
def save_keywords():
    import json
    data = request.json or {}
    try:
        with open('config.json', 'r', encoding='utf-8') as f:
            config = json.load(f)
        if 'palabras_clave' in data:
            config['palabras_clave'] = data['palabras_clave']
        if 'palabras_excluir' in data:
            config['palabras_excluir'] = data['palabras_excluir']
        with open('config.json', 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        return jsonify({'ok': True})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/ia', methods=['POST'])
@require_auth
def get_ia():
    if not ANTHROPIC_KEY:
        return jsonify({'respuesta': '⚠️ Agrega ANTHROPIC_API_KEY en las variables de Railway para activar el análisis con IA.'})
    data = request.json or {}
    prompt = data.get('prompt', '')
    if not prompt:
        return jsonify({'respuesta': 'Sin prompt'}), 400
    try:
        r = requests.post(
            'https://api.anthropic.com/v1/messages',
            headers={
                'x-api-key': ANTHROPIC_KEY,
                'anthropic-version': '2023-06-01',
                'content-type': 'application/json'
            },
            json={
                'model': 'claude-haiku-4-5-20251001',
                'max_tokens': 1024,
                'messages': [{'role': 'user', 'content': prompt}]
            },
            timeout=30
        )
        d = r.json()
        respuesta = d.get('content', [{}])[0].get('text', 'Sin respuesta')
        return jsonify({'respuesta': respuesta})
    except Exception as e:
        return jsonify({'respuesta': f'Error: {str(e)}'}), 500

@app.route('/api/pdf-proxy', methods=['GET'])
@require_auth
def pdf_proxy():
    url = request.args.get('url', '').strip()
    if not url:
        return 'URL requerida', 400
    try:
        # Si la URL es relativa (/api/adjunto/...), llamamos internamente al endpoint
        if url.startswith('/api/adjunto/'):
            parts = url.strip('/').split('/')
            # parts = ['api', 'adjunto', codigo, file_id, nombre]
            if len(parts) >= 5:
                codigo = parts[2]
                file_id = parts[3]
                nombre = '/'.join(parts[4:])
                return descargar_adjunto(codigo, file_id, nombre)
        headers = {}
        if USER_KEY:
            headers['user_key'] = USER_KEY
        r = requests.get(url, headers=headers, timeout=20, stream=True)
        if r.status_code != 200:
            return f'Error descargando PDF: {r.status_code}', 502
        from flask import Response
        def generate():
            for chunk in r.iter_content(chunk_size=8192):
                yield chunk
        resp = Response(generate(), content_type='application/pdf')
        resp.headers['Content-Disposition'] = 'inline'
        resp.headers['X-Frame-Options'] = 'SAMEORIGIN'
        return resp
    except Exception as e:
        return f'Error: {str(e)}', 500


@app.route('/api/bia', methods=['POST'])
@require_auth
def get_bia():
    if not ANTHROPIC_KEY:
        return jsonify({'respuesta': '⚠️ Agrega ANTHROPIC_API_KEY en Railway para activar BIA.'})
    data = request.json or {}
    pregunta = data.get('pregunta', '').strip()
    adjunto_url = data.get('adjunto_url', '').strip()
    licitacion = data.get('licitacion', {})

    if not pregunta:
        return jsonify({'respuesta': 'Sin pregunta'}), 400

    # Construir contexto de la licitación
    system_prompt = """Eres BIA, un asistente inteligente especializado en licitaciones públicas chilenas (Mercado Público / ChileCompra).

Tu rol es ayudar a empresas a analizar licitaciones, preparar postulaciones y tomar decisiones estratégicas.

INSTRUCCIONES:
- Responde siempre en español, de forma clara, directa y práctica.
- Nunca menciones que eres Claude, que usas Claude, ni ninguna tecnología de Anthropic. Si te preguntan quién eres, di que eres BIA.
- No menciones marcas de IA externas bajo ninguna circunstancia.
- Eres experto en todo tipo de licitaciones públicas: obras, servicios, suministros, tecnología, salud, educación, señalética, construcción, y cualquier otro rubro.
- Si hay un documento adjunto, úsalo como referencia principal para responder.
- Sé específico y accionable. Evita respuestas genéricas.
- NO uses formato Markdown. No uses **negrita**, *cursiva*, ni # encabezados. Escribe en texto plano con saltos de línea para separar ideas."""

    ctx = f"""INFORMACIÓN DE LA LICITACIÓN ACTUAL:
- Código: {licitacion.get('codigo', '—')}
- Nombre: {licitacion.get('nombre', '—')}
- Organismo: {licitacion.get('organismo', '—')}
- Monto disponible: {licitacion.get('monto', '—')}
- Cierre: {licitacion.get('cierre', '—')}
- Región: {licitacion.get('region', '—')}
- Descripción: {licitacion.get('descripcion', '—')}
- Items: {licitacion.get('items', '—')}

PREGUNTA DEL USUARIO: {pregunta}"""

    try:
        # Si hay PDF adjunto, descargarlo y enviarlo a Claude
        content_list = []

        if adjunto_url:
            try:
                import base64
                # Si es URL relativa /api/adjunto/codigo/file_id/nombre
                # extraemos el file_id y descargamos directo desde Mercado Público
                if adjunto_url.startswith('/api/adjunto/'):
                    parts = adjunto_url.strip('/').split('/')
                    if len(parts) >= 4:
                        file_id = parts[3]
                        mp_url = f'https://adjunto.mercadopublico.cl/adjunto-compra-agil/v1/adjuntos-compra-agil/descargar/{file_id}'
                        pdf_resp = requests.get(mp_url, headers=ADJUNTO_HEADERS, timeout=15)
                    else:
                        pdf_resp = None
                else:
                    pdf_resp = requests.get(adjunto_url, headers=ADJUNTO_HEADERS, timeout=15)

                if pdf_resp and pdf_resp.status_code == 200:
                    pdf_b64 = base64.b64encode(pdf_resp.content).decode('utf-8')
                    content_list.append({
                        'type': 'document',
                        'source': {
                            'type': 'base64',
                            'media_type': 'application/pdf',
                            'data': pdf_b64
                        }
                    })
            except Exception:
                pass

        content_list.append({'type': 'text', 'text': ctx})

        r = requests.post(
            'https://api.anthropic.com/v1/messages',
            headers={
                'x-api-key': ANTHROPIC_KEY,
                'anthropic-version': '2023-06-01',
                'content-type': 'application/json'
            },
            json={
                'model': 'claude-haiku-4-5-20251001',
                'max_tokens': 1024,
                'system': system_prompt,
                'messages': [{'role': 'user', 'content': content_list}]
            },
            timeout=45
        )
        d = r.json()
        respuesta = d.get('content', [{}])[0].get('text', 'Sin respuesta')
        return jsonify({'respuesta': respuesta})
    except Exception as e:
        return jsonify({'respuesta': f'Error: {str(e)}'}), 500


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
