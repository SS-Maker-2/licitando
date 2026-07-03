import os
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.platypus import (SimpleDocTemplate, Table, TableStyle,
                                 Paragraph, Spacer, HRFlowable,
                                 PageBreak, Image)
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
