import json
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

class Database:
    def __init__(self, supabase_url=None, supabase_key=None):
        self.usar_supabase = bool(supabase_url and supabase_key)
        self.supabase = None
        self.local_db = {}  # Fallback en memoria
        
        if self.usar_supabase:
            try:
                from supabase import create_client
                self.supabase = create_client(supabase_url, supabase_key)
                self._init_tabla()
                logger.info("✅ Conectado a Supabase")
            except Exception as e:
                logger.warning(f"No se pudo conectar a Supabase, usando almacenamiento local: {e}")
                self.usar_supabase = False
        
        if not self.usar_supabase:
            self._cargar_local()
            logger.info("💾 Usando base de datos local (licitaciones.json)")
    
    def _init_tabla(self):
        """Crea tabla si no existe en Supabase"""
        # La tabla debe crearse manualmente en Supabase con este SQL:
        # CREATE TABLE licitaciones (
        #   codigo TEXT PRIMARY KEY,
        #   nombre TEXT,
        #   organismo TEXT,
        #   cierre TEXT,
        #   monto TEXT,
        #   link TEXT,
        #   fecha_scraping TEXT,
        #   tipo TEXT,
        #   alerta_enviada BOOLEAN DEFAULT FALSE,
        #   es_relevante BOOLEAN DEFAULT FALSE
        # );
        pass
    
    def _cargar_local(self):
        """Carga DB local desde archivo JSON"""
        try:
            with open('licitaciones.json', 'r', encoding='utf-8') as f:
                self.local_db = json.load(f)
        except FileNotFoundError:
            self.local_db = {}
    
    def _guardar_local(self):
        """Guarda DB local en archivo JSON"""
        try:
            with open('licitaciones.json', 'w', encoding='utf-8') as f:
                json.dump(self.local_db, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Error guardando DB local: {e}")
    
    def existe_licitacion(self, codigo):
        """Verifica si una licitación ya fue procesada"""
        if self.usar_supabase:
            try:
                result = self.supabase.table('licitaciones').select('codigo').eq('codigo', codigo).execute()
                return len(result.data) > 0
            except Exception as e:
                logger.error(f"Error verificando en Supabase: {e}")
                return codigo in self.local_db
        return codigo in self.local_db
    
    def guardar_licitacion(self, licitacion):
        """Guarda una licitación nueva"""
        codigo = licitacion.get('codigo')
        if not codigo:
            return
        
        if self.usar_supabase:
            try:
                self.supabase.table('licitaciones').insert(licitacion).execute()
                return
            except Exception as e:
                logger.error(f"Error guardando en Supabase: {e}")
        
        self.local_db[codigo] = licitacion
        self._guardar_local()
    
    def marcar_alerta_enviada(self, codigo):
        """Marca que la alerta fue enviada para esta licitación"""
        if self.usar_supabase:
            try:
                self.supabase.table('licitaciones').update({'alerta_enviada': True}).eq('codigo', codigo).execute()
                return
            except Exception as e:
                logger.error(f"Error actualizando Supabase: {e}")
        
        if codigo in self.local_db:
            self.local_db[codigo]['alerta_enviada'] = True
            self._guardar_local()
    
    def obtener_ultimas(self, limite=50):
        """Obtiene las últimas licitaciones para el panel"""
        if self.usar_supabase:
            try:
                result = self.supabase.table('licitaciones')\
                    .select('*')\
                    .order('fecha_scraping', desc=True)\
                    .limit(limite)\
                    .execute()
                return result.data
            except Exception as e:
                logger.error(f"Error obteniendo de Supabase: {e}")
        
        licitaciones = list(self.local_db.values())
        licitaciones.sort(key=lambda x: x.get('fecha_scraping', ''), reverse=True)
        return licitaciones[:limite]
    
    def obtener_estadisticas(self):
        """Obtiene estadísticas para el panel"""
        if self.usar_supabase:
            try:
                total = self.supabase.table('licitaciones').select('codigo', count='exact').execute()
                alertas = self.supabase.table('licitaciones').select('codigo', count='exact').eq('alerta_enviada', True).execute()
                return {
                    'total': total.count,
                    'alertas_enviadas': alertas.count
                }
            except:
                pass
        
        total = len(self.local_db)
        alertas = sum(1 for v in self.local_db.values() if v.get('alerta_enviada'))
        return {'total': total, 'alertas_enviadas': alertas}
