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
API_TICKET = 'B079F996-F069-4956-9758-6B7D3A75DA48'
BUSCADOR_KEY = 'e93089e4-437c-4723-b343-4fa20045e3bc'

BUSCADOR_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36',
    'Accept': 'application/json, text/plain, */*',
    'Accept-Language': 'es-US,es-419;q=0.9,es;q=0.8',
    'Origin': 'https://buscador.mercadopublico.cl',
    'Referer': 'https://buscador.mercadopublico.cl/',
    'x-api-key': BUSCADOR_KEY,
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
    es_cot = 'COT' in codigo.upper()

    if es_cot:
        # Compra Ágil — usar buscador
        try:
            r = requests.get(
                f'https://api.buscador.mercadopublico.cl/compra-agil/{codigo}',
                headers=BUSCADOR_HEADERS, timeout=15
            )
            if r.ok:
                d = r.json()
                payload = d.get('payload', d)
                resultado['descripcion'] = payload.get('descripcion', payload.get('description', ''))
                for item in payload.get('items', []):
                    resultado['items'].append({
                        'descripcion': item.get('descripcion', item.get('nombre', '')),
                        'cantidad': item.get('cantidad', ''),
                        'unidad': item.get('unidad', item.get('unidadMedida', '')),
                        'codigo': item.get('codigo', item.get('codigoProducto', ''))
                    })
                for adj in payload.get('adjuntos', payload.get('attachments', [])):
                    resultado['adjuntos'].append({
                        'nombre': adj.get('nombre', adj.get('name', 'Archivo')),
                        'url': adj.get('url', adj.get('URL', ''))
                    })
        except Exception as e:
            app.logger.error(f'Error detalle buscador {codigo}: {e}')

        # Si no trajo nada, intentar con el id numérico desde DB Supabase
        if not resultado['descripcion']:
            try:
                db = get_db()
                res = db.table('licitaciones').select('*').eq('codigo', codigo).execute()
                if res.data:
                    lic = res.data[0]
                    resultado['descripcion'] = lic.get('nombre', '')
            except:
                pass
    else:
        # Licitación normal — API oficial ChileCompra
        try:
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
                    for item in lic.get('Items', {}).get('Listado', []):
                        resultado['items'].append({
                            'descripcion': item.get('Descripcion', ''),
                            'cantidad': item.get('Cantidad', ''),
                            'unidad': item.get('UnidadMedida', ''),
                            'codigo': item.get('CodigoProducto', '')
                        })
                    for adj in lic.get('Adjuntos', {}).get('Listado', []):
                        resultado['adjuntos'].append({
                            'nombre': adj.get('Nombre', 'Archivo'),
                            'url': adj.get('URL', '')
                        })
        except Exception as e:
            app.logger.error(f'Error detalle API {codigo}: {e}')

    return jsonify(resultado)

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

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
