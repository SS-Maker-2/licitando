import os
from flask import Flask, request, jsonify, send_from_directory, session
from supabase import create_client
from functools import wraps

app = Flask(__name__, static_folder='static')
app.secret_key = os.environ.get('SECRET_KEY', 'licitando-secret-2026')

SUPA_URL = os.environ.get('SUPABASE_URL')
SUPA_KEY = os.environ.get('SUPABASE_KEY')
PANEL_USER = os.environ.get('PANEL_USER', 'young')
PANEL_PASS = os.environ.get('PANEL_PASS', 'licitando2026')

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

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
