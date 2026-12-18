"""Crea la guía PDF del cliente con los mismos datos que el firmware."""
from itertools import zip_longest
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import Flowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .ficha import posicion
from .idiomas import IDIOMAS

TINTA, GRIS, AZUL, NARANJA = (colors.HexColor(c) for c in ("#1f2933", "#7b8794", "#1769aa", "#b45309"))
TEXTO = ParagraphStyle("texto", fontName="Helvetica", fontSize=10, leading=14, textColor=TINTA)
TITULO = ParagraphStyle("titulo", TEXTO, fontName="Helvetica-Bold", fontSize=22, leading=28)
SECCION = ParagraphStyle("seccion", TEXTO, fontName="Helvetica-Bold", fontSize=14, leading=20, spaceBefore=10, spaceAfter=4)
ANCHO, ALTO, HUECO = 54, 38, 3
NOMBRES_IDIOMA = {"es-latam": "Español (Latinoamérica)", "en-us": "Inglés (Estados Unidos)"}


def _lineas(texto, tamano):
    """Parte el texto en una o dos líneas que quepan en la tecla, reduciendo la letra si hace falta."""
    while True:
        lineas = [""]
        for palabra in texto.split():
            junto = f"{lineas[-1]} {palabra}".strip()
            if not lineas[-1] or stringWidth(junto, "Helvetica-Bold", tamano) <= ANCHO - 6:
                lineas[-1] = junto
            else:
                lineas.append(palabra)
        cabe = all(stringWidth(x, "Helvetica-Bold", tamano) <= ANCHO - 6 for x in lineas)
        if (cabe and len(lineas) <= 2) or tamano <= 4:
            return lineas, tamano
        tamano -= 0.5


class Capa(Flowable):
    def __init__(self, teclas):
        super().__init__()
        self.teclas = teclas
        self.width, self.height = 12 * (ANCHO + HUECO) + 24, 4 * (ALTO + HUECO) + 6

    def draw(self):
        for i, tecla in enumerate(self.teclas):
            fila, columna = divmod(i, 12) if i < 36 else (3, i - 33)
            x = columna * (ANCHO + HUECO) + (24 if columna > 5 else 0)
            y = self.height - (fila + 1) * (ALTO + HUECO) - (6 if fila == 3 else 0)
            self._tecla(x, y, tecla)

    def _tecla(self, x, y, t):
        c, vacia = self.canv, not t.texto or t.texto == "—"
        c.setStrokeColor(colors.HexColor("#cbd2d9"))
        c.setFillColor(colors.HexColor("#f5f7fa") if vacia else colors.white)
        c.roundRect(x, y, ANCHO, ALTO, 4, fill=1)
        c.setFillColor(GRIS if vacia else TINTA)
        lineas, tamano = _lineas(t.texto, 12 if len(t.texto) <= 3 else 8)
        base = y + ALTO / 2 - tamano / 3 + (len(lineas) - 1) * tamano / 2
        for n, linea in enumerate(lineas):
            c.setFont("Helvetica-Bold", tamano)
            c.drawCentredString(x + ANCHO / 2, base - n * (tamano + 0.5), linea)
        if t.shift:
            c.setFillColor(GRIS)
            c.setFont("Helvetica", 8)
            c.drawString(x + 4, y + ALTO - 9, t.shift)
        if t.mantener:
            c.setFillColor(AZUL)
            c.setFont("Helvetica-Bold", 6)
            c.drawCentredString(x + ANCHO / 2, y + 3, t.mantener)
        # El doble toque solo se muestra si no repite el carácter de Shift.
        if t.doble and t.doble != t.shift:
            texto, tamano = f"2x {t.doble}", 6
            while stringWidth(texto, "Helvetica-Bold", tamano) > ANCHO - 6 and tamano > 3.5:
                tamano -= 0.5
            c.setFillColor(NARANJA)
            c.setFont("Helvetica-Bold", tamano)
            c.drawRightString(x + ANCHO - 3, y + ALTO - 7, texto)


def _tabla(filas, anchos):
    datos = [[Paragraph(escape(str(x)), TEXTO) for x in fila] for fila in filas]
    datos[0] = [Paragraph(f"<b>{escape(str(x))}</b>", TEXTO) for x in filas[0]]
    tabla = Table(datos, colWidths=anchos, repeatRows=1, hAlign="LEFT")
    tabla.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd2d9")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    return tabla


def accesos(t):
    """Cómo se llega a cada capa: [(capa, explicación)]."""
    primera, resultado = next(iter(t.capas)), []
    for capa in t.capas:
        mayus, formas = capa.upper(), []
        if capa == primera:
            formas.append("capa normal de escritura")
        for origen, teclas in t.capas.items():
            for i, k in enumerate(teclas):
                donde = posicion(i) + ("" if origen == primera else f" de {origen.upper()}")
                if k.mantener == mayus:
                    formas.append(f"mantener {k.texto} ({donde})")
                elif k.zmk.startswith("&mo ") and k.texto == mayus:
                    formas.append(f"mantener la tecla {mayus} ({donde})")
                elif k.zmk.startswith("&tog ") and k.texto == f"Fijar {mayus}":
                    formas.append(f"pulsar la tecla que fija {mayus} ({donde})")
        formas += [" + ".join(c.upper() for c in si) + " a la vez" for si, entonces in t.combinar if entonces == capa]
        resultado.append((mayus, "; ".join(formas) or "sin acceso"))
    return resultado


def caracteres(t):
    """Dónde está cada símbolo: [(carácter, explicación)]."""
    filas = []
    for c in IDIOMAS[t.idioma]:
        if c.isascii() and c.isalnum():
            continue
        for directo in (True, False):
            encontrado = next(((capa, i) for capa, teclas in t.capas.items() for i, k in enumerate(teclas)
                               if (k.texto if directo else k.shift) == c), None)
            if encontrado:
                capa, i = encontrado
                filas.append((c, f"{capa.upper()}, {posicion(i)}" + ("" if directo else ", con Shift")))
                break
    return filas


def crear(t, ruta):
    d = SimpleDocTemplate(str(ruta), pagesize=landscape(A4), leftMargin=48, rightMargin=48, topMargin=36, bottomMargin=36,
                          title=f"Guía del teclado {t.nombre}", author="")
    h = [Paragraph(f"Guía del teclado {escape(t.nombre)}", TITULO)]
    if t.cliente:
        h.append(Paragraph(f"Para {escape(t.cliente)}", TEXTO))
    h += [Paragraph(f"Configura el idioma del teclado en el computador como <b>{NOMBRES_IDIOMA[t.idioma]}</b>; "
                    "con otro idioma saldrán símbolos distintos.", TEXTO),
          Paragraph("Capas", SECCION), _tabla([("Capa", "Cómo se activa"), *accesos(t)], [90, 640]),
          Paragraph("Cómo leer los dibujos", SECCION),
          Paragraph('Centro: un toque. Arriba a la izquierda: con Shift. <font color="#1769aa"><b>Azul, abajo</b></font>: '
                    'al mantener. <font color="#b45309"><b>Naranja, 2x</b></font>: doble toque. '
                    "Tecla gris vacía: funciona como en la capa anterior. Tecla con raya: no hace nada.", TEXTO),
          Spacer(1, 6)]
    for capa, teclas in t.capas.items():
        h.append(KeepTogether([Paragraph(f"Capa {escape(capa.upper())}", SECCION), Capa(teclas)]))
    simbolos = caracteres(t)
    mitad = (len(simbolos) + 1) // 2
    dos_columnas = [a + b for a, b in zip_longest(simbolos[:mitad], simbolos[mitad:], fillvalue=("", ""))]
    h += [Paragraph("Dónde está cada símbolo", SECCION),
          _tabla([("Símbolo", "Ubicación") * 2, *dos_columnas], [60, 300, 60, 300])]
    if t.atajos:
        h += [Paragraph("Atajos", SECCION),
              _tabla([("Función", "Combinación"), *((d_, c) for _, d_, c in t.atajos.values())], [240, 200])]
    if any(k.zmk.startswith("&bt BT_SEL") for teclas in t.capas.values() for k in teclas):
        h.append(KeepTogether([Paragraph("Bluetooth", SECCION), Paragraph(
            "Cada tecla BT guarda un equipo distinto. Para conectar uno nuevo, pulsa una tecla BT libre y busca "
            f"«{escape(t.nombre)}» en el computador. Si un equipo deja de conectar, selecciona su tecla BT, pulsa «BT borrar», "
            "elimina el teclado en el computador y vuelve a emparejarlo.", TEXTO)]))
    d.build(h)
