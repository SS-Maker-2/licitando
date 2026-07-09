import os
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import (SimpleDocTemplate, Table, TableStyle,
                                 Paragraph, Spacer, HRFlowable,
                                 PageBreak, Image, Flowable)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from io import BytesIO

# Rutas de imágenes (relativas al módulo)
_BASE = os.path.join(os.path.dirname(__file__), 'static', 'empresa')
IMG_CONE  = os.path.join(_BASE, 'image1.jpeg')
IMG_PARE  = os.path.join(_BASE, 'image2.jpeg')
IMG_WM    = os.path.join(_BASE, 'image3.png')   # marca de agua
IMG_F1    = os.path.join(_BASE, 'image4.jpeg')
IMG_F2    = os.path.join(_BASE, 'image5.jpeg')
IMG_F3    = os.path.join(_BASE, 'image6.jpeg')
IMG_F4    = os.path.join(_BASE, 'image7.jpeg')
IMG_FIRMA = os.path.join(_BASE, 'image8.jpeg')

EMPRESA = {
    'nombre':        'INGENIERIA Y CONSTRUCCION JAVIER EDUARDO VALENZUELA MENESES E.I.R.L.',
    'rut':           '77.510.432-5',
    'direccion':     'PJE. CHAMIZA 8790 – LA GRANJA – SANTIAGO',
    'fono':          '9 45442930',
    'email':         'JAVIEREDU.ACOLOR@GMAIL.COM',
    'banco':         'BANCO ESTADO',
    'cuenta':        '902-7-175004-7',
    'tipo_cuenta':   'CUENTA VISTA',
    'representante': 'Javier Eduardo Valenzuela Meneses',
    'rut_rep':       '19.730.662-9',
}

AZUL_HDR  = colors.HexColor('#9DC3E6')   # encabezado azul medio (igual referencia)
AZUL_FILA = colors.HexColor('#DEEAF1')   # filas alternas azul muy claro
NEGRO     = colors.black
BLANCO    = colors.white

def fmt_clp(n):
    try:
        return '$ {:,.0f}'.format(int(n)).replace(',', '.')
    except Exception:
        return '$ 0'

def _st(name, font='Helvetica', size=9, align=TA_LEFT, bold=False, leading=None, textColor=None):
    f = 'Helvetica-Bold' if bold else font
    kw = dict(fontName=f, fontSize=size, alignment=align)
    if leading:
        kw['leading'] = leading
    if textColor:
        kw['textColor'] = textColor
    return ParagraphStyle(name, **kw)

def _footer_txt():
    E = EMPRESA
    return (f'{E["nombre"]}<br/>RUT {E["rut"]}<br/>'
            f'{E["direccion"]}<br/>'
            f'FONO: {E["fono"]} – GMAIL: {E["email"]}')

def _borde(c, doc):
    """Borde negro en todas las páginas."""
    c.saveState()
    c.setStrokeColor(NEGRO)
    c.setLineWidth(1.5)
    c.rect(0.8*cm, 0.8*cm, A4[0]-1.6*cm, A4[1]-1.6*cm)
    c.restoreState()

def _marca_agua(c, doc):
    """Borde + marca de agua."""
    _borde(c, doc)
    if os.path.exists(IMG_WM):
        c.saveState()
        c.setFillAlpha(0.07)
        c.drawImage(IMG_WM,
                    A4[0]/2 - 5*cm, A4[1]/2 - 5*cm,
                    width=10*cm, height=10*cm,
                    preserveAspectRatio=True, mask='auto')
        c.restoreState()

# ─────────────────────────────────────────────────────────────────────────────
# GENERADOR PRINCIPAL
# ─────────────────────────────────────────────────────────────────────────────

INTRO_DEFAULT = 'De acuerdo a lo solicitado por Ud. tengo el agrado de cotizar lo siguiente.'

def generar_cotizacion(numero, fecha, municipalidad, descripcion, items, ubicacion, intro=None):
    """
    Genera el PDF completo (3 páginas).
    items: list de dicts {nombre, cantidad, precio_unitario}
    Retorna BytesIO listo para send_file.
    """
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=1.8*cm, rightMargin=1.8*cm,
        topMargin=1.8*cm, bottomMargin=2.2*cm
    )

    # Estilos
    sN   = _st('sN')
    sNB  = _st('sNB', bold=True)
    sC   = _st('sC',  align=TA_CENTER)
    sCB  = _st('sCB', bold=True, align=TA_CENTER)
    sCBG = _st('sCBG',bold=True, align=TA_CENTER, size=11, leading=14)
    sR   = _st('sR',  align=TA_RIGHT)
    sRB  = _st('sRB', bold=True, align=TA_RIGHT)
    sFt  = _st('sFt', size=8, align=TA_CENTER)
    sHdr = _st('sHdr',bold=True, size=12, leading=15)
    sUb  = _st('sUb', size=8)

    total_neto = sum(
        int(i.get('cantidad', 0)) * int(i.get('precio_unitario', 0))
        for i in items
    )
    iva       = round(total_neto * 0.19)
    total_fin = total_neto + iva

    story = []

    # ══════════════════════════════════════════════════════════════════════
    # PÁGINA 1 — COTIZACIÓN
    # ══════════════════════════════════════════════════════════════════════

    # Encabezado: texto izquierda | PARE + cono derecha
    logo_row = ['']
    if os.path.exists(IMG_PARE) and os.path.exists(IMG_CONE):
        pare = Image(IMG_PARE, width=2.2*cm, height=2.2*cm)
        cone = Image(IMG_CONE, width=1.8*cm, height=2.2*cm)
        logo_row = [Table([[pare, cone]], colWidths=[2.4*cm, 2*cm])]

    hdr_tbl = Table(
        [[Paragraph('SERVICIOS PUBLICITARIOS<br/>Y ESTRUCTURAS METALICAS', sHdr),
          logo_row[0]]],
        colWidths=[11.5*cm, 5.5*cm]
    )
    hdr_tbl.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('ALIGN',  (1,0), (1,0),  'RIGHT'),
    ]))
    story.append(hdr_tbl)
    # Espaciadores adaptativos según cantidad de ítems y largo del intro
    intro_txt = (intro or INTRO_DEFAULT).strip()
    intro_larga = len(intro_txt) > 350
    muchos = len(items) > 9 or intro_larga
    sp = 0.2*cm if muchos else 0.5*cm

    story.append(Spacer(1, sp))
    story.append(Paragraph(f'Santiago, {fecha}', sC))
    story.append(Spacer(1, 0.2*cm if muchos else 0.3*cm))
    story.append(Paragraph(f'<u><b>COTIZACION N.° {numero:04d}</b></u>', sCBG))
    story.append(Spacer(1, 0.2*cm if muchos else 0.4*cm))

    story.append(Paragraph(f'<b>SEÑOR (es):</b> {municipalidad}', sNB))
    story.append(Spacer(1, 0.1*cm))
    story.append(Paragraph('De nuestra consideración:', sN))
    story.append(Spacer(1, 0.05*cm))
    sIntro = _st('sIntroS', size=8, leading=10) if intro_larga else sN
    story.append(Paragraph('&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;' + intro_txt, sIntro))
    if descripcion and descripcion.strip():
        story.append(Paragraph(descripcion, sN))
    story.append(Spacer(1, 0.2*cm if muchos else 0.35*cm))

    # Tabla de ítems
    thead = [[
        Paragraph('<b>PRODUCTOS</b>',               sCB),
        Paragraph('<b>CANTIDAD</b>',                sCB),
        Paragraph('<b>VALOR NETO<br/>UNITARIO</b>', sCB),
        Paragraph('<b>VALOR NETO<br/>TOTAL</b>',    sCB),
    ]]
    trows = []
    for it in items:
        cant = int(it.get('cantidad', 0))
        pu   = int(it.get('precio_unitario', 0))
        trows.append([
            Paragraph(it.get('nombre', ''), sN),
            Paragraph(str(cant), sC),
            Paragraph(fmt_clp(pu), sR),
            Paragraph(fmt_clp(cant * pu), sR),
        ])
    # Siempre al menos 1 fila vacía azul al final, mínimo 9 total
    blank_needed = max(1, 9 - len(trows))
    for _ in range(blank_needed):
        trows.append(['', '', '', ''])

    # Font más pequeño si hay muchos ítems
    if muchos:
        sN  = _st('sNs',  size=8)
        sC  = _st('sCs',  size=8, align=TA_CENTER)
        sR  = _st('sRs',  size=8, align=TA_RIGHT)
        # Reemplazar las filas ya creadas con font pequeño
        trows_new = []
        for i, row in enumerate(trows):
            if i < len(items):
                it = items[i]
                cant = int(it.get('cantidad', 0))
                pu   = int(it.get('precio_unitario', 0))
                trows_new.append([
                    Paragraph(it.get('nombre', ''), sN),
                    Paragraph(str(cant), sC),
                    Paragraph(fmt_clp(pu), sR),
                    Paragraph(fmt_clp(cant * pu), sR),
                ])
            else:
                trows_new.append(['', '', '', ''])
        trows = trows_new

    n = 1 + len(trows)   # índice primera fila de totales

    # Filas de totales
    trows_tot = [
        ['', '',
         Paragraph('<b>TOTAL NETO</b>', sCB),
         Paragraph(fmt_clp(total_neto), sR)],
        [Paragraph(f'({ubicacion})', sUb), '',
         Paragraph('<b>IVA(19%)</b>', sCB),
         Paragraph(fmt_clp(iva), sR)],
        [Paragraph('<b>Plazo de entrega 5 días hábiles</b>', sNB), '',
         Paragraph('<b>Total oferta</b>', sCB),
         Paragraph(fmt_clp(total_fin), sRB)],
    ]

    tdata = thead + trows + trows_tot
    tabla = Table(tdata, colWidths=[8.2*cm, 2.4*cm, 3*cm, 3.4*cm])

    ts = [
        # Solo el encabezado en azul, texto negro negrita centrado
        ('BACKGROUND',    (0,0),   (-1,0),     AZUL_HDR),
        ('FONTNAME',      (0,0),   (-1,0),     'Helvetica-Bold'),
        ('ALIGN',         (0,0),   (-1,0),     'CENTER'),
        ('VALIGN',        (0,0),   (-1,-1),    'MIDDLE'),
        # Última fila vacía también azul (igual referencia)
        ('BACKGROUND',    (0,n-1), (-1,n-1),   AZUL_HDR),
        # Grid negro completo
        ('BOX',           (0,0),   (-1,n-1),   1.3, NEGRO),
        ('INNERGRID',     (0,0),   (-1,n-1),   0.8, NEGRO),
        # Sección totales
        ('BOX',           (2,n),   (3,n+2),    1.3, NEGRO),
        ('INNERGRID',     (2,n),   (3,n+2),    0.8, NEGRO),
        ('FONTNAME',      (2,n),   (2,n+2),    'Helvetica-Bold'),
        ('ALIGN',         (2,n),   (2,n+2),    'RIGHT'),
        ('ALIGN',         (3,n),   (3,n+2),    'RIGHT'),
        ('SPAN',          (0,n+1), (1,n+1)),
        ('SPAN',          (0,n+2), (1,n+2)),
        # Padding (compacto si muchos ítems)
        ('TOPPADDING',    (0,0),   (-1,0),     4 if muchos else 6),
        ('BOTTOMPADDING', (0,0),   (-1,0),     4 if muchos else 6),
        ('LEFTPADDING',   (0,0),   (-1,-1),    4),
        ('RIGHTPADDING',  (0,0),   (-1,-1),    4),
        ('TOPPADDING',    (0,1),   (-1,-1),    2 if muchos else 4),
        ('BOTTOMPADDING', (0,1),   (-1,-1),    2 if muchos else 4),
    ]

    tabla.setStyle(TableStyle(ts))
    story.append(tabla)
    story.append(Spacer(1, 0.35*cm))

    story.append(Paragraph('<b>Validez de la oferta 20 días</b>', sNB))
    story.append(Paragraph('<b>Garantía de 12 meses</b>', sNB))
    story.append(Spacer(1, 0.5*cm))

    story.append(HRFlowable(width='100%', thickness=0.5))
    story.append(Spacer(1, 0.1*cm))
    story.append(Paragraph(_footer_txt(), sFt))

    # ══════════════════════════════════════════════════════════════════════
    # PÁGINA 2 — FOTOS DE TRABAJOS
    # ══════════════════════════════════════════════════════════════════════
    story.append(PageBreak())

    story.append(Paragraph('SERVICIOS PUBLICITARIOS<br/>Y ESTRUCTURAS METALICAS',
                            _st('sHdr2', bold=True, size=12, leading=15)))
    story.append(Spacer(1, 0.6*cm))

    # Grilla 2×2 de fotos
    foto_paths = [IMG_F1, IMG_F2, IMG_F3, IMG_F4]
    foto_cells = []
    for p in foto_paths:
        if os.path.exists(p):
            foto_cells.append(Image(p, width=8*cm, height=7*cm))
        else:
            foto_cells.append(Paragraph('', _st('fp')))

    foto_tbl = Table(
        [[foto_cells[0], foto_cells[1]],
         [foto_cells[2], foto_cells[3]]],
        colWidths=[8.5*cm, 8.5*cm],
        rowHeights=[7.5*cm, 7.5*cm]
    )
    foto_tbl.setStyle(TableStyle([
        ('ALIGN',  (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING',    (0,0), (-1,-1), 6),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('LEFTPADDING',   (0,0), (-1,-1), 4),
        ('RIGHTPADDING',  (0,0), (-1,-1), 4),
    ]))
    story.append(foto_tbl)

    story.append(Spacer(1, 0.5*cm))
    story.append(HRFlowable(width='100%', thickness=0.5))
    story.append(Spacer(1, 0.1*cm))
    story.append(Paragraph(_footer_txt(), sFt))

    # ══════════════════════════════════════════════════════════════════════
    # PÁGINA 3 — IDENTIFICACIÓN DEL PROPONENTE
    # ══════════════════════════════════════════════════════════════════════
    story.append(PageBreak())
    E = EMPRESA

    story.append(Paragraph('SERVICIOS PUBLICITARIOS<br/>Y ESTRUCTURAS METALICAS',
                            _st('sHdr3', bold=True, size=12, leading=15)))
    story.append(Spacer(1, 0.5*cm))
    story.append(Paragraph('<u><b>IDENTIFICACIÓN DEL PROPONENTE</b></u>',
                            _st('sIT', bold=True, size=12)))
    story.append(Spacer(1, 0.5*cm))

    def fila_id(label, val):
        story.append(Paragraph(f'<b>{label}</b> <u>{val}</u>', sN))
        story.append(Spacer(1, 0.15*cm))

    story.append(Paragraph(
        f'<b>NOMBRE DEL OFERENTE (RAZO SOCIAL):</b> <u>{E["nombre"]}</u>', sN))
    story.append(Spacer(1, 0.15*cm))
    fila_id('R.U.T.:',           E['rut'])
    story.append(Spacer(1, 0.3*cm))
    story.append(Paragraph('<u><b>DOMICILIO DEL OFERENTE:</b></u>', sNB))
    story.append(Spacer(1, 0.2*cm))
    story.append(Paragraph('<b>DIRECCIÓN:</b> <u>CHAMIZA # 8790</u>', sN))
    story.append(Paragraph('<b>COMUNA:</b> <u>LA GRANJA</u>', sN))
    story.append(Paragraph('<b>CIUDAD:</b> <u>SANTIAGO</u>', sN))
    story.append(Paragraph('<b>TELÉFONO:</b> <u>945442930/225431249</u>', sN))
    story.append(Spacer(1, 0.4*cm))
    story.append(Paragraph('<u><b>DATOS BANCARIOS</b></u>', sNB))
    story.append(Spacer(1, 0.2*cm))
    fila_id('BANCO:',            E['banco'])
    fila_id('Nº DE CUENTA:',     E['cuenta'])
    fila_id('TIPO DE CUENTA:',   E['tipo_cuenta'])
    fila_id('CORREO ELECTRÓNICO:', E['email'])
    story.append(Spacer(1, 1.5*cm))

    # Bloque de firma centrado
    sNm  = _st('sNm',  size=10, align=TA_CENTER)
    sRut = _st('sRut', size=9,  align=TA_CENTER)
    sFL2 = _st('sFL2', bold=True, size=10, align=TA_CENTER)

    firma_cells = []
    if os.path.exists(IMG_FIRMA):
        firma_cells.append(Image(IMG_FIRMA, width=5*cm, height=2.8*cm))
    else:
        firma_cells.append(Spacer(1, 2.8*cm))

    firma_tbl = Table(
        [[firma_cells[0]],
         [Paragraph(E['representante'], sNm)],
         [HRFlowable(width='80%', thickness=0.5, color=NEGRO)],
         [Paragraph(E['rut_rep'], sRut)],
         [Paragraph('<b>FIRMA REPRESENTANTE LEGAL</b>', sFL2)]],
        colWidths=[17*cm]
    )
    firma_tbl.setStyle(TableStyle([
        ('ALIGN',         (0,0), (-1,-1), 'CENTER'),
        ('VALIGN',        (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING',    (0,0), (-1,-1), 2),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2),
    ]))
    story.append(firma_tbl)
    story.append(Spacer(1, 1*cm))
    story.append(HRFlowable(width='100%', thickness=0.5))
    story.append(Spacer(1, 0.1*cm))
    story.append(Paragraph(_footer_txt(), sFt))

    # ── Build ────────────────────────────────────────────────────────────
    doc.build(story, onFirstPage=_marca_agua, onLaterPages=_borde)
    buf.seek(0)
    return buf

# ═════════════════════════════════════════════════════════════════════════
# MODELO 2 — "ROJO VIAL" (replica cotizacion_modelo3_rojo_vial.pdf)
# ═════════════════════════════════════════════════════════════════════════

ROJO        = colors.HexColor('#A6192E')
ROJO_OSC    = colors.HexColor('#7D1128')
ROSA_CLARO  = colors.HexColor('#FBEAEC')
GRIS_LBL    = colors.HexColor('#999999')
GRIS_TXT    = colors.HexColor('#595959')
GRIS_LINEA  = colors.HexColor('#CCCCCC')

PAGE_W, PAGE_H = A4
BANNER_H = 2.5 * cm

_SUBTITULOS_ROJO = {
    1: 'Cotización · Señalética y Rotulación',
    2: 'Portafolio de trabajos',
    3: 'Identificación del proponente',
}

def _banner_rojo(c, subtitulo):
    c.saveState()
    c.setFillColor(ROJO)
    c.rect(0, PAGE_H - BANNER_H, PAGE_W, BANNER_H, stroke=0, fill=1)

    cut_x1, cut_x2 = 10.8 * cm, 12.6 * cm
    p = c.beginPath()
    p.moveTo(cut_x1, PAGE_H)
    p.lineTo(PAGE_W, PAGE_H)
    p.lineTo(PAGE_W, PAGE_H - BANNER_H)
    p.lineTo(cut_x2, PAGE_H - BANNER_H)
    p.close()
    c.setFillColor(BLANCO)
    c.drawPath(p, stroke=0, fill=1)

    accent_w = 0.3 * cm
    p2 = c.beginPath()
    p2.moveTo(cut_x1 - accent_w, PAGE_H)
    p2.lineTo(cut_x1, PAGE_H)
    p2.lineTo(cut_x2, PAGE_H - BANNER_H)
    p2.lineTo(cut_x2 - accent_w, PAGE_H - BANNER_H)
    p2.close()
    c.setFillColor(ROJO_OSC)
    c.drawPath(p2, stroke=0, fill=1)

    if os.path.exists(IMG_WM):
        c.saveState()
        c.setFillAlpha(0.55)
        c.drawImage(IMG_WM, PAGE_W - 6.8*cm, PAGE_H - BANNER_H - 0.2*cm,
                    width=6*cm, height=6*cm, preserveAspectRatio=True, mask='auto')
        c.restoreState()

    if os.path.exists(IMG_PARE):
        s = 1.5 * cm
        c.drawImage(IMG_PARE, PAGE_W - 2.5*cm, PAGE_H - BANNER_H/2 - s/2,
                    width=s, height=s, preserveAspectRatio=True, mask='auto')

    c.setFillColor(BLANCO)
    c.setFont('Helvetica-Bold', 15)
    c.drawString(1.3*cm, PAGE_H - 1.05*cm, 'SERVICIOS PUBLICITARIOS')
    c.drawString(1.3*cm, PAGE_H - 1.6*cm, 'Y ESTRUCTURAS METALICAS')
    c.setFont('Helvetica', 8.5)
    c.drawString(1.3*cm, PAGE_H - 2.1*cm, subtitulo)
    c.restoreState()

def _footer_rojo(c):
    c.saveState()
    y = 1.5 * cm
    c.setStrokeColor(GRIS_LINEA)
    c.setLineWidth(0.5)
    c.line(1.8*cm, y, PAGE_W - 1.8*cm, y)
    E = EMPRESA
    c.setFillColor(GRIS_TXT)
    c.setFont('Helvetica-Bold', 7)
    c.drawCentredString(PAGE_W/2, y - 0.35*cm, E['nombre'])
    c.setFont('Helvetica', 7)
    c.drawCentredString(PAGE_W/2, y - 0.65*cm, f"RUT {E['rut']}  ·  {E['direccion']}")
    c.drawCentredString(PAGE_W/2, y - 0.95*cm, f"FONO: {E['fono']}  ·  GMAIL: {E['email']}")
    c.restoreState()

def _pagina_rojo(c, doc):
    pagina = c.getPageNumber()
    _banner_rojo(c, _SUBTITULOS_ROJO.get(pagina, ''))
    _footer_rojo(c)

def _rounded_top_rect(c, x, y, w, h, r, color):
    """Rectángulo con solo las esquinas superiores redondeadas (composición de rects + wedges)."""
    c.saveState()
    c.setFillColor(color)
    c.setStrokeColor(color)
    c.rect(x + r, y, w - 2*r, h, stroke=0, fill=1)
    c.rect(x, y, r, h - r, stroke=0, fill=1)
    c.rect(x + w - r, y, r, h - r, stroke=0, fill=1)
    c.wedge(x, y + h - 2*r, x + 2*r, y + h, 90, 90, stroke=0, fill=1)
    c.wedge(x + w - 2*r, y + h - 2*r, x + w, y + h, 0, 90, stroke=0, fill=1)
    c.restoreState()

class _RoundedHeaderRow(Flowable):
    """Fila de encabezado con esquinas superiores redondeadas, dibujada a mano (Platypus Table no soporta esto)."""
    def __init__(self, col_widths, labels, height=0.85*cm, radius=0.14*cm,
                 bg=None, fg=None, font_size=7.2, aligns=None):
        Flowable.__init__(self)
        self.hAlign = 'LEFT'
        self.col_widths = col_widths
        self.labels = labels
        self.height = height
        self.radius = radius
        self.bg = bg or ROJO
        self.fg = fg or BLANCO
        self.font_size = font_size
        self.aligns = aligns or (['left'] + ['center'] * (len(labels) - 1))
        self.width = sum(col_widths)

    def wrap(self, availWidth, availHeight):
        return (self.width, self.height)

    def draw(self):
        c = self.canv
        _rounded_top_rect(c, 0, 0, self.width, self.height, self.radius, self.bg)
        c.setFillColor(self.fg)
        c.setFont('Helvetica-Bold', self.font_size)
        y_text = self.height/2 - self.font_size*0.35
        cx = 0
        pad = 8
        for i, label in enumerate(self.labels):
            cw = self.col_widths[i]
            align = self.aligns[i]
            if align == 'left':
                c.drawString(cx + pad, y_text, label)
            elif align == 'right':
                c.drawRightString(cx + cw - pad, y_text, label)
            else:
                c.drawCentredString(cx + cw/2, y_text, label)
            cx += cw

def _rounded_rect_path(c, x, y, w, h, r):
    """Path de rectángulo con las 4 esquinas redondeadas (para usar como máscara de recorte)."""
    p = c.beginPath()
    p.moveTo(x + r, y)
    p.lineTo(x + w - r, y)
    p.arcTo(x + w - 2*r, y, x + w, y + 2*r, startAng=270, extent=90)
    p.lineTo(x + w, y + h - r)
    p.arcTo(x + w - 2*r, y + h - 2*r, x + w, y + h, startAng=0, extent=90)
    p.lineTo(x + r, y + h)
    p.arcTo(x, y + h - 2*r, x + 2*r, y + h, startAng=90, extent=90)
    p.lineTo(x, y + r)
    p.arcTo(x, y, x + 2*r, y + 2*r, startAng=180, extent=90)
    p.close()
    return p

class _RoundedCard(Flowable):
    """Envuelve una Table (sin fondos propios) y le dibuja detrás bandas de color
    recortadas a un rectángulo de 4 esquinas redondeadas — así toda la tarjeta
    (aunque tenga varias franjas de color) queda con el mismo borde redondeado."""
    def __init__(self, inner_table, bands, radius=0.16*cm):
        Flowable.__init__(self)
        self.hAlign = 'LEFT'
        self.inner_table = inner_table
        self.bands = bands  # lista de (n_filas, color) de arriba hacia abajo
        self.radius = radius

    def wrap(self, availWidth, availHeight):
        w, h = self.inner_table.wrap(availWidth, availHeight)
        self.width, self.height = w, h
        return (w, h)

    def draw(self):
        c = self.canv
        row_heights = self.inner_table._rowHeights
        c.saveState()
        path = _rounded_rect_path(c, 0, 0, self.width, self.height, self.radius)
        c.clipPath(path, stroke=0, fill=0)
        y = self.height
        idx = 0
        for n_filas, color in self.bands:
            band_h = sum(row_heights[idx:idx + n_filas])
            c.setFillColor(color)
            c.rect(0, y - band_h, self.width, band_h, stroke=0, fill=1)
            y -= band_h
            idx += n_filas
        c.restoreState()
        self.inner_table.drawOn(c, 0, 0)

def _titulo_seccion_rojo(story, texto):
    story.append(Paragraph(texto, _st('sTS', bold=True, size=14, textColor=ROJO)))
    story.append(Spacer(1, 0.08*cm))
    bar = Table([['']], colWidths=[3*cm], rowHeights=[0.09*cm])
    bar.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,-1), ROJO)]))
    story.append(bar)
    story.append(Spacer(1, 0.4*cm))

def generar_cotizacion_rojo(numero, fecha, municipalidad, descripcion, items, ubicacion, intro=None):
    """Genera el PDF modelo 'rojo vial' (3 páginas), replicando cotizacion_modelo3_rojo_vial.pdf."""
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=1.8*cm, rightMargin=1.8*cm,
        topMargin=BANNER_H + 0.7*cm, bottomMargin=2.3*cm
    )

    sTituloCot = _st('sTC', bold=True, size=16, textColor=ROJO)
    sFecha     = _st('sFe', size=9, align=TA_RIGHT, textColor=GRIS_TXT)
    sSenorLbl  = _st('sSL', size=7.5, textColor=GRIS_LBL)
    sSenorVal  = _st('sSV', bold=True, size=11)
    sN         = _st('sN2')
    sCBW       = _st('sCBW', bold=True, size=8, align=TA_CENTER, textColor=BLANCO)
    sC         = _st('sC2', align=TA_CENTER, size=9)
    sR         = _st('sR2', align=TA_RIGHT, size=9)
    sRB        = _st('sRB2', bold=True, align=TA_RIGHT, size=9)
    sLbl       = _st('sLb', size=7.5, textColor=GRIS_LBL)
    sVal       = _st('sVa', bold=True, size=9.5)
    sValW      = _st('sVaW', bold=True, size=9.5, textColor=BLANCO)
    sLblW      = _st('sLbW', size=7.5, textColor=colors.HexColor('#FFE5E9'))
    sTotLbl    = _st('sTL', bold=True, size=9)
    sTotLblW   = _st('sTLW', bold=True, size=9.5, textColor=BLANCO)
    sGray      = _st('sGr', size=8.5, textColor=GRIS_TXT)
    sCap       = _st('sCap', font='Helvetica-Oblique', size=8, textColor=GRIS_TXT)

    total_neto = sum(int(i.get('cantidad', 0)) * int(i.get('precio_unitario', 0)) for i in items)
    iva = round(total_neto * 0.19)
    total_fin = total_neto + iva

    story = []

    # ══════════════════════ PÁGINA 1 — COTIZACIÓN ══════════════════════
    tit_row = Table(
        [[Paragraph(f'COTIZACIÓN N.° {numero:04d}', sTituloCot),
          Paragraph(f'Santiago, {fecha}', sFecha)]],
        colWidths=[9.4*cm, 8*cm]
    )
    tit_row.setStyle(TableStyle([('VALIGN', (0,0), (-1,-1), 'BOTTOM')]))
    tit_row.hAlign = 'LEFT'
    story.append(tit_row)
    story.append(Spacer(1, 0.4*cm))

    senor_box = Table(
        [[Paragraph('SEÑOR(ES)', sSenorLbl)],
         [Paragraph(municipalidad or '—', sSenorVal)]],
        colWidths=[17.4*cm]
    )
    senor_box.setStyle(TableStyle([
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (0,0), 7),
        ('BOTTOMPADDING', (0,0), (0,0), 1),
        ('TOPPADDING', (0,1), (0,1), 1),
        ('BOTTOMPADDING', (0,1), (0,1), 7),
    ]))
    story.append(_RoundedCard(senor_box, [(2, ROSA_CLARO)]))
    story.append(Spacer(1, 0.35*cm))

    intro_txt = (intro or INTRO_DEFAULT).strip().rstrip('.')
    es_intro_default = intro_txt == INTRO_DEFAULT.strip().rstrip('.')
    nombres = ' · '.join(it.get('nombre', '') for it in items if it.get('nombre'))
    if es_intro_default and nombres:
        texto_intro = f'<b>De nuestra consideración:</b> {intro_txt}: {nombres}.'
    else:
        texto_intro = f'<b>De nuestra consideración:</b> {intro_txt}.'
    story.append(Paragraph(texto_intro, sN))
    story.append(Spacer(1, 0.45*cm))

    col_w = [9*cm, 1.6*cm, 3.3*cm, 3.5*cm]
    story.append(_RoundedHeaderRow(
        col_w, ['PRODUCTOS', 'CANT.', 'VALOR NETO UNITARIO', 'VALOR NETO TOTAL'],
        aligns=['left', 'center', 'center', 'center']
    ))

    trows = []
    for it in items:
        cant = int(it.get('cantidad', 0))
        pu = int(it.get('precio_unitario', 0))
        trows.append([
            Paragraph(it.get('nombre', ''), sN),
            Paragraph(str(cant), sC),
            Paragraph(fmt_clp(pu), sR),
            Paragraph(fmt_clp(cant*pu), sRB),
        ])

    tabla = Table(trows, colWidths=col_w)
    ts = [
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
    ]
    for i in range(len(trows)):
        if i % 2 == 0:
            ts.append(('BACKGROUND', (0, i), (-1, i), ROSA_CLARO))
    tabla.setStyle(TableStyle(ts))
    tabla.hAlign = 'LEFT'
    story.append(tabla)
    story.append(Spacer(1, 0.5*cm))

    plazo_box = Table(
        [[Paragraph('PLAZO DE ENTREGA', sLbl)],
         [Paragraph('5 días hábiles', sVal)],
         [Paragraph('VALIDEZ DE LA OFERTA', sLbl)],
         [Paragraph('20 días', sVal)],
         [Paragraph('GARANTÍA', sLbl)],
         [Paragraph('12 meses', sVal)]],
        colWidths=[7.6*cm]
    )
    plazo_box.setStyle(TableStyle([
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 1),
        ('BOTTOMPADDING', (0,0), (-1,-1), 1),
        ('TOPPADDING', (0,0), (0,0), 8),
        ('BOTTOMPADDING', (0,-1), (0,-1), 8),
    ]))
    plazo_card = _RoundedCard(plazo_box, [(6, ROSA_CLARO)])

    tot_box = Table(
        [[Paragraph('TOTAL NETO', sTotLbl), Paragraph(fmt_clp(total_neto), sR)],
         [Paragraph('IVA (19%)', sTotLbl), Paragraph(fmt_clp(iva), sR)],
         [Paragraph('TOTAL OFERTA', sTotLblW), Paragraph(fmt_clp(total_fin), sValW)]],
        colWidths=[4.8*cm, 4.8*cm]
    )
    tot_box.setStyle(TableStyle([
        ('LEFTPADDING', (0,0), (-1,-1), 10),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    tot_card = _RoundedCard(tot_box, [(1, BLANCO), (1, ROSA_CLARO), (1, ROJO)])

    combo = Table([[plazo_card, tot_card]], colWidths=[7.8*cm, 9.6*cm])
    combo.setStyle(TableStyle([('VALIGN', (0,0), (-1,-1), 'TOP'), ('LEFTPADDING',(0,0),(-1,-1),0), ('RIGHTPADDING',(0,0),(-1,-1),0)]))
    combo.hAlign = 'LEFT'
    story.append(combo)

    # ══════════════════════ PÁGINA 2 — PORTAFOLIO ══════════════════════
    story.append(PageBreak())
    _titulo_seccion_rojo(story, 'TRABAJOS REALIZADOS')
    story.append(Paragraph('Señalética vial, letreros corporativos y estructuras instaladas para municipalidades y empresas.', sGray))
    story.append(Spacer(1, 0.5*cm))

    def foto_cell(path, caption):
        img = Image(path, width=7.6*cm, height=6.4*cm) if os.path.exists(path) else Spacer(1, 6.4*cm)
        t = Table([[img], [Paragraph(caption, sCap)]], colWidths=[7.6*cm])
        t.setStyle(TableStyle([
            ('TOPPADDING', (0,0), (-1,-1), 3), ('BOTTOMPADDING', (0,0), (-1,-1), 3),
            ('LEFTPADDING', (0,0), (-1,-1), 0), ('RIGHTPADDING', (0,0), (-1,-1), 0),
        ]))
        return t

    fotos = [
        foto_cell(IMG_F1, 'Señalética direccional'),
        foto_cell(IMG_F2, 'Señales viales PARE'),
        foto_cell(IMG_F3, 'Tótem Dirección de Tránsito'),
        foto_cell(IMG_F4, 'Letrero luminoso Farmacia Municipal'),
    ]
    grid = Table([[fotos[0], fotos[1]], [fotos[2], fotos[3]]], colWidths=[8.4*cm, 8.4*cm])
    grid.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('TOPPADDING', (0,0), (-1,-1), 8), ('BOTTOMPADDING', (0,0), (-1,-1), 8),
        ('LEFTPADDING', (0,0), (-1,-1), 4), ('RIGHTPADDING', (0,0), (-1,-1), 4),
    ]))
    grid.hAlign = 'LEFT'
    story.append(grid)

    # ══════════════════════ PÁGINA 3 — IDENTIFICACIÓN ══════════════════════
    story.append(PageBreak())
    E = EMPRESA
    _titulo_seccion_rojo(story, 'IDENTIFICACIÓN DEL PROPONENTE')

    def tarjeta_datos(titulo, pares):
        rows = [[Paragraph(titulo, sTotLblW)]]
        for lbl, val in pares:
            rows.append([Paragraph(lbl, sLbl)])
            rows.append([Paragraph(val or '—', sVal)])
        t = Table(rows, colWidths=[17.4*cm])
        style = [
            ('LEFTPADDING', (0,0), (-1,-1), 10), ('RIGHTPADDING', (0,0), (-1,-1), 10),
            ('TOPPADDING', (0,0), (-1,-1), 0), ('BOTTOMPADDING', (0,0), (-1,-1), 1),
            ('TOPPADDING', (0,0), (0,0), 6), ('BOTTOMPADDING', (0,0), (0,0), 6),
        ]
        for i in range(1, len(rows), 2):
            style.append(('TOPPADDING', (0,i), (0,i), 7))
        style.append(('BOTTOMPADDING', (0, len(rows)-1), (0, len(rows)-1), 7))
        t.setStyle(TableStyle(style))
        return _RoundedCard(t, [(1, ROJO), (len(rows) - 1, ROSA_CLARO)])

    story.append(tarjeta_datos('DATOS DEL OFERENTE', [
        ('NOMBRE DEL OFERENTE (RAZÓN SOCIAL)', E['nombre']),
        ('R.U.T.', E['rut']),
        ('DIRECCIÓN', 'CHAMIZA # 8790'),
        ('COMUNA', 'LA GRANJA'),
        ('CIUDAD', 'SANTIAGO'),
        ('TELÉFONO', '945442930 / 225431249'),
    ]))
    story.append(Spacer(1, 0.4*cm))

    story.append(tarjeta_datos('DATOS BANCARIOS', [
        ('BANCO', E['banco']),
        ('N° DE CUENTA', E['cuenta']),
        ('TIPO DE CUENTA', E['tipo_cuenta']),
        ('CORREO ELECTRÓNICO', E['email']),
    ]))
    story.append(Spacer(1, 1.4*cm))

    sNm = _st('sNm2', size=10, align=TA_CENTER)
    sRut = _st('sRut2', size=9, align=TA_CENTER)
    sFL = _st('sFL3', bold=True, size=10, align=TA_CENTER)
    firma_img = Image(IMG_FIRMA, width=5*cm, height=2.8*cm) if os.path.exists(IMG_FIRMA) else Spacer(1, 2.8*cm)
    firma_tbl = Table(
        [[firma_img],
         [Paragraph(E['representante'], sNm)],
         [HRFlowable(width='80%', thickness=0.5, color=NEGRO)],
         [Paragraph(E['rut_rep'], sRut)],
         [Paragraph('<b>FIRMA REPRESENTANTE LEGAL</b>', sFL)]],
        colWidths=[17.4*cm]
    )
    firma_tbl.setStyle(TableStyle([
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 2), ('BOTTOMPADDING', (0,0), (-1,-1), 2),
    ]))
    firma_tbl.hAlign = 'LEFT'
    story.append(firma_tbl)

    doc.build(story, onFirstPage=_pagina_rojo, onLaterPages=_pagina_rojo)
    buf.seek(0)
    return buf
