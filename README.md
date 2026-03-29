# 🔔 Monitor CompraÁgil — ChileCompra
Sistema de monitoreo automático de licitaciones con alertas WhatsApp

---

## 📁 Estructura del proyecto
```
compraagil-monitor/
├── panel.html          ← Panel visual (abrir en navegador)
├── scraper.py          ← Motor de scraping (corre en servidor)
├── filtros.py          ← Lógica de palabras clave
├── alertas.py          ← Envío WhatsApp via Twilio
├── db.py               ← Base de datos (Supabase o local)
├── config.json         ← TU configuración
└── requirements.txt    ← Dependencias Python
```

---

## 🚀 PASO 1: Configurar Twilio WhatsApp

1. Ir a https://www.twilio.com/try-twilio (crear cuenta gratis)
2. En el dashboard, ir a **Messaging → Try it out → Send a WhatsApp message**
3. Seguir las instrucciones para unirte al sandbox de Twilio
   - Enviar un mensaje de WhatsApp al número que te dan (ej: +14155238886)
   - Con el código que te piden (ej: "join xyz-abc")
4. Copiar tu **Account SID** y **Auth Token** del dashboard
5. Pegarlos en `config.json`

---

## 🚀 PASO 2: Configurar Supabase (base de datos gratis)

1. Ir a https://supabase.com → crear proyecto gratis
2. En el editor SQL, ejecutar:
```sql
CREATE TABLE licitaciones (
  codigo TEXT PRIMARY KEY,
  nombre TEXT,
  organismo TEXT,
  cierre TEXT,
  monto TEXT,
  link TEXT,
  fecha_scraping TEXT,
  tipo TEXT DEFAULT 'compra_agil',
  alerta_enviada BOOLEAN DEFAULT FALSE,
  es_relevante BOOLEAN DEFAULT FALSE
);
```
3. Ir a **Settings → API** y copiar:
   - **Project URL** → `supabase_url` en config.json
   - **anon public key** → `supabase_key` en config.json

---

## 🚀 PASO 3: Editar config.json

```json
{
  "palabras_clave": ["señaletica", "letrero", "vinilo", "cartel"],
  "intervalo_minutos": 10,
  "twilio_sid": "ACxxxx....",
  "twilio_token": "tu_token_aqui",
  "twilio_numero": "+14155238886",
  "mi_whatsapp": "+56912345678",   ← TU número
  "supabase_url": "https://xxx.supabase.co",
  "supabase_key": "eyJhbGci..."
}
```

---

## 🚀 PASO 4: Desplegar en Railway

1. Instalar Git si no lo tienes: https://git-scm.com
2. Crear cuenta en https://railway.app (gratis)
3. En terminal/cmd, en la carpeta del proyecto:
```bash
git init
git add .
git commit -m "Monitor CompraAgil"
```
4. En Railway → **New Project → Deploy from GitHub**
5. Conectar tu repositorio
6. Railway detecta Python automáticamente y despliega

### Variables de entorno en Railway (más seguro que config.json):
En Railway → tu proyecto → **Variables**, agregar:
```
TWILIO_SID=ACxxxx...
TWILIO_TOKEN=xxxx...
MI_WHATSAPP=+56912345678
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_KEY=eyJhbGci...
```

---

## 🚀 PASO 5: Usar el panel visual

Simplemente abrir `panel.html` directamente en Chrome/Firefox.
El panel:
- Busca licitaciones automáticamente cada 10 minutos
- Resalta las que coinciden con tus palabras clave
- Permite agregar/quitar palabras clave en tiempo real
- Muestra estadísticas del día

---

## 💰 Costos estimados

| Servicio | Costo |
|---|---|
| Railway | Gratis (hasta $5 USD/mes de uso) |
| Supabase | Gratis (hasta 500MB) |
| Twilio WhatsApp | ~$0.005 USD por mensaje |
| **Total aprox.** | **< $2 USD/mes** |

---

## ❓ Preguntas frecuentes

**¿Qué pasa si Railway está caído?**
El panel HTML sigue funcionando de forma independiente en tu navegador.

**¿Puedo agregar más palabras clave?**
Sí, directamente desde el panel o editando `config.json`.

**¿Funciona también para licitaciones normales (no solo CompraÁgil)?**
Sí, el sistema puede adaptarse fácilmente. Consulta si quieres esa extensión.
