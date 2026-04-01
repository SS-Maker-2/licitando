import os
import requests
from flask import Flask, request, jsonify, send_from_directory, session
from supabase import create_client
from functools import wraps

app = Flask(__name__, static_folder='static')
app.secret_key = os.environ.get('SECRET_KEY', 'licitando-secret-2026')

SUPA_URL = os.environ.get('SUPABASE_URL')
SUPA_KEY = os.environ.get('SUPABASE_KEY')
PANEL_USER = os.environ.get('PANEL_USER', 'young')
PANEL_PASS = os.environ.get('PANEL_PASS', 'licitando2026')
ANTHROPIC_KEY = os.environ.get('ANTHROPIC_API_KEY', '')
API_TICKET = os.environ.get('API_TICKET', 'B079F996-F069-4956-9758-6B7D3A75DA48')
BUSCADOR_KEY = os.environ.get('BUSCADOR_KEY', 'e93089e4-437c-4723-b343-4fa20045e3bc')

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
    limit = request.args.get('limit', 200)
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
    """Obtiene detalle completo de una licitación: descripción, items y adjuntos"""
    resultado = {
        'codigo': codigo,
        'descripcion': None,
        'items': [],
        'adjuntos': []
    }
    try:
        # Buscar en API oficial ChileCompra (tiene descripción, items, adjuntos)
        r = requests.get(
            'https://api.mercadopublico.cl/servicios/v1/publico/licitaciones.json',
            params={'ticket': API_TICKET, 'codigo': codigo},
            timeout=15
        )
        if r.ok:
            data = r.json()
            listado = data.get('Listado', [])
            if listado:
                lic = listado[0]
                resultado['descripcion'] = lic.get('Descripcion', '')
                # Items
                items_raw = lic.get('Items', {}).get('Listado', [])
                for item in items_raw:
                    resultado['items'].append({
                        'descripcion': item.get('Descripcion', ''),
                        'cantidad': item.get('Cantidad', ''),
                        'unidad': item.get('UnidadMedida', ''),
                        'codigo': item.get('CodigoProducto', '')
                    })
                # Adjuntos
                adjs_raw = lic.get('Adjuntos', {}).get('Listado', [])
                for adj in adjs_raw:
                    resultado['adjuntos'].append({
                        'nombre': adj.get('Nombre', 'Archivo'),
                        'url': adj.get('URL', '')
                    })
    except Exception as e:
        pass

    # Si no tiene adjuntos desde API oficial, intentar desde buscador
    if not resultado['adjuntos']:
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 Chrome/146.0.0.0',
                'Accept': 'application/json',
                'Origin': 'https://buscador.mercadopublico.cl',
                'Referer': 'https://buscador.mercadopublico.cl/',
                'x-api-key': BUSCADOR_KEY,
            }
            r2 = requests.get(
                f'https://api.buscador.mercadopublico.cl/compra-agil/{codigo}',
                headers=headers, timeout=15
            )
            if r2.ok:
                d2 = r2.json()
                payload = d2.get('payload', {})
                if not resultado['descripcion']:
                    resultado['descripcion'] = payload.get('descripcion', '')
                for adj in payload.get('adjuntos', []):
                    resultado['adjuntos'].append({
                        'nombre': adj.get('nombre', 'Archivo'),
                        'url': adj.get('url', '')
                    })
                for item in payload.get('items', []):
                    if not resultado['items']:
                        resultado['items'].append({
                            'descripcion': item.get('descripcion', ''),
                            'cantidad': item.get('cantidad', ''),
                            'unidad': item.get('unidad', ''),
                            'codigo': item.get('codigo', '')
                        })
        except:
            pass

    return jsonify(resultado)

@app.route('/api/ia', methods=['POST'])
@require_auth
def get_ia():
    """Análisis con IA usando Claude API"""
    if not ANTHROPIC_KEY:
        return jsonify({'respuesta': '⚠️ API key de IA no configurada. Agrega ANTHROPIC_API_KEY en las variables de Railway.'})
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

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
