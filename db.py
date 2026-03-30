import json
import logging

logger = logging.getLogger(__name__)

# Columnas que existen en la tabla de Supabase
COLUMNAS_VALIDAS = {
    'codigo', 'nombre', 'organismo', 'cierre', 'monto',
    'link', 'fecha_scraping', 'tipo', 'alerta_enviada',
    'es_relevante', 'prioridad', 'ganador', 'precio_ganador', 'region'
}

def limpiar_licitacion(licitacion):
    """Elimina campos que no existen en la tabla Supabase"""
    return {k: v for k, v in licitacion.items() if k in COLUMNAS_VALIDAS}

class Database:
    def __init__(self, supabase_url=None, supabase_key=None):
        self.usar_supabase = bool(supabase_url and supabase_key)
        self.supabase = None
        self.local_db = {}

        if self.usar_supabase:
            try:
                from supabase import create_client
                self.supabase = create_client(supabase_url, supabase_key)
                logger.info("✅ Conectado a Supabase")
            except Exception as e:
                logger.warning(f"No se pudo conectar a Supabase: {e}")
                self.usar_supabase = False

        if not self.usar_supabase:
            self._cargar_local()
            logger.info("💾 Usando base de datos local")

    def _cargar_local(self):
        try:
            with open('licitaciones.json', 'r', encoding='utf-8') as f:
                self.local_db = json.load(f)
        except FileNotFoundError:
            self.local_db = {}

    def _guardar_local(self):
        try:
            with open('licitaciones.json', 'w', encoding='utf-8') as f:
                json.dump(self.local_db, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Error guardando local: {e}")

    def existe_licitacion(self, codigo):
        if self.usar_supabase:
            try:
                result = self.supabase.table('licitaciones').select('codigo').eq('codigo', codigo).execute()
                return len(result.data) > 0
            except Exception as e:
                logger.error(f"Error verificando: {e}")
                return codigo in self.local_db
        return codigo in self.local_db

    def guardar_licitacion(self, licitacion):
        codigo = licitacion.get('codigo')
        if not codigo:
            return

        if self.usar_supabase:
            try:
                data = limpiar_licitacion(licitacion)
                self.supabase.table('licitaciones').insert(data).execute()
                logger.debug(f"Guardada en Supabase: {codigo}")
                return
            except Exception as e:
                logger.error(f"Error guardando en Supabase: {e}")
                # Guardar localmente como fallback
                self.local_db[codigo] = licitacion
                self._guardar_local()
                return

        self.local_db[codigo] = licitacion
        self._guardar_local()

    def marcar_alerta_enviada(self, codigo):
        if self.usar_supabase:
            try:
                self.supabase.table('licitaciones').update({'alerta_enviada': True}).eq('codigo', codigo).execute()
                return
            except Exception as e:
                logger.error(f"Error marcando alerta: {e}")

        if codigo in self.local_db:
            self.local_db[codigo]['alerta_enviada'] = True
            self._guardar_local()

    def obtener_ultimas(self, limite=50):
        if self.usar_supabase:
            try:
                result = self.supabase.table('licitaciones')\
                    .select('*')\
                    .order('fecha_scraping', desc=True)\
                    .limit(limite)\
                    .execute()
                return result.data
            except Exception as e:
                logger.error(f"Error obteniendo: {e}")

        licitaciones = list(self.local_db.values())
        licitaciones.sort(key=lambda x: x.get('fecha_scraping', ''), reverse=True)
        return licitaciones[:limite]

    def obtener_estadisticas(self):
        if self.usar_supabase:
            try:
                total = self.supabase.table('licitaciones').select('codigo', count='exact').execute()
                alertas = self.supabase.table('licitaciones').select('codigo', count='exact').eq('alerta_enviada', True).execute()
                return {'total': total.count, 'alertas_enviadas': alertas.count}
            except:
                pass

        total = len(self.local_db)
        alertas = sum(1 for v in self.local_db.values() if v.get('alerta_enviada'))
        return {'total': total, 'alertas_enviadas': alertas}
