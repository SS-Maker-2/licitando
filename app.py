import os
import secrets
import requests
from datetime import timedelta
from flask import Flask, request, jsonify, send_from_directory, session, Response, send_file, make_response
from werkzeug.middleware.proxy_fix import ProxyFix
from supabase import create_client
from functools import wraps
from pdf_cotizacion import generar_cotizacion, generar_cotizacion_rojo

# Cola en memoria para cotizaciones pendientes (user_id → datos)
_ext_queue = {}
# Bearer tokens de MP capturados por la extensión (user_id → 'Bearer xxx')
_mp_tokens = {}

app = Flask(__name__, static_folder='static')
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)  # Railway reverse proxy

app.secret_key = os.environ.get('SECRET_KEY', 'licitando-secret-2026')
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=30)
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = True
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_REFRESH_EACH_REQUEST'] = True

SUPA_URL = os.environ.get('SUPABASE_URL')
SUPA_KEY = os.environ.get('SUPABASE_KEY')
SUPA_SERVICE_KEY = os.environ.get('SUPABASE_SERVICE_KEY', '')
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

def get_admin_db():
    return create_client(SUPA_URL, SUPA_SERVICE_KEY)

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
    if not session.get('logged_in'):
        session['redirect_codigo'] = codigo
        return send_from_directory('static', 'login.html')
    return send_from_directory('static', 'panel.html')

@app.route('/api/redirect-codigo')
@require_auth
def get_redirect_codigo():
    codigo = session.pop('redirect_codigo', None)
    return jsonify({'codigo': codigo})

@app.route('/ping')
def ping():
    return "ok"

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json or {}
    email = data.get('email', '').strip()
    password = data.get('password', '').strip()
    if not email or not password:
        return jsonify({'error': 'Email y contraseña requeridos'}), 400
    try:
        r = requests.post(
            f'{SUPA_URL}/auth/v1/token?grant_type=password',
            headers={'Content-Type': 'application/json', 'apikey': SUPA_KEY},
            json={'email': email, 'password': password},
            timeout=15
        )
        if not r.ok:
            return jsonify({'error': 'Credenciales incorrectas'}), 401
        auth_data = r.json()
        user_id = auth_data.get('user', {}).get('id')
        if not user_id:
            return jsonify({'error': 'Error de autenticación'}), 401
        db = get_admin_db()
        prof_result = db.table('profiles').select('*').eq('id', user_id).execute()
        if not prof_result.data:
            return jsonify({'error': 'Sin perfil asignado'}), 401
        profile = prof_result.data[0]
        if not profile.get('activo', True):
            return jsonify({'error': 'Usuario desactivado'}), 401
        session.permanent = True
        session['logged_in'] = True
        session['user_id'] = user_id
        session['email'] = email
        session['rol'] = profile.get('rol', 'readonly')
        session['nombre'] = profile.get('nombre', email)

        # Generar / recuperar ext_token para la extensión Chrome
        ext_token = profile.get('ext_token') or secrets.token_urlsafe(32)
        if not profile.get('ext_token'):
            try:
                db.table('profiles').update({'ext_token': ext_token}).eq('id', user_id).execute()
            except Exception:
                pass

        resp = make_response(jsonify({'ok': True, 'rol': session['rol'], 'nombre': session['nombre']}))
        resp.set_cookie('licitando_ext', ext_token,
                        max_age=30 * 24 * 3600,
                        samesite='Lax',
                        secure=True,
                        httponly=False)   # legible por la extensión Chrome
        return resp
    except Exception as e:
        app.logger.error(f'Login error: {e}')
        return jsonify({'error': 'Error al conectar con el servidor'}), 500

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'ok': True})

@app.route('/api/me')
@require_auth
def get_me():
    if not session.get('rol'):
        session.clear()
        return jsonify({'error': 'Sesión inválida'}), 401
    return jsonify({
        'email': session.get('email', ''),
        'rol': session.get('rol', 'readonly'),
        'nombre': session.get('nombre', '')
    })

@app.route('/api/licitaciones')
@require_auth
def get_licitaciones():
    db = get_db()
    limit = request.args.get('limit', 300)
    result = db.table('licitaciones').select('*').gte('fecha_scraping', '2026-06-10').order('fecha_scraping', desc=True).limit(int(limit)).execute()
    lics = result.data or []
    if session.get('rol') not in ('admin', 'socio'):
        for l in lics:
            l['monto'] = '—'
    return jsonify(lics)

@app.route('/api/stats')
@require_auth
def get_stats():
    db = get_db()
    result = db.table('licitaciones').select('*').gte('fecha_scraping', '2026-06-10').order('fecha_scraping', desc=True).limit(500).execute()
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
    resultado = {'codigo': codigo, 'descripcion': '', 'items': [], 'adjuntos': [], 'cotizaciones': []}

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
            for prov in payload.get('proveedores_cotizando', []) or []:
                resultado['cotizaciones'].append({
                    'razon_social': prov.get('razon_social', ''),
                    'rut_proveedor': prov.get('rut_proveedor', ''),
                    'valor_neto': prov.get('valor_neto', 0),
                    'monto_total': prov.get('monto_total', 0),
                    'seleccionado': bool(prov.get('proveedor_seleccionado')),
                    'fecha_creacion': prov.get('fecha_creacion', ''),
                })
            if resultado.get('cotizaciones'):
                resultado['cotizaciones'].sort(key=lambda c: c.get('monto_total') or 0)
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

def _content_disposition(nombre, inline):
    """Arma un header Content-Disposition seguro para latin-1 (headers HTTP),
    con fallback ASCII y filename* UTF-8 (RFC 5987/6266) para nombres con
    tildes u otros caracteres no-ASCII (MP a veces entrega unicode NFD, p.ej.
    'n' + tilde combinante en vez de 'ñ' precompuesta)."""
    import unicodedata
    from urllib.parse import quote
    tipo = 'inline' if inline else 'attachment'
    nombre_nfc = unicodedata.normalize('NFC', nombre)
    ascii_name = nombre_nfc.encode('ascii', 'ignore').decode('ascii').strip() or 'archivo.pdf'
    return f"{tipo}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(nombre_nfc)}"

@app.route('/api/adjunto/<codigo>/<file_id>/<nombre>')
@require_auth
def descargar_adjunto(codigo, file_id, nombre):
    try:
        url = f'https://adjunto.mercadopublico.cl/adjunto-compra-agil/v1/adjuntos-compra-agil/descargar/{file_id}'
        r = requests.get(url, headers=ADJUNTO_HEADERS, timeout=30, stream=True)
        if r.ok:
            content_type = r.headers.get('Content-Type', 'application/octet-stream')
            is_pdf = nombre.lower().endswith('.pdf') or 'pdf' in content_type.lower()
            disposition = _content_disposition(nombre, inline=is_pdf)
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

@app.route('/api/adjunto-preview')
@require_auth
def adjunto_preview():
    """Extrae texto de docx/xlsx/csv y lo devuelve para mostrarlo en el panel de BIA."""
    import base64, io
    url = request.args.get('url', '').strip()
    if not url:
        return jsonify({'error': 'Sin URL'}), 400
    try:
        # Resolver URL interna /api/adjunto/...
        if url.startswith('/api/adjunto/'):
            parts = url.strip('/').split('/')
            if len(parts) >= 4:
                file_id = parts[3]
                url = f'https://adjunto.mercadopublico.cl/adjunto-compra-agil/v1/adjuntos-compra-agil/descargar/{file_id}'
            else:
                return jsonify({'error': 'URL inválida'}), 400

        resp = requests.get(url, headers=ADJUNTO_HEADERS, timeout=20)
        if not resp.ok:
            return jsonify({'error': f'HTTP {resp.status_code}'}), 502

        content = resp.content
        ct = resp.headers.get('Content-Type', '')
        filename = url.split('/')[-1].split('?')[0] or 'adjunto'

        ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''

        # Imagen — devolver base64 para mostrar en <img>
        img_map = {'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'png': 'image/png', 'gif': 'image/gif', 'webp': 'image/webp'}
        if ext in img_map or any(t in ct for t in ('image/jpeg', 'image/png', 'image/gif', 'image/webp')):
            media = img_map.get(ext, 'image/jpeg')
            return jsonify({'tipo': 'imagen', 'media_type': media, 'data': base64.b64encode(content).decode()})

        # Excel
        if ext in ('xlsx', 'xls') or 'spreadsheet' in ct or 'excel' in ct:
            try:
                import openpyxl
                wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
                lineas = []
                for ws in wb.worksheets:
                    lineas.append(f'=== Hoja: {ws.title} ===')
                    for row in ws.iter_rows(values_only=True):
                        vals = [str(c) if c is not None else '' for c in row]
                        if any(v.strip() for v in vals):
                            lineas.append('\t'.join(vals))
                return jsonify({'tipo': 'texto', 'texto': '\n'.join(lineas)})
            except Exception as ex:
                return jsonify({'error': f'Error leyendo Excel: {ex}'}), 500

        # Word
        if ext == 'docx' or 'wordprocessingml' in ct or 'msword' in ct:
            try:
                texto = _extraer_docx(content)
                return jsonify({'tipo': 'texto', 'texto': texto})
            except Exception as ex:
                return jsonify({'error': f'Error leyendo Word: {ex}'}), 500

        # CSV / TXT
        if ext in ('csv', 'txt') or 'text/' in ct:
            texto = content.decode('utf-8', errors='replace')
            return jsonify({'tipo': 'texto', 'texto': texto})

        return jsonify({'tipo': 'binario', 'nombre': filename})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/keywords', methods=['GET'])
@require_auth
def get_keywords():
    try:
        _ensure_config_table()
        db = get_db()
        res = db.table('app_config').select('palabras_clave,palabras_excluir').eq('id', 1).execute()
        if res.data:
            row = res.data[0]
            return jsonify({
                'palabras_clave': row.get('palabras_clave') or [],
                'palabras_excluir': row.get('palabras_excluir') or []
            })
    except Exception as e:
        app.logger.error(f'Error leyendo keywords de Supabase: {e}')
    # Fallback si Supabase no responde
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
    if session.get('rol') != 'admin':
        return jsonify({'error': 'Sin permisos'}), 403
    data = request.json or {}
    try:
        _ensure_config_table()
        payload = {'id': 1}
        if 'palabras_clave' in data:
            payload['palabras_clave'] = data['palabras_clave']
        if 'palabras_excluir' in data:
            payload['palabras_excluir'] = data['palabras_excluir']
        db = get_admin_db()
        db.table('app_config').upsert(payload).execute()
        return jsonify({'ok': True})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/ia', methods=['POST'])
@require_auth
def get_ia():
    if session.get('rol') not in ('admin', 'socio'):
        return jsonify({'respuesta': '⚠️ Sin acceso a esta función.'})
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
        if url.startswith('/api/adjunto/'):
            parts = url.strip('/').split('/')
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


def _extraer_docx(content: bytes) -> str:
    """Extrae texto de un DOCX usando solo zipfile + xml.etree (sin python-docx ni lxml)."""
    import zipfile, io
    import xml.etree.ElementTree as etree
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as z:
            with z.open('word/document.xml') as f:
                tree = etree.parse(f)
        parrafos = []
        for para in tree.findall('.//w:p', ns):
            textos = [n.text or '' for n in para.findall('.//w:t', ns)]
            linea = ''.join(textos)
            if linea.strip():
                parrafos.append(linea)
        return '\n'.join(parrafos) or '(Documento sin texto extraíble)'
    except Exception as ex:
        return f'(Error al leer el documento: {ex})'


def _adjunto_to_content_block(content: bytes, content_type: str, filename: str) -> dict | None:
    """Convierte bytes de un adjunto al bloque de contenido correcto para la API de Claude."""
    import base64, io
    ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''

    # PDF
    if ext == 'pdf' or 'pdf' in content_type:
        return {'type': 'document', 'source': {'type': 'base64', 'media_type': 'application/pdf', 'data': base64.b64encode(content).decode()}}

    # Imágenes soportadas por Claude
    img_map = {'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'png': 'image/png', 'gif': 'image/gif', 'webp': 'image/webp'}
    if ext in img_map or any(t in content_type for t in ('image/jpeg', 'image/png', 'image/gif', 'image/webp')):
        media = img_map.get(ext, 'image/jpeg')
        return {'type': 'image', 'source': {'type': 'base64', 'media_type': media, 'data': base64.b64encode(content).decode()}}

    # Excel
    if ext in ('xlsx', 'xls') or 'spreadsheet' in content_type or 'excel' in content_type:
        try:
            import openpyxl
            wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
            lines = []
            for ws in wb.worksheets:
                lines.append(f'[Hoja: {ws.title}]')
                for row in ws.iter_rows(values_only=True):
                    row_vals = [str(c) if c is not None else '' for c in row]
                    if any(v.strip() for v in row_vals):
                        lines.append('\t'.join(row_vals))
            return {'type': 'text', 'text': f'[Archivo Excel: {filename}]\n' + '\n'.join(lines)}
        except Exception:
            return None

    # Word
    if ext == 'docx' or 'wordprocessingml' in content_type or 'msword' in content_type:
        try:
            text = _extraer_docx(content)
            return {'type': 'text', 'text': f'[Archivo Word: {filename}]\n{text}'}
        except Exception:
            return None

    # CSV / texto plano
    if ext in ('csv', 'txt') or 'text/' in content_type:
        try:
            text = content.decode('utf-8', errors='replace')
            return {'type': 'text', 'text': f'[Archivo {ext.upper()}: {filename}]\n{text}'}
        except Exception:
            return None

    return None


@app.route('/api/bia', methods=['POST'])
@require_auth
def get_bia():
    if session.get('rol') not in ('admin', 'socio'):
        return jsonify({'respuesta': '⚠️ Sin acceso a esta función.'})
    if not ANTHROPIC_KEY:
        return jsonify({'respuesta': '⚠️ Agrega ANTHROPIC_API_KEY en Railway para activar BIA.'})
    data = request.json or {}
    pregunta = data.get('pregunta', '').strip()
    adjunto_urls = data.get('adjunto_urls') or ([data.get('adjunto_url')] if data.get('adjunto_url') else [])
    adjunto_urls = [u for u in adjunto_urls if u]
    licitacion = data.get('licitacion', {})
    history = data.get('history', [])

    if not pregunta:
        return jsonify({'respuesta': 'Sin pregunta'}), 400

    system_prompt = """Eres BIA, un asistente inteligente especializado en licitaciones públicas chilenas (Mercado Público / ChileCompra).

Tu rol es ayudar a empresas a analizar licitaciones, preparar postulaciones y tomar decisiones estratégicas.

INSTRUCCIONES:
- Responde siempre en español, de forma clara, directa y práctica.
- Nunca menciones que eres Claude, que usas Claude, ni ninguna tecnología de Anthropic. Si te preguntan quién eres, di que eres BIA.
- No menciones marcas de IA externas bajo ninguna circunstancia.
- Eres experto en todo tipo de licitaciones públicas: obras, servicios, suministros, tecnología, salud, educación, señalética, construcción, y cualquier otro rubro.
- Si hay un documento adjunto, úsalo como referencia principal para responder.
- Sé específico y accionable. Evita respuestas genéricas."""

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
        import base64
        content_list = []

        for adj_url in adjunto_urls:
            try:
                if adj_url.startswith('/api/adjunto/'):
                    parts = adj_url.strip('/').split('/')
                    if len(parts) >= 4:
                        file_id = parts[3]
                        mp_url = f'https://adjunto.mercadopublico.cl/adjunto-compra-agil/v1/adjuntos-compra-agil/descargar/{file_id}'
                        adj_resp = requests.get(mp_url, headers=ADJUNTO_HEADERS, timeout=15)
                    else:
                        adj_resp = None
                else:
                    adj_resp = requests.get(adj_url, headers=ADJUNTO_HEADERS, timeout=15)

                if adj_resp and adj_resp.status_code == 200:
                    filename = adj_url.split('/')[-1].split('?')[0] or 'adjunto'
                    ct = adj_resp.headers.get('Content-Type', '')
                    block = _adjunto_to_content_block(adj_resp.content, ct, filename)
                    if block:
                        content_list.append(block)
            except Exception:
                pass

        content_list.append({'type': 'text', 'text': ctx})

        # Construir mensajes con historial
        messages = []
        for msg in history[-16:]:
            role = msg.get('role', 'user')
            if role in ('user', 'assistant'):
                messages.append({'role': role, 'content': str(msg.get('content', ''))})
        messages.append({'role': 'user', 'content': content_list})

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
                'messages': messages
            },
            timeout=45
        )
        d = r.json()
        respuesta = d.get('content', [{}])[0].get('text', 'Sin respuesta')
        return jsonify({'respuesta': respuesta})
    except Exception as e:
        return jsonify({'respuesta': f'Error: {str(e)}'}), 500

@app.route('/api/bia/items', methods=['POST'])
@require_auth
def bia_extraer_items():
    """Extrae ítems de una licitación desde sus adjuntos y devuelve JSON estructurado."""
    if not ANTHROPIC_KEY:
        return jsonify({'error': 'ANTHROPIC_API_KEY no configurada'}), 400
    data = request.json or {}
    adjunto_urls = data.get('adjunto_urls') or []
    licitacion   = data.get('licitacion', {})
    import base64

    content_list = []

    # Descargar adjuntos
    for adj_url in adjunto_urls:
        try:
            if adj_url.startswith('/api/adjunto/'):
                parts = adj_url.strip('/').split('/')
                if len(parts) >= 4:
                    mp_url = f'https://adjunto.mercadopublico.cl/adjunto-compra-agil/v1/adjuntos-compra-agil/descargar/{parts[3]}'
                    resp = requests.get(mp_url, headers=ADJUNTO_HEADERS, timeout=15)
                else:
                    continue
            else:
                resp = requests.get(adj_url, headers=ADJUNTO_HEADERS, timeout=15)
            if resp and resp.status_code == 200:
                filename = adj_url.split('/')[-1].split('?')[0] or 'adjunto'
                block = _adjunto_to_content_block(resp.content, resp.headers.get('Content-Type',''), filename)
                if block:
                    content_list.append(block)
        except Exception:
            pass

    ctx = (f"Licitación: {licitacion.get('nombre','')}\n"
           f"Organismo: {licitacion.get('organismo','')}\n"
           f"Ítems base: {licitacion.get('items','')}")

    import json as _json

    def _pedir_items(items_previos):
        if items_previos is None:
            instruccion = (
                "Extrae TODOS los ítems/productos que se deben cotizar en esta licitación, "
                "revisando de forma exhaustiva cada documento adjunto (PDF, Excel/XLSX, imágenes) completo, "
                "sin omitir tablas, anexos ni páginas."
            )
        else:
            instruccion = (
                "Ya extrajiste esta lista de ítems en una pasada anterior:\n"
                f"{_json.dumps(items_previos, ensure_ascii=False)}\n\n"
                "Revisa TODOS los documentos adjuntos otra vez, de forma exhaustiva, buscando ítems, "
                "cantidades o medidas que falten o estén mal en esa lista (por ejemplo filas de tablas "
                "que se hayan pasado por alto, o ítems repetidos con distinta redacción). "
                "Devuelve la lista completa y corregida. Si ya está completa y correcta, devuélvela igual."
            )
        prompt = (
            f"{ctx}\n\n{instruccion}\n\n"
            "Para cada ítem incluye, si el documento lo especifica, las medidas/dimensiones dentro del "
            "propio nombre (ej: 'Señal PARE 40x40cm', 'Poste galvanizado 3m'). "
            "Responde ÚNICAMENTE con un JSON array, sin texto adicional, sin markdown, sin explicaciones:\n"
            '[{"nombre":"descripción del ítem con medidas si aplica","cantidad":N}]\n'
            "Si no hay adjuntos, usa los ítems base de la licitación. "
            "La cantidad debe ser un número entero."
        )
        cl = content_list + [{'type': 'text', 'text': prompt}]
        r = requests.post(
            'https://api.anthropic.com/v1/messages',
            headers={'x-api-key': ANTHROPIC_KEY, 'anthropic-version': '2023-06-01', 'content-type': 'application/json'},
            json={
                'model': 'claude-sonnet-4-5',
                'max_tokens': 4096,
                'temperature': 0,
                'messages': [{'role': 'user', 'content': cl}]
            },
            timeout=60
        )
        text = r.json().get('content', [{}])[0].get('text', '[]').strip()
        start = text.find('[')
        end   = text.rfind(']') + 1
        if start >= 0 and end > start:
            return _json.loads(text[start:end])
        return []

    try:
        items = _pedir_items(None)
        pasadas_sin_cambio = 0
        for _ in range(5):  # hasta 6 pasadas en total
            nuevos = _pedir_items(items)
            if nuevos == items:
                pasadas_sin_cambio += 1
                if pasadas_sin_cambio >= 1:
                    break
            else:
                pasadas_sin_cambio = 0
                items = nuevos
        return jsonify({'items': items})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ── Admin: gestión de usuarios ──────────────────────────────────────────────

@app.route('/api/admin/usuarios', methods=['GET'])
@require_auth
def get_usuarios():
    if session.get('rol') != 'admin':
        return jsonify({'error': 'Sin permisos'}), 403
    db = get_admin_db()
    result = db.table('profiles').select('*').order('created_at').execute()
    return jsonify(result.data or [])

@app.route('/api/admin/usuarios', methods=['POST'])
@require_auth
def crear_usuario():
    if session.get('rol') != 'admin':
        return jsonify({'error': 'Sin permisos'}), 403
    data = request.json or {}
    email = data.get('email', '').strip()
    password = data.get('password', '').strip()
    nombre = data.get('nombre', '').strip() or email
    rol = data.get('rol', 'readonly')
    if not email or not password:
        return jsonify({'error': 'Email y contraseña requeridos'}), 400
    if rol not in ('admin', 'socio', 'operaciones', 'readonly'):
        rol = 'readonly'
    try:
        r = requests.post(
            f'{SUPA_URL}/auth/v1/admin/users',
            headers={
                'Authorization': f'Bearer {SUPA_SERVICE_KEY}',
                'apikey': SUPA_SERVICE_KEY,
                'Content-Type': 'application/json'
            },
            json={
                'email': email,
                'password': password,
                'user_metadata': {'nombre': nombre, 'rol': rol},
                'email_confirm': True
            },
            timeout=15
        )
        if not r.ok:
            err = r.json()
            msg = err.get('message') or err.get('msg') or 'Error creando usuario'
            return jsonify({'error': msg}), 400
        new_id = r.json().get('id')
        if new_id:
            try:
                db = get_admin_db()
                db.table('profiles').upsert({
                    'id': new_id,
                    'email': email,
                    'nombre': nombre,
                    'rol': rol,
                    'activo': True
                }).execute()
            except Exception:
                pass
        return jsonify({'ok': True})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/admin/usuarios/<user_id>', methods=['PATCH'])
@require_auth
def actualizar_usuario(user_id):
    if session.get('rol') != 'admin':
        return jsonify({'error': 'Sin permisos'}), 403
    data = request.json or {}
    update_data = {k: data[k] for k in ('rol', 'activo', 'nombre') if k in data}
    if update_data:
        db = get_admin_db()
        db.table('profiles').update(update_data).eq('id', user_id).execute()
    return jsonify({'ok': True})

@app.route('/api/admin/usuarios/<user_id>', methods=['DELETE'])
@require_auth
def eliminar_usuario(user_id):
    if session.get('rol') != 'admin':
        return jsonify({'error': 'Sin permisos'}), 403
    try:
        r = requests.delete(
            f'{SUPA_URL}/auth/v1/admin/users/{user_id}',
            headers={
                'Authorization': f'Bearer {SUPA_SERVICE_KEY}',
                'apikey': SUPA_SERVICE_KEY
            },
            timeout=15
        )
        return jsonify({'ok': r.ok})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ── Catálogo de precios ──────────────────────────────────────────────────────

def _ensure_precios_table():
    try:
        svc = SUPA_SERVICE_KEY
        if not svc or not SUPA_URL:
            return
        sql = """CREATE TABLE IF NOT EXISTS precios_catalogo (
            id SERIAL PRIMARY KEY,
            producto TEXT NOT NULL,
            precio_unitario INTEGER NOT NULL,
            unidad TEXT DEFAULT 'UN',
            proveedor TEXT,
            created_at TIMESTAMPTZ DEFAULT NOW()
        );"""
        requests.post(f'{SUPA_URL}/rest/v1/rpc/exec_sql',
            headers={'apikey': svc, 'Authorization': f'Bearer {svc}', 'Content-Type': 'application/json'},
            json={'sql': sql}, timeout=10)
    except Exception:
        pass

@app.route('/api/precios', methods=['GET'])
@require_auth
def get_precios():
    if session.get('rol') not in ('admin', 'socio'):
        return jsonify({'error': 'Sin permisos'}), 403
    try:
        db = get_admin_db()
        res = db.table('precios_catalogo').select('*').order('producto').execute()
        return jsonify(res.data or [])
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/precios', methods=['POST'])
@require_auth
def save_precios():
    if session.get('rol') not in ('admin', 'socio'):
        return jsonify({'error': 'Sin permisos'}), 403
    data = request.json or {}
    items = data.get('items', [])
    if not items:
        return jsonify({'error': 'Sin items'}), 400
    try:
        _ensure_precios_table()
        db = get_admin_db()
        rows = [{'producto': it['producto'].strip(), 'precio_unitario': int(it.get('precio_unitario', 0)),
                 'unidad': it.get('unidad', 'UN') or 'UN', 'proveedor': it.get('proveedor', '') or ''}
                for it in items if it.get('producto', '').strip()]
        db.table('precios_catalogo').insert(rows).execute()
        return jsonify({'ok': True, 'guardados': len(rows)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/precios/<int:precio_id>', methods=['DELETE'])
@require_auth
def delete_precio(precio_id):
    if session.get('rol') not in ('admin', 'socio'):
        return jsonify({'error': 'Sin permisos'}), 403
    try:
        db = get_admin_db()
        db.table('precios_catalogo').delete().eq('id', precio_id).execute()
        return jsonify({'ok': True})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/precios/sugerir', methods=['POST'])
@require_auth
def sugerir_precios():
    if session.get('rol') not in ('admin', 'socio'):
        return jsonify({'error': 'Sin permisos'}), 403
    if not ANTHROPIC_KEY:
        return jsonify({'error': 'ANTHROPIC_API_KEY no configurada'}), 400
    data = request.json or {}
    codigo   = data.get('codigo', '')
    items    = data.get('items', [])
    licitacion = data.get('licitacion', {})
    if not items:
        return jsonify({'error': 'Sin ítems para analizar'}), 400
    try:
        import base64, json as _json
        # 1. Cargar catálogo completo
        catalogo = []
        try:
            db = get_admin_db()
            res = db.table('precios_catalogo').select('*').order('producto').execute()
            catalogo = res.data or []
        except Exception:
            pass
        catalogo_txt = '\n'.join(
            f"- {c['producto']} | Precio: ${c['precio_unitario']:,} | Unidad: {c.get('unidad','UN')} | Proveedor: {c.get('proveedor','')}"
            for c in catalogo
        ) or 'Catálogo vacío'

        content_list = []

        # 3. Construir prompt
        monto_raw = data.get('monto', '') or ''
        descuento = int(data.get('descuento', 35))
        import re as _re
        monto_num = int(_re.sub(r'[^0-9]', '', str(monto_raw))) if _re.sub(r'[^0-9]', '', str(monto_raw)) else 0
        # El monto ya incluye IVA → neto cotizable = monto/1.19, luego aplicar descuento
        tope_total = round(monto_num * (1 - descuento / 100)) if monto_num else 0
        tope_neto  = round(tope_total / 1.19) if tope_total else 0

        items_txt = '\n'.join(
            f"{i}. {it.get('nombre','(sin nombre)')} — Cantidad: {it.get('cantidad',1)}"
            for i, it in enumerate(items)
        )

        presupuesto_txt = ''
        if monto_num:
            presupuesto_txt = f"""
RESTRICCIÓN DE PRESUPUESTO (MUY IMPORTANTE):
- Presupuesto de la licitación (con IVA incluido): ${monto_num:,}
- Estrategia: descuento {descuento}% → tope total con IVA ${tope_total:,} → neto a cotizar ${tope_neto:,}
- Tope NETO objetivo: ${tope_neto:,} (NUNCA superar esto en la suma total de precios netos)
- Distribuye el tope neto entre los ítems de forma proporcional
- NUNCA sugieras precios que hagan que el total neto supere ${tope_neto:,}
"""
        else:
            presupuesto_txt = "\nNota: No se conoce el presupuesto de la licitación. Usa precios de mercado razonables.\n"

        prompt = f"""Eres un experto en licitaciones públicas chilenas de señalética, estructuras metálicas y servicios publicitarios.

LICITACIÓN:
- Nombre: {licitacion.get('nombre','—')}
- Organismo: {licitacion.get('organismo','—')}
- Descripción: {licitacion.get('descripcion','—')}
{presupuesto_txt}
ÍTEMS QUE NECESITO COTIZAR (índices 0 a {len(items)-1}):
{items_txt}

CATÁLOGO DE PRECIOS DISPONIBLE:
{catalogo_txt}

TAREA:
Analiza los archivos adjuntos (bases, especificaciones técnicas) y los ítems de la licitación.
Para cada ítem, encuentra el producto más apropiado del catálogo o sugiere un precio razonable.

Considera:
- "Letrero PARE" = señal de stop, señalética de detención
- "Letrero CEDA" = señal de ceda el paso
- Analiza dimensiones, materiales, cantidades en los documentos adjuntos
- Si el ítem no está en el catálogo, sugiere precio basado en similares o en contexto de mercado público chileno
- Respeta ESTRICTAMENTE el tope de presupuesto indicado arriba

Responde ÚNICAMENTE con JSON array (sin texto extra):
[
  {{
    "item_idx": 0,
    "item_nombre": "nombre del ítem de la licitación",
    "catalogo_match": "nombre exacto del producto del catálogo o null si no hay match",
    "precio_unitario": 45000,
    "razon": "explicación breve de por qué este precio/producto calza"
  }}
]
Un objeto por cada ítem (índice 0 a {len(items)-1}). precio_unitario en pesos chilenos entero. NUNCA uses 0 — si no hay match exacto en el catálogo, estima un precio razonable de mercado chileno para el tipo de producto."""

        content_list.append({'type': 'text', 'text': prompt})

        # 4. Llamar a Claude Haiku con temperature=0 para consistencia
        r = requests.post(
            'https://api.anthropic.com/v1/messages',
            headers={'x-api-key': ANTHROPIC_KEY, 'anthropic-version': '2023-06-01', 'content-type': 'application/json'},
            json={
                'model': 'claude-haiku-4-5-20251001',
                'max_tokens': 2048,
                'temperature': 0,
                'messages': [{'role': 'user', 'content': content_list}]
            },
            timeout=30
        )
        text = r.json().get('content', [{}])[0].get('text', '[]').strip()
        start = text.find('['); end = text.rfind(']') + 1
        if start >= 0 and end > start:
            text = text[start:end]
        sugerencias = _json.loads(text)

        # 5. Escalar precios para que el neto total sea EXACTAMENTE el tope
        if tope_neto and sugerencias:
            validos = [s for s in sugerencias if s.get('precio_unitario', 0) > 0 and s.get('item_idx', -1) < len(items)]
            total_raw = sum(
                s['precio_unitario'] * items[s['item_idx']].get('cantidad', 1)
                for s in validos
            )
            if total_raw > 0:
                factor = tope_neto / total_raw
                # Redondear a los 100 más cercanos para precios limpios
                for s in validos:
                    s['precio_unitario'] = round(s['precio_unitario'] * factor / 100) * 100
                # Ajustar el último ítem para que el total sea EXACTAMENTE el tope
                if validos:
                    total_ajustado = sum(
                        s['precio_unitario'] * items[s['item_idx']].get('cantidad', 1)
                        for s in validos
                    )
                    diferencia = tope_neto - total_ajustado
                    last = validos[-1]
                    qty = items[last['item_idx']].get('cantidad', 1)
                    # Sumar la diferencia exacta (sin redondear) para total preciso
                    last['precio_unitario'] = round((last['precio_unitario'] * qty + diferencia) / qty)

        return jsonify({'sugerencias': sugerencias})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/precios/extraer', methods=['POST'])
@require_auth
def extraer_precios():
    if session.get('rol') not in ('admin', 'socio'):
        return jsonify({'error': 'Sin permisos'}), 403
    if not ANTHROPIC_KEY:
        return jsonify({'error': 'ANTHROPIC_API_KEY no configurada'}), 400
    file = request.files.get('file')
    if not file:
        return jsonify({'error': 'No se recibió archivo'}), 400
    try:
        import base64, json as _json
        pdf_b64 = base64.b64encode(file.read()).decode('utf-8')
        r = requests.post(
            'https://api.anthropic.com/v1/messages',
            headers={'x-api-key': ANTHROPIC_KEY, 'anthropic-version': '2023-06-01', 'content-type': 'application/json'},
            json={
                'model': 'claude-haiku-4-5-20251001',
                'max_tokens': 2048,
                'messages': [{'role': 'user', 'content': [
                    {'type': 'document', 'source': {'type': 'base64', 'media_type': 'application/pdf', 'data': pdf_b64}},
                    {'type': 'text', 'text': (
                        'Eres un extractor de datos de órdenes de compra chilenas.\n'
                        'Extrae TODOS los productos/ítems con sus precios unitarios de este documento.\n'
                        'Responde ÚNICAMENTE con un JSON array, sin texto adicional, con este formato exacto:\n'
                        '[{"producto":"nombre del producto","precio_unitario":1234,"unidad":"UN","proveedor":"nombre empresa"}]\n'
                        'Reglas:\n'
                        '- precio_unitario debe ser entero en pesos chilenos (sin decimales)\n'
                        '- Si no hay precio unitario claro, omite el ítem\n'
                        '- unidad puede ser: UN, M2, ML, KG, HR, GL, etc.\n'
                        '- proveedor es la empresa que vende, si aparece\n'
                        '- Solo el JSON array, nada más'
                    )}
                ]}]
            },
            timeout=45
        )
        text = r.json().get('content', [{}])[0].get('text', '[]').strip()
        # Extraer JSON del texto por si Claude agrega algo extra
        start = text.find('[')
        end = text.rfind(']') + 1
        if start >= 0 and end > start:
            text = text[start:end]
        items = _json.loads(text)
        return jsonify({'items': items})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def _ensure_config_table():
    """Crea la tabla app_config (keywords compartidas web+worker) si no existe."""
    try:
        svc = SUPA_SERVICE_KEY
        url = SUPA_URL
        if not svc or not url:
            return
        import json as _json
        seed_incluir = _json.dumps(
            ['señaletica', 'señalética', 'señaleticas', 'señaléticas',
             'letrero', 'letreros', 'señalizacion', 'señalización'],
            ensure_ascii=False)
        seed_excluir = _json.dumps(
            ['software', 'capacitacion', 'consultoria', 'reloj', 'cuaderno',
             'computador', 'notebook', 'impresora', 'farmacia', 'medicamento',
             'alimento', 'aseo', 'limpieza', 'transporte escolar', 'combustible',
             'compactador', 'compactadora'],
            ensure_ascii=False)
        sql = f"""
        CREATE TABLE IF NOT EXISTS app_config (
            id INTEGER PRIMARY KEY DEFAULT 1,
            palabras_clave JSONB DEFAULT '[]'::jsonb,
            palabras_excluir JSONB DEFAULT '[]'::jsonb,
            updated_at TIMESTAMPTZ DEFAULT NOW()
        );
        ALTER TABLE app_config ENABLE ROW LEVEL SECURITY;
        DROP POLICY IF EXISTS "service_role full access" ON app_config;
        CREATE POLICY "service_role full access" ON app_config USING (true) WITH CHECK (true);
        INSERT INTO app_config (id, palabras_clave, palabras_excluir)
        VALUES (1, '{seed_incluir}'::jsonb, '{seed_excluir}'::jsonb)
        ON CONFLICT (id) DO NOTHING;
        """
        requests.post(
            f'{url}/rest/v1/rpc/exec_sql',
            headers={'apikey': svc, 'Authorization': f'Bearer {svc}',
                     'Content-Type': 'application/json'},
            json={'sql': sql},
            timeout=10
        )
    except Exception:
        pass

def _ensure_postulacion_columns():
    """Agrega a licitaciones las columnas para trackear mis postulaciones
    (compartidas web+worker, reemplaza el estado que antes vivía solo en localStorage)."""
    try:
        svc = SUPA_SERVICE_KEY
        url = SUPA_URL
        if not svc or not url:
            return
        sql = """
        ALTER TABLE licitaciones ADD COLUMN IF NOT EXISTS mi_estado TEXT;
        ALTER TABLE licitaciones ADD COLUMN IF NOT EXISTS mi_estado_auto BOOLEAN DEFAULT FALSE;
        ALTER TABLE licitaciones ADD COLUMN IF NOT EXISTS resultado_verificado_at TIMESTAMPTZ;
        ALTER TABLE licitaciones ADD COLUMN IF NOT EXISTS notificado_resultado BOOLEAN DEFAULT FALSE;
        """
        requests.post(
            f'{url}/rest/v1/rpc/exec_sql',
            headers={'apikey': svc, 'Authorization': f'Bearer {svc}',
                     'Content-Type': 'application/json'},
            json={'sql': sql},
            timeout=10
        )
    except Exception:
        pass

@app.route('/api/mi-estado', methods=['POST'])
@require_auth
def set_mi_estado():
    data = request.json or {}
    codigo = data.get('codigo', '').strip()
    estado = data.get('estado', '').strip()
    if not codigo:
        return jsonify({'error': 'Falta código'}), 400
    if estado not in ('', 'postulado', 'adjudicado', 'no_adj', 'revisando'):
        return jsonify({'error': 'Estado inválido'}), 400
    try:
        _ensure_postulacion_columns()
        payload = {'mi_estado': estado or None, 'mi_estado_auto': False}
        if estado == 'postulado':
            # Nueva postulación: reinicia el tracking de resultado para que el worker la vuelva a chequear
            payload['resultado_verificado_at'] = None
            payload['notificado_resultado'] = False
            payload['ganador'] = None
            payload['precio_ganador'] = None
        db = get_admin_db()
        db.table('licitaciones').update(payload).eq('codigo', codigo).execute()
        return jsonify({'ok': True})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ── Generador de PDF cotización ─────────────────────────────────────────────

def _ensure_cotizaciones_table():
    """Crea la tabla cotizaciones si no existe, usando la API REST de Supabase."""
    try:
        svc = SUPA_SERVICE_KEY
        url = SUPA_URL
        if not svc or not url:
            return
        sql = """
        CREATE TABLE IF NOT EXISTS cotizaciones (
            id SERIAL PRIMARY KEY,
            numero INTEGER NOT NULL,
            codigo_licitacion TEXT,
            municipalidad TEXT,
            datos JSONB,
            created_at TIMESTAMPTZ DEFAULT NOW()
        );
        """
        requests.post(
            f'{url}/rest/v1/rpc/exec_sql',
            headers={'apikey': svc, 'Authorization': f'Bearer {svc}',
                     'Content-Type': 'application/json'},
            json={'sql': sql},
            timeout=10
        )
    except Exception:
        pass

@app.route('/api/cotizacion-pdf', methods=['POST'])
@require_auth
def cotizacion_pdf():
    data = request.json or {}
    try:
        _ensure_cotizaciones_table()
        numero = 1
        try:
            db = get_admin_db()
            res = db.table('cotizaciones').select('id', count='exact').execute()
            numero = (res.count or 0) + 1
            db.table('cotizaciones').insert({
                'numero':            numero,
                'codigo_licitacion': data.get('codigo', ''),
                'municipalidad':     data.get('municipalidad', ''),
                'datos':             data,
            }).execute()
        except Exception:
            pass

        from datetime import date
        MESES_ES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio',
                    'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']
        _hoy = date.today()
        fecha = data.get('fecha') or f'{_hoy.day:02d} de {MESES_ES[_hoy.month-1]} de {_hoy.year}'
        municipalidad = data.get('municipalidad', '')
        descripcion   = data.get('descripcion', '')
        items         = data.get('items', [])
        ubicacion     = data.get('ubicacion', '')
        intro         = data.get('intro', '')
        plantilla     = data.get('plantilla', 'clasica')

        gen = generar_cotizacion_rojo if plantilla == 'rojo' else generar_cotizacion
        buf = gen(numero, fecha, municipalidad, descripcion, items, ubicacion, intro=intro)
        return send_file(
            buf,
            mimetype='application/pdf',
            as_attachment=True,
            download_name=f'Cotizacion_{numero:04d}.pdf'
        )
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ─────────────────────────────────────────────────────────────────────────────
# EXTENSIÓN CHROME
# ─────────────────────────────────────────────────────────────────────────────

def _get_profile_by_ext_token(token):
    """Busca el perfil por ext_token. Retorna el perfil o None."""
    if not token:
        return None
    try:
        db = get_admin_db()
        r = db.table('profiles').select('*').eq('ext_token', token).execute()
        return r.data[0] if r.data else None
    except Exception:
        return None

@app.route('/api/extension/verify')
def ext_verify():
    """La extensión llama esto para verificar que está conectada."""
    token = request.headers.get('X-Ext-Token') or request.args.get('token')
    profile = _get_profile_by_ext_token(token)
    if not profile:
        return jsonify({'error': 'Token inválido'}), 401
    return jsonify({
        'ok': True,
        'nombre': profile.get('nombre', ''),
        'rol':    profile.get('rol', ''),
    })

@app.route('/api/extension/queue', methods=['POST'])
@require_auth
def ext_queue_set():
    """El panel encola datos de cotización para que la extensión los use."""
    _ext_queue[session['user_id']] = request.json or {}
    return jsonify({'ok': True})

@app.route('/api/extension/queue', methods=['GET'])
def ext_queue_get():
    """La extensión (content script en MP) consume los datos encolados."""
    token = request.headers.get('X-Ext-Token') or request.args.get('token')
    profile = _get_profile_by_ext_token(token)
    if not profile:
        return jsonify({'error': 'Token inválido'}), 401
    data = _ext_queue.pop(profile['id'], None)
    return jsonify({'cotizacion': data})

@app.route('/api/extension/mp-token', methods=['POST'])
def ext_mp_token():
    """La extensión envía aquí el Bearer token de MP cuando lo intercepta."""
    token = request.headers.get('X-Ext-Token')
    profile = _get_profile_by_ext_token(token)
    if not profile:
        return jsonify({'error': 'Token inválido'}), 401
    mp_token = (request.json or {}).get('token', '')
    if mp_token and mp_token.startswith('Bearer '):
        _mp_tokens[profile['id']] = mp_token
    return jsonify({'ok': True})

@app.route('/api/extension/postular', methods=['POST'])
@require_auth
def ext_postular():
    """El panel llama esto para postular directamente en MP vía API REST."""
    data = request.json or {}

    sql_cookie      = data.get('sql_auth_cookie', '').strip()
    asp_session     = data.get('asp_session', '').strip()
    recaptcha_token = data.get('recaptcha_token', '').strip()
    codigo          = data.get('codigo', '').strip()
    items_in        = data.get('items', [])

    if not sql_cookie or not asp_session:
        return jsonify({'error': 'Sin sesión de Mercado Público. Inicia sesión en MP con la extensión activa.'}), 400
    if not recaptcha_token:
        return jsonify({'error': 'No se recibió el token reCAPTCHA.'}), 400
    if not codigo:
        return jsonify({'error': 'Falta el código de licitación.'}), 400
    if not items_in:
        return jsonify({'error': 'No hay ítems en la cotización.'}), 400

    mp_headers = {
        'Cookie': f'SQLAUTHCOOKIE={sql_cookie}; ASP.NET_SessionId={asp_session}',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'Origin': 'https://www.mercadopublico.cl',
        'Referer': 'https://www.mercadopublico.cl/Portal/Modules/Menu/Menu.aspx',
    }

    try:
        # Obtener detalle para confirmar IDs de productos
        r_detail = requests.get(
            f'https://servicios-compra-agil.mercadopublico.cl/v1/compra-agil/solicitud/{codigo}',
            headers=mp_headers,
            timeout=15
        )
        if not r_detail.ok:
            return jsonify({
                'error': f'MP no encontró la licitación (HTTP {r_detail.status_code}).',
                'detalle': r_detail.text[:300]
            }), 400

        detail = r_detail.json()
        mp_items = detail.get('items') or detail.get('productos') or []

        cot_items = []
        for i, item in enumerate(items_in):
            mp_item = mp_items[i] if i < len(mp_items) else {}
            codigo_producto = (
                item.get('codigo_mp')
                or mp_item.get('codigoProducto')
                or mp_item.get('codigo_producto')
                or mp_item.get('codigo')
                or ''
            )
            cot_items.append({
                'codigoProducto': str(codigo_producto),
                'precioUnitario': int(item.get('precio_unitario', 0)),
                'cantidad': int(item.get('cantidad', 1)),
            })

        payload = {
            'codigoSolicitud': codigo,
            'recaptchaToken': recaptcha_token,
            'items': cot_items,
        }

        r_post = requests.post(
            'https://servicios-compra-agil.mercadopublico.cl/v1/compra-agil/proveedor/cotizacion',
            headers=mp_headers,
            json=payload,
            timeout=20
        )

        if r_post.ok:
            return jsonify({'ok': True, 'message': 'Cotización enviada exitosamente a Mercado Público'})

        try:
            mp_body = r_post.json()
        except Exception:
            mp_body = r_post.text[:400]

        return jsonify({
            'error': f'Mercado Público rechazó la cotización (HTTP {r_post.status_code}).',
            'detalle': mp_body
        }), 400

    except Exception as e:
        app.logger.error(f'ext_postular error: {e}')
        return jsonify({'error': f'Error al conectar con Mercado Público: {str(e)}'}), 500

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
