#!/usr/bin/env python3
"""
Konvertierung von UDK-XML nach Invaris-XML
"""

import io
import re

from lxml import etree as ET
from lxml.etree import CDATA

# Map mit speziellen Dokumenttypen, die normalisiert werden sollen.
# Key: Tag-Name, Value: Dictionary mit 'convert' (bool) - ob Daten konvertiert werden müssen
NORMALIZE_TAGS = {
    'B_010_0_AKTENVORBLATT_REGRE': {'convert': False},
    # Weitere Einträge können hier hinzugefügt werden
    # 'TAG_NAME': {'convert': False},
}

# Fonttabelle, um die Codes zuordnen zu können und einen Default-Font, wenn Code noch nicht bekannt ist
DEFAULTFONT = "Arial"
fonttable = {
    "a": "Arial",
    "c": "Courier New",
    "ls": "Liberation Sans",
    "lm": "Liberation Mono",
    "m": "Arial Monospaced",
    "symbole": "Noto Sans Symbols"
}

fonttable_linesp = {
    "a06": 2.540,
    "a07": 2.963,
    "a08": 3.387,
    "a09": 3.810,
    "a10": 4.233,
    "a11": 4.657,
    "a12": 5.080,
    "a14": 5.927,
    "a16": 6.774,
    "a18": 7.620,
    "a20": 8.467,
    "a22": 9.313,
    "a24": 10.160,
    "a36": 15.2400,
    "a72": 30.4800,
    "c06": 2.540,
    "c07": 2.963,
    "c08": 3.810,
    "c09": 3.810,
    "c10": 4.233,
    "c11": 4.657,
    "c12": 5.080,
    "c13": 5.503,
    "c14": 5.927,
    "c15": 6.350,
    "symbole08": 3.387,
    "symbole09": 3.810,
    "symbole10": 4.233,
    "symbole11": 4.657,
    "symbole12": 5.080,
    "symbole14": 5.927,
    "symbole16": 6.774,
    "symbole18": 7.620,
    "symbole20": 8.467,
    "symbole24": 10.16,
    "m08": 3.387,
    "m09": 3.810,
    "m10": 4.233,
    "m11": 4.657,
    "m12": 5.080,
    "nm06": 2.540,
    "nm07": 2.963,
    "nm08": 3.810,
    "nm09": 3.810,
    "nm10": 4.233,
    "nm11": 4.657,
    "nm12": 5.080,
    "nm13": 5.503,
    "nm14": 5.927,
    "nm15": 6.350,
    "ns06": 2.540,
    "ns07": 2.963,
    "ns08": 3.387,
    "ns09": 3.810,
    "ns10": 4.233,
    "ns11": 4.657,
    "ns12": 5.080,
    "ns14": 5.927,
    "ns16": 6.774,
    "ns18": 7.620,
    "ns20": 8.467,
    "ns22": 9.313,
    "ns24": 10.160,
    "ns36": 15.2400,
    "ns72": 30.4800,
    "ls06": 2.540,
    "ls07": 2.963,
    "ls08": 3.387,
    "ls09": 3.810,
    "ls10": 4.233,
    "ls11": 4.657,
    "ls12": 5.080,
    "ls14": 5.927,
    "ls16": 6.774,
    "ls18": 7.620,
    "ls20": 8.467,
    "ls22": 9.313,
    "ls24": 10.160,
    "ls36": 15.2400,
    "ls72": 30.4800,
    "lm06": 2.540,
    "lm07": 2.963,
    "lm08": 3.810,
    "lm09": 3.810,
    "lm10": 4.233,
    "lm11": 4.657,
    "lm12": 5.080,
    "lm13": 5.503,
    "lm14": 5.927,
    "lm15": 6.350,
    "mono06": 2.540,
    "mono07": 2.963,
    "mono08": 3.810,
    "mono09": 3.810,
    "mono10": 4.233,
    "mono11": 4.657,
    "mono12": 5.080,
    "mono13": 5.503,
    "mono14": 5.927,
    "mono15": 6.350,
    "sans06": 2.540,
    "sans07": 2.963,
    "sans08": 3.387,
    "sans09": 3.810,
    "sans10": 4.233,
    "sans11": 4.657,
    "sans12": 5.080,
    "sans14": 5.927,
    "sans16": 6.774,
    "sans18": 7.620,
    "sans20": 8.467,
    "sans22": 9.313,
    "sans24": 10.160,
    "sans36": 15.2400,
    "sans72": 30.4800
}

# Wenn keine Breite für die Tabelle angegeben ist und auch die Spalten keine Breite haben, verwenden wir die voreingestellte Breite
RAHMENBREITE = "175"

# Ermittelte Tabellentypen mit deren Eigenschaften
TABLETYPES = {}

# Globale Tabellenverwaltung für optimierte Zusammenfassung
CURRENT_TABLE_STATE = {
    "active_table": None,       # Aktuelles HTML-Tabellen-Element
    "table_structure": None,    # Struktur der aktuellen Tabelle
    "table_type": None         # Typ der aktuellen Tabelle (z.B. "t11v")
}

# Aktueller Font für das Layout, wird über die Funktion "analyze_font" verändert
ACTFONT = { "name": "Arial", "size": "10", "xpos": None, "ypos": None, "stil": None, "linesp": 4.233}

# Aktueller Font für Überschriften
ACTFONTUV = { "name": "Arial", "size": "10", "xpos": None, "stil": None, "linesp": 4.233}

# Aktueller Font für Gruppenüberschriften
ACTFONTGUV = { "name": "Arial", "size": "10", "xpos": None, "stil": None, "linesp": 4.233, "leerzeile": None}

# Aktueller Font für Listen
ACTFONTLIST = { "name": "Arial", "size": "10", "xpos": None, "stil": None, "linesp": 4.233, "lmark": None, "num_reset": False}

# Tabelle für Farbzuordnungen bei Hintergrundfarben
COLORTABLE = {"grau": "lightgrey"}

# Tabelle zum Umrechnen der Codes bei Zeilenvorschüben
FONT_SIZE_CODE_TABLE = {"0": "9", "1": "10", "2": "11", "3": "12", "4": "14", "b": "10", "c": "11"}

# Definition der im Designer zu verwendenden List-Formate
LIST_FORMAT_PUNKT = "2"
LIST_FORMAT_ZAHL = "1"

# Wenn ein Rahmen-Element aktiv ist, müssen alle weiteren Elemente in diesen Container eingefügt werden
ACT_RAHMEN_ELEMENT = None

# Hilfsvariable, um zu erkennen, ob das erste bv-Element mit ypos verarbeitet wurde, denn nur beim ersten Element
# darf ypos im HTML gesetzt werden
first_bv_with_ypos = False

def normalize_udk_dok(xml):
    """
    Normalisiert UDK_DOK Tags in STREAMSERVE_DRUCKDATEI.
    
    Regel 1: Tag-Namen-basierte Normalisierung (wird zuerst angewendet)
    - Wenn ein Child-Tag von //STREAMSERVE_DRUCKDATEI/* in der Liste ist:
      - Tag umbenennen zu UDK_DOK
      - Attribut "aufbereitung" mit ursprünglichem Tag-Namen hinzufügen
      - convert-Flag aus Konfiguration verwenden
    
    Regel 2: Attribut-basierte Normalisierung
    - Wenn bereits aufbereitung-Attribut vorhanden ist: Tag zu UDK_DOK umbenennen
    - convert-Flag standardmäßig auf True setzen
    
    Args:
        xml: XML-Elementbaum
        
    Returns:
        tuple: (xml, convert) - Modifizierter XML-Elementbaum und convert-Flag (bool)
    """
    # Standardwert für convert
    convert = True
    
    # Regel 1: Tag-Namen-basierte Normalisierung (höhere Priorität)
    rule1_applied = False
    for tag_name, config in NORMALIZE_TAGS.items():
        xpath = f'//STREAMSERVE_DRUCKDATEI/{tag_name}'
        nodes = xml.xpath(xpath)
        if nodes:
            rule1_applied = True
            # convert-Flag aus Konfiguration übernehmen
            convert = config.get('convert', True)
            for n in nodes:
                # Attribut "aufbereitung" mit ursprünglichem Tag-Namen setzen
                n.set('aufbereitung', n.tag)
                # Tag umbenennen
                n.tag = "UDK_DOK"
    
    # Regel 2: Attribut-basierte Normalisierung (falls noch nicht durch Regel 1 erfasst)
    # convert bleibt auf True (Standardwert)
    xpath = '//STREAMSERVE_DRUCKDATEI/*[@aufbereitung]'
    for n in xml.xpath(xpath):
        if n.tag != "UDK_DOK":  # Nur umbenennen, wenn noch nicht UDK_DOK
            n.tag = "UDK_DOK"
    
    return xml, convert


def to_float(s):
    if s is not None:
        return float(s.replace(",", "."))
    return None


def process_text(element, fliesstext, add_font_and_size, addon_stil=None, is_bv_element=False, FONT_TO_USE=ACTFONT):
    """
    Verarbeitet ein XML-Text-Element und konvertiert es zu HTML mit Styling.
    
    Args:
        element: XML-Element mit Text und optionalen Stil-Attributen
        fliesstext: Parent HTML-Element für den generierten Text
        add_font_and_size (bool): Ob Font und Größe hinzugefügt werden sollen
        addon_stil (str, optional): Zusätzlicher Stil-String
        is_bv_element (bool): True wenn es sich um ein bv-Element handelt
    
    Returns:
        None: Funktion modifiziert fliesstext direkt
    
    Stil-Codes:
        f = fett (strong), u = unterstrichen (u), r = rechtsbündig, z = zentriert
    """

    global first_bv_with_ypos

    # Stil-Kombination: FONT_TO_USE['stil'] nur bei bv-Elementen als Standard verwenden
    default_stil = FONT_TO_USE['stil'] if is_bv_element else None
    stil = _combine_styles(element.get("stil"), addon_stil, default_stil)
    
    # HTML-Element basierend auf Styling erstellen
    div_element, content_element = _create_styled_element(fliesstext, stil, element)
    
    # CSS-Style für das div-Element zusammenstellen
    style_parts = []
    
    # Text-Ausrichtung hinzufügen
    if stil:
        if "r" in stil:
            style_parts.append("text-align:right;")
        elif "z" in stil:
            style_parts.append("text-align:center;")
    
    # Font-Informationen hinzufügen
    if add_font_and_size:
        style_parts.extend([
            f"font-size:{FONT_TO_USE['size']}pt;",
            f"font-family:{FONT_TO_USE['name']};"
        ])
        if FONT_TO_USE.get("linesp"):
            style_parts.append(f"line-height:{FONT_TO_USE['linesp']}mm;")   # RKERKE

    if is_bv_element and FONT_TO_USE["xpos"]:
        style_parts.extend([
            f"margin-left:{FONT_TO_USE['xpos']}mm;"
        ])
    
    # ypos für statische Positionierung hinzufügen
    if FONT_TO_USE.get("ypos") and first_bv_with_ypos:
        style_parts.append(f"margin-top:{FONT_TO_USE['ypos']}mm;")
    
    # Style am div-Element setzen falls vorhanden
    if style_parts:
        div_element.set("style", "".join(style_parts))

    # Wenn zeichen="binden", dann Leerzeichen durch &nbsp; ersetzen
    if element.get("zeichen") is not None:
        if element.get("zeichen").lower() == "binden":
            text = element.text.replace(" ","&nbsp;")
        else:
            text = element.text
    else:  
        text = element.text

    if element.tag.startswith("h201"):
        url = element.text.split(">", 1)[0]
        # Extrahiere nur die URL aus url="..."        
        match = re.search(r'url\s*=\s*"([^"]+)"', url)
        only_url = match.group(1) if match else url
        text = element.text.split(">", 1)[1]
        div_element.set("href", only_url if only_url else "#")
    
    # Text-Inhalt verarbeiten
    _set_element_text(content_element, text, stil)


def _combine_styles(element_stil, addon_stil, default_stil=None):
    """
    Kombiniert drei Stil-Strings mit Prioritäts-Hierarchie.
    
    Args:
        element_stil (str): Stil aus dem Element-Attribut (höchste Priorität)
        addon_stil (str): Zusätzlicher Stil (mittlere Priorität)
        default_stil (str): Standard-Stil (niedrigste Priorität)
    
    Returns:
        str: Kombinierter Stil oder None
        
    Priorität: element_stil > addon_stil > default_stil
    """
    # Beginne mit dem Standard-Stil als Basis
    result = default_stil or ""
    
    # Füge addon_stil hinzu (überschreibt/ergänzt default_stil)
    if addon_stil:
        result = result + addon_stil if result else addon_stil
    
    # Füge element_stil hinzu (hat höchste Priorität)
    if element_stil:
        result = result + element_stil if result else element_stil
    
    return result if result else None


def _create_styled_element(parent, stil, element):
    """
    Erstellt ein HTML-Element basierend auf Stil-Codes.
    
    Args:
        parent: Parent HTML-Element
        stil (str): Stil-String mit Codes (f, u, etc.)
    
    Returns:
        tuple: (div_element, content_element) - div für CSS, content für Text
    """
    # Erstelle immer ein div-Element für Zeilenumbrüche und CSS

    if element.tag == "bvF":
        if element.get("zeichen") is not None and element.get("zeichen").lower() == "hoch":
            tag_type = "sup"
        else:
            tag_type = "span"
    elif element.tag == "uv":
        tag_type = "h1"
    elif element.tag == "h201":
        tag_type = "a"
    else:
        tag_type = "div"

    div_element = ET.SubElement(parent, tag_type)
    content_element = div_element

    # Verschachtelte Elemente für Formatierung erstellen
    if stil:
        if "f" in stil:
            content_element = ET.SubElement(content_element, "strong")
        if "u" in stil:
            content_element = ET.SubElement(content_element, "u")
    
    return div_element, content_element


def _set_element_text(element, text, stil):
    """
    Setzt den Text-Inhalt eines Elements mit Whitespace-Behandlung.
    
    Args:
        element: HTML-Element
        text (str): Text-Inhalt
        stil (str): Stil-String für spezielle Behandlung
    """
    if text is None:
        return
    # Tabulatoren durch Leerzeichen ersetzen
    text = text.replace('\t', ' ')
    # Zeilenumbrüche durch <br> ersetzen
    if '\n' in text:
        parts = text.split('\n')
        element.text = parts[0]
        for part in parts[1:]:
            br = ET.SubElement(element, 'br')
            br.tail = part
        return
    
    # Zentrierte Texte: Whitespace entfernen
    if stil and "z" in stil:
        element.text = text.strip()
    else:
        # Trailing Space beibehalten falls vorhanden
        element.text = text.rstrip() + " " if text.endswith(" ") else text


# Hilfsfunktion zum Ermitteln des Fonts
def analyze_font(fontcode):
    """
    Analysiert einen Font-Code und extrahiert Schriftart und -größe.
    
    Args:
        fontcode (str): Font-Code im Format '<prefix><size>' (z.B. 'a12', 'ls10')
                       prefix = Buchstaben für Schriftart
                       size = Ziffern für Schriftgröße
    
    Returns:
        dict: Dictionary mit 'name' und 'size' oder None bei ungültigem Input
              {'name': 'Arial', 'size': '12'}
    
    Raises:
        ValueError: Wenn fontcode gültig ist aber keine Schriftgröße enthält
    
    Examples:
        >>> analyze_font('a12')
        {'name': 'Arial', 'size': '12'}
        >>> analyze_font('ls10')
        {'name': 'Liberation Sans', 'size': '10'}
        >>> analyze_font(None)
        None
    """
    if not fontcode or fontcode.strip() == "":
        return None
    
    # Erste Ziffer im String finden
    size_match = re.search(r"\d", fontcode)
    if not size_match:
        raise ValueError(
            f"Schriftgröße konnte aus font-Angabe nicht ermittelt werden: '{fontcode}'. "
            f"Erwartet wird Format '<prefix><size>' (z.B. 'a12', 'ls10')"
        )
    
    size_pos = size_match.start()
    
    # Font-Prefix und -Size extrahieren
    font_prefix = fontcode[:size_pos]
    font_size = fontcode[size_pos:]
    
    # Validierung der Schriftgröße (nur Ziffern)
    if not font_size.isdigit():
        raise ValueError(
            f"Ungültige Schriftgröße '{font_size}' in fontcode '{fontcode}'. "
            f"Schriftgröße muss nur aus Ziffern bestehen."
        )
    
    # Schriftart aus Tabelle ermitteln
    font_name = fonttable.get(font_prefix, DEFAULTFONT)
    
    # Linespace aus Tabelle ermitteln
    corrected_font_code = fontcode
    if len(font_size) == 1:
        corrected_font_code = font_prefix + "0" + font_size
    
    font_linesp = fonttable_linesp.get(corrected_font_code, 1)

    return {
        "name": font_name,
        "size": font_size,
        "linespace": font_linesp
    }


# Merged den "stil_prio" in den "stil"
def merge_stile(stil, stil_prio):
    """
    Kombiniert zwei Stil-Strings und wendet Prioritätsregeln an.
    
    Args:
        stil (str): Basis-Stil String (z.B. "fz")
        stil_prio (str): Prioritäts-Stil String (z.B. "r")
    
    Returns:
        str: Kombinierter Stil-String
    
    Stil-Codes:
        r = rechtsbündig (text-align: right)
        z = zentriert (text-align: center) 
        f = fett (font-weight: bold)
        u = unterstrichen (text-decoration: underline)
    """
    if not stil:
        stil = ""
    if not stil_prio:
        return stil
    
    # Text-Ausrichtung (r und z schließen sich gegenseitig aus)
    if "r" in stil_prio:
        # Entferne zentriert, falls vorhanden
        stil = stil.replace("z", "")
        # Füge rechtsbündig hinzu, falls nicht vorhanden
        if "r" not in stil:
            stil += "r"
    elif "z" in stil_prio:
        # Entferne rechtsbündig, falls vorhanden
        stil = stil.replace("r", "")
        # Füge zentriert hinzu, falls nicht vorhanden
        if "z" not in stil:
            stil += "z"

    # Formatierung (f und u können kombiniert werden)
    if "f" in stil_prio and "f" not in stil:
        stil += "f"

    if "u" in stil_prio and "u" not in stil:
        stil += "u"

    return stil


def _handle_line_break_element(element, fliesstext, end_with_br):
    """Behandelt v001-Elemente (Zeilenumbrüche mit Font-Größe)."""
    style = None
    font_size_code = element.tag[1:2]
    
    # Prüfe ob das Tag mit 'h' endet (halbe Höhe)
    tag_suffix = element.tag[2:]
    is_half_height = tag_suffix.endswith('h')
    
    if is_half_height:
        # Entferne das 'h' für die Anzahl der Leerzeilen
        anzahl_leerzeilen = int(tag_suffix[:-1])
        # Halbiere die Font-Größe (aufrunden)
        if font_size_code in FONT_SIZE_CODE_TABLE:
            original_size = int(FONT_SIZE_CODE_TABLE[font_size_code])
            half_size = (original_size - 1) // 2  # Aufrunden bei ungeraden Zahlen
            style = f"font-size:{half_size}pt;"
    else:
        # Normale Verarbeitung ohne 'h'
        anzahl_leerzeilen = int(tag_suffix)
        if font_size_code in FONT_SIZE_CODE_TABLE:
            style = f"font-size:{FONT_SIZE_CODE_TABLE[font_size_code]}pt;"

    last_element = None
    for _ in range(anzahl_leerzeilen):
        last_element = ET.SubElement(fliesstext, "div")
        if style is not None:
            last_element.set("style", style)
        # Leeres div für Zeilenumbruch
        last_element.text = "&nbsp;"
    
    return last_element, False  # end_with_br


def _handle_line(fliesstext, end_with_br):
    """Behandelt sl101-Elemente (Linien)."""

    # Berechne Abstand basierend auf aktueller Font-Größe (halbe Font-Größe, abgerundet)
    current_font_size = int(ACTFONT.get("size", "10"))
    margin_font_size = max(1, current_font_size // 2)  # Hälfte abgerundet, mindestens 1pt

    margin_top = ET.SubElement(fliesstext,"div")
    margin_top.set("style", f"font-size:{margin_font_size}pt;line-height:1;")
    margin_top.text = "&nbsp;"

    fake_table_element = ET.SubElement(fliesstext, "table")
    fake_table_element.set("border", "1")
    fake_table_element.set("cellpadding", "0")
    fake_table_element.set("style", "border-collapse:collapse; margin-left:0mm; table-layout:fixed; width:" + RAHMENBREITE + "mm")
    fake_table_element.set("unit", "mm")
    tr = ET.SubElement(fake_table_element, "tr")
    td = ET.SubElement(tr, "td")
    td.set("style", "font-size:0.1pt;line-height:0.1pt;")
    
    td.text = "&nbsp;"

    margin_bottom = ET.SubElement(fliesstext,"div")
    margin_bottom.set("style", f"font-size:{margin_font_size}pt;line-height:1;")
    margin_bottom.text = "&nbsp;"

    # <div style="font-size:3pt">&nbsp;</div>
    return margin_bottom, end_with_br


def _handle_lv(element, fliesstext, list_element):
    """Behandelt lv-Elemente (Listen)."""
    
    if ACTFONTLIST["lmark"] != LIST_FORMAT_PUNKT and ACTFONTLIST["lmark"] != LIST_FORMAT_ZAHL and ACTFONTLIST["lmark"] is not None:
        # Wenn "spezieller" Listentyp gesetzt ist, müssen wir daraus eine Tabelle machen
        list_element = ET.SubElement(fliesstext, "table")
        list_element.set("border", "0")
        list_element.set("cellpadding", "0")
        list_element.set("style", "border-collapse:collapse; margin-left:0mm; table-layout:fixed; width:" + RAHMENBREITE + "mm")
        list_element.set("unit", "mm")        
        tr = ET.SubElement(list_element, "tr")
        td_marker = ET.SubElement(tr, "td")
        width = ACTFONTLIST["xpos"] if ACTFONTLIST["xpos"] else "7"

        td_marker.set("style", "font-family:" + ACTFONTLIST["name"] + ";font-size:" + ACTFONTLIST["size"] + "pt;width:" + width + "mm; vertical-align:top;")
        td_marker.text = ACTFONTLIST["lmark"]
        td_content = ET.SubElement(tr, "td")
        # td_content.set("style", "")
        td_content.text = element.text
    else:        
        if list_element is None:
            list_element = ET.SubElement(fliesstext, "ul")
            list_element.set("numtype", ACTFONTLIST["lmark"])
            list_element.set("numlevel", "1")   
            if ACTFONTLIST["num_reset"]:
                list_element.set("start", "1")
            list_element.set("style", "margin-bottom:0pt;margin-top:0pt")

        list_entry = ET.SubElement(list_element, "li")
        list_entry.text = element.text

    return list_element


def _handle_text_element(element, fliesstext, end_with_br):
    """Behandelt b-Elemente (formatierte Textelemente)."""
    # Fontcode auswerten und als aktuelle Schriftgröße setzen
    font_size_code = element.tag[1:2]
    if font_size_code in FONT_SIZE_CODE_TABLE:                          # RKE TODO Sonderformate fehlen
        ACTFONT["size"] = FONT_SIZE_CODE_TABLE[font_size_code]

    if font_size_code == 'b' or font_size_code == 'c':  # Sonderfall für "b" = 10pt und "c" = 11pt
        ACTFONT["name"] = "Courier New"

    b_type = element.tag[2:4]
    if b_type == "50":
        ACTFONT["xpos"] = "28"

    # Zusätzlichen Stil auswerten und mitgeben
    addon_stil = None
    if len(element.tag) > 4:
        addon_stil = element.tag[4:]

    process_text(element, fliesstext, True, addon_stil, False)  # b-Element
    # Kein separates br nötig, da process_text bereits ein div erstellt
    
    return None, end_with_br


def _handle_block_element(element, fliesstext, end_with_br, is_final=False):
    """Behandelt bv/bvF-Elemente (Textblöcke)."""
    last_element = None
    
    subelemente = element.findall("*")
    if subelemente:
        div = ET.SubElement(fliesstext, "div")
        for subelement in subelemente:
            if subelement.tag == "bvF":
                process_text(subelement, div, True, None, True)  # bv-Element
            elif subelement.tag.startswith("v") and len(subelement.tag) >= 4:
                # Innerhalb eines bv-Elements kann es auch Zeilenumbrüche geben
                last_element, end_with_br = _handle_line_break_element(subelement, div, end_with_br)

            if subelement.tag == "bvF":
                end_with_br = True
    else:
        # Nur verarbeiten wenn element einen Text-Wert hat (nicht None und nicht leer)
        if element.text and element.text.strip():
            process_text(element, fliesstext, True, None, True)  # bv-Element
    
    return last_element, end_with_br


def _handle_uv_element(element, fliesstext, end_with_br, is_final=False):
    """Behandelt uv-Elemente (Überschriften)."""
    last_element = None
    TEMP_ACTFONTUV = ACTFONTUV.copy()
    if element.get("font"):
        font = analyze_font(element.get("font"))
        if font and font.get("name") and font.get("size") and font.get("linespace"):
            TEMP_ACTFONTUV["name"] = font["name"]
            TEMP_ACTFONTUV["size"] = font["size"]
            TEMP_ACTFONTUV["linesp"] = font["linespace"]
    process_text(element, fliesstext, True, None, True, TEMP_ACTFONTUV)  # bv-Element
    return last_element, end_with_br


def _handle_guv_element(element, fliesstext, end_with_br, is_final=False):
    """Behandelt guv-Elemente (Überschriften)."""
    last_element = None
    TEMP_ACTFONTGUV = ACTFONTGUV.copy()
    if element.get("font"):
        font = analyze_font(element.get("font"))
        if font and font.get("name") and font.get("size") and font.get("linespace"):
            TEMP_ACTFONTGUV["name"] = font["name"]
            TEMP_ACTFONTGUV["size"] = font["size"]
            TEMP_ACTFONTGUV["linesp"] = font["linespace"]
    process_text(element, fliesstext, True, None, True, TEMP_ACTFONTGUV)  # bv-Element
    return last_element, end_with_br

def _handle_layout_font(element):
    """Behandelt layout_bv-Elemente (Font-Definitionen)."""
    fontcode = element.get("font")
    font = analyze_font(fontcode)
    if font and font.get("name") and font.get("size") and font.get("linespace"):
        ACTFONT["name"] = font["name"]
        ACTFONT["size"] = font["size"]
        ACTFONT["linesp"] = font["linespace"]

    # Optionale Attribute xpos und stil verarbeiten
    xpos = element.get("xpos")
    if xpos:
        ACTFONT["xpos"] = xpos.replace(",", ".")
    else:
        ACTFONT["xpos"] = None

    ypos = element.get("ypos")
    if ypos:
        ACTFONT["ypos"] = ypos.replace(",", ".")
    else:
        ACTFONT["ypos"] = None

    stil = element.get("stil")
    if stil:
        ACTFONT["stil"] = stil
    else:
        ACTFONT["stil"] = None

    linesp = element.get("linesp")
    if linesp:
        ACTFONT["linesp"] = float(linesp.replace(",", "."))
   

def _handle_list_font(element):
    """Behandelt layout_lv-Elemente (List-Definitionen)."""
    fontcode = element.get("font")
    font = analyze_font(fontcode)
    if font and font.get("name") and font.get("size") and font.get("linespace"):
        ACTFONTLIST["name"] = font["name"]
        ACTFONTLIST["size"] = font["size"]
        ACTFONTLIST["linesp"] = font["linespace"]
    
    # Optionale Attribute xpos und stil verarbeiten
    xpos = element.get("xpos")
    if xpos:
        ACTFONTLIST["xpos"] = xpos.replace(",", ".")
    else:
        ACTFONTLIST["xpos"] = None

    stil = element.get("stil")
    if stil:
        ACTFONTLIST["stil"] = stil
    else:
        ACTFONTLIST["stil"] = None

    linesp = element.get("linesp")
    if linesp:
        ACTFONTLIST["linesp"] = linesp.replace(",", ".")
    else:
        ACTFONTLIST["linesp"] = 1

    lmark = element.get("lmark")    
    if lmark:
        if lmark == "punkt1":
            ACTFONTLIST["lmark"] = LIST_FORMAT_PUNKT
        elif lmark == "num":
            ACTFONTLIST["lmark"] = LIST_FORMAT_ZAHL
            ACTFONTLIST["num_reset"] = False
        elif  lmark == "num_reset":
            ACTFONTLIST["lmark"] = LIST_FORMAT_ZAHL
            ACTFONTLIST["num_reset"] = True
        else:
            ACTFONTLIST["lmark"] = lmark   # Weil wir beliebiges Zeichen nicht unterstützen und auch keinen leeren Wert zulassen
    else:
        ACTFONTLIST["lmark"] = None 


def _handle_uv_font(element):
    """Behandelt layout_uv-Elemente (Font-Definitionen)."""
    fontcode = element.get("font")
    font = analyze_font(fontcode)
    if font and font.get("name") and font.get("size") and font.get("linespace"):
        ACTFONTUV["name"] = font["name"]
        ACTFONTUV["size"] = font["size"]
        ACTFONTUV["linesp"] = font["linespace"]
        
    
    # Optionale Attribute xpos und stil verarbeiten
    xpos = element.get("xpos")
    if xpos:
        ACTFONTUV["xpos"] = xpos.replace(",", ".")
    else:
        ACTFONTUV["xpos"] = None

    stil = element.get("stil")
    if stil:
        ACTFONTUV["stil"] = stil
    else:
        ACTFONTUV["stil"] = None

    linesp = element.get("linesp")
    if linesp:
        ACTFONTUV["linesp"] = linesp.replace(",", ".")
    else:
        ACTFONTUV["linesp"] = 1
    

def _handle_guv_font(element):
    """Behandelt layout_guv-Elemente (Font-Definitionen)."""
    fontcode = element.get("font")
    font = analyze_font(fontcode)
    if font and font.get("name") and font.get("size") and font.get("linespace"):
        ACTFONTGUV["name"] = font["name"]
        ACTFONTGUV["size"] = font["size"]
        ACTFONTGUV["linesp"] = font["linespace"]
        
    
    # Optionale Attribute xpos und stil verarbeiten
    xpos = element.get("xpos")
    if xpos:
        ACTFONTGUV["xpos"] = xpos.replace(",", ".")
    else:
        ACTFONTGUV["xpos"] = None

    stil = element.get("stil")
    if stil:
        ACTFONTGUV["stil"] = stil
    else:
        ACTFONTGUV["stil"] = None

    linesp = element.get("linesp")
    if linesp:
        ACTFONTGUV["linesp"] = linesp.replace(",", ".")
    else:
        ACTFONTGUV["linesp"] = 1

    leerzeile = element.get("leerzeile")
    if leerzeile:
        ACTFONTGUV["leerzeile"] = leerzeile

def _calculate_table_layout_v2(element, spalten_anzahl):
    """
    Neue Implementierung der Tabellen-Layout-Berechnung.
    Verbesserte Analyse der XML-Attribute für vollständige Spalten-Abdeckung.
    """
    print(f"DEBUG: _calculate_table_layout_v2 für {spalten_anzahl} Spalten")
    
    # Basis-Konfiguration aus XML-Attributen extrahieren
    fontcode = element.get("font")
    font = analyze_font(fontcode) if fontcode else analyze_font('a11')
    stil = element.get("stil")
    obj = element.get("obj")    
    
    linesp = 1  # Default-Wert
    if font and font.get("linespace"):
        linesp = font.get("linespace")    

    if element.get("linesp"):
        linesp = element.get("linesp").replace(",", ".")
    
    # Prüfe auf globales xlng-Attribut (Standard-Spaltenbreite für alle Spalten)
    default_xlng = element.get("xlng")
    if default_xlng:
        default_xlng = default_xlng.replace(",", ".")
        print(f"  Erkannt: Globale Standard-Spaltenbreite: {default_xlng}mm")
    
    # Alle Spalten-Attribute sammeln
    spalten_info = {}
    
    for i in range(1, spalten_anzahl + 1):
        col_key = f"s{i}"
        
        # xpos und xlng für diese Spalte extrahieren
        xpos = element.get(f"{col_key}xpos")
        if xpos:
            xpos = xpos.replace(",", ".")
        
        xlng = element.get(f"{col_key}xlng")
        xlng_explicit = False  # Marker ob xlng explizit gesetzt wurde
        if xlng:
            xlng = xlng.replace(",", ".")
            xlng_explicit = True
        elif default_xlng:
            # Verwende Standard-Spaltenbreite falls keine spezifische xlng definiert
            xlng = default_xlng
            print(f"    Spalte {i}: Verwende Standard-Spaltenbreite {xlng}mm")

        sym = element.get(f"{col_key}sym")
        ypos = element.get(f"{col_key}ypos")
        if ypos:
            ypos = ypos.replace(",", ".")
        obj = element.get(f"{col_key}obj")

        # Font und Stil für diese Spalte
        font_attr = element.get(f"{col_key}font")
        col_font = analyze_font(font_attr) if font_attr else None
        col_stil = element.get(f"{col_key}stil")
        
        spalten_info[i] = {
            "nr": i,
            "xpos": xpos,
            "xlng": xlng,
            "xlng_explicit": xlng_explicit,
            "font": col_font,
            "stil": col_stil,
            "sym": sym,
            "ypos": ypos,
            "obj": obj
        }
        
        print(f"  Spalte {i}: xpos={xpos}, xlng={xlng}, font={font_attr}, stil={col_stil}, sym={sym}, ypos={ypos}, obj={obj}")
    
    # Tabellen-Konfiguration zusammenstellen
    tab_config = {
        "spalten": spalten_anzahl,
        "rahmen": obj,
        "font": font,
        "stil": stil,
        "linesp": linesp,
        "spalten_info": spalten_info,
        "tablelines": {}
    }
    
    # Alle Spalten-Attribute in die Konfiguration übernehmen (Kompatibilität zur alten Version)
    for i in range(1, spalten_anzahl + 1):
        col_info = spalten_info[i]
        if col_info["xpos"]:
            tab_config[f"s{i}xpos"] = col_info["xpos"]
        if col_info["xlng"]:
            tab_config[f"s{i}xlng"] = col_info["xlng"]
        if col_info["font"]:
            tab_config[f"s{i}font"] = col_info["font"]
        if col_info["stil"]:
            tab_config[f"s{i}stil"] = col_info["stil"]
    
    # Verbesserte Sub-Listen-Erstellung basierend auf allen verfügbaren Spalten
    alle_spalten = []
    
    # Prüfe ob mindestens eine Spalte explizite Position hat
    has_explicit_positions = any(spalten_info[i]["xpos"] for i in range(1, spalten_anzahl + 1))
    
    if not has_explicit_positions and default_xlng:
        # Automatische Positionierung: alle Spalten haben gleiche Breite und stehen nebeneinander
        print(f"  Automatische Positionierung: {spalten_anzahl} Spalten à {default_xlng}mm")
        current_xpos = 0.0
        
        for i in range(1, spalten_anzahl + 1):
            col_info = spalten_info[i]
            xlng = col_info["xlng"] or default_xlng
            
            alle_spalten.append({
                "nr": i,
                "xpos": str(current_xpos),
                "xlng": xlng,
                "xlng_explicit": col_info.get("xlng_explicit", False)
            })
            
            print(f"    Spalte {i}: xpos={current_xpos}, xlng={xlng}")
            current_xpos += float(xlng)
    else:
        # Manuelle Positionierung: verwende explizite xpos-Werte
        for i in range(1, spalten_anzahl + 1):
            col_info = spalten_info[i]
            if col_info["xpos"]:
                xlng = col_info["xlng"]
                
                # Falls kein xlng definiert ist, berechne es basierend auf der nächsten Spalte
                if not xlng:
                    next_xpos = None
                    for j in range(i + 1, spalten_anzahl + 1):
                        next_col = spalten_info[j]
                        if next_col["xpos"]:
                            next_xpos = float(next_col["xpos"])
                            break
                    
                    if next_xpos is not None:
                        # Berechne Breite bis zur nächsten Spalte (minus 5mm Abstand)
                        calculated_xlng = max(10, next_xpos - float(col_info["xpos"]) - 5)
                        xlng = str(calculated_xlng)
                        print(f"    Berechnete Breite für Spalte {i}: {xlng}mm (von {col_info['xpos']} bis {next_xpos})")
                    else:
                        # Letzte Spalte: verwende Standardbreite oder default_xlng
                        xlng = default_xlng or "50"
                        # Prüfe ob xpos + xlng die RAHMENBREITE überschreitet
                        col_xpos = float(col_info["xpos"])
                        calculated_end = col_xpos + float(xlng)
                        max_breite = float(RAHMENBREITE)
                        if calculated_end > max_breite:
                            # Schneide bei RAHMENBREITE ab
                            xlng = str(max(10, max_breite - col_xpos))
                            print(f"    Standard-Breite für letzte Spalte {i} korrigiert: {xlng}mm (begrenzt auf RAHMENBREITE={RAHMENBREITE}mm)")
                        else:
                            print(f"    Standard-Breite für letzte Spalte {i}: {xlng}mm")
                
                alle_spalten.append({
                    "nr": i,
                    "xpos": col_info["xpos"],
                    "xlng": xlng,
                    "xlng_explicit": col_info.get("xlng_explicit", False)
                })
    
    # Sub-Listen erstellen mit verbesserter Logik
    sub_lists = _create_improved_sublists(alle_spalten)
    
    # Sub-Listen in tab_config['tablelines'] übertragen
    for i, sub_list in enumerate(sub_lists, 1):
        tab_config['tablelines'][str(i)] = sub_list
    
    print(f"Erstellt {len(sub_lists)} tablelines mit insgesamt {len(alle_spalten)} Spalten")
    
    return tab_config


def _create_improved_sublists(alle_spalten):
    """
    Verbesserte Sub-Listen-Erstellung für vollständige Spalten-Abdeckung.
    """
    if not alle_spalten:
        return []
    
    # Sortiere Spalten nach xpos
    sorted_spalten = sorted(alle_spalten, key=lambda col: to_float(col["xpos"]))
    
    sub_lists = []
    
    for spalte in sorted_spalten:
        element_placed = False
        
        # Versuche das Element in eine bestehende Sub-Liste einzufügen
        for sub_list in sub_lists:
            can_add_to_sublist = True
            
            # Regel 1: Keine gleiche xpos in derselben Sub-Liste
            for existing_element in sub_list:
                if abs(to_float(existing_element["xpos"]) - to_float(spalte["xpos"])) < 0.1:
                    can_add_to_sublist = False
                    break
            
            # Regel 2: Element kann nur angehängt werden, wenn xpos = letztes_element.xpos + letztes_element.xlng
            # Mit Toleranz von 0.2mm und automatischer Positionsanpassung
            if can_add_to_sublist and sub_list:
                last_element = sub_list[-1]
                expected_xpos = to_float(last_element["xpos"]) + to_float(last_element["xlng"])
                actual_xpos = to_float(spalte["xpos"])
                
                tolerance = 0.2
                if abs(expected_xpos - actual_xpos) <= tolerance:
                    # Position automatisch anpassen
                    if abs(expected_xpos - actual_xpos) > 0.01:
                        print(f"    Positionsanpassung: Spalte {spalte['nr']} von {spalte['xpos']} auf {expected_xpos}")
                        spalte["xpos"] = str(expected_xpos)
                else:
                    can_add_to_sublist = False
            
            if can_add_to_sublist:
                sub_list.append(spalte)
                element_placed = True
                break
        
        # Wenn das Element in keine bestehende Sub-Liste passt, erstelle eine neue
        if not element_placed:
            sub_lists.append([spalte])
    
    # Debug-Ausgabe für die erstellten Sub-Listen
    print(f"Alle Spalten aufgeteilt in {len(sub_lists)} Sub-Listen:")
    for i, sub_list in enumerate(sub_lists, 1):
        print(f"  Sub-Liste {i}:")
        for element in sub_list:
            print(f"    Spalte {element['nr']}: xpos={element['xpos']}, xlng={element['xlng']}")
    
    return sub_lists



def _handle_table_layout_v2(element, last_element, last_element_was_table, fliesstext):
    """
    Alternative Implementierung für layout_t-Elemente (Tabellen-Layout-Definitionen).
    Neue Logik für bessere Spalten-Behandlung.
    """
    print("DEBUG: _handle_table_layout_v2 aufgerufen")
    
    # Zeilenumbruch vor Tabelle entfernen (außer bei aufeinanderfolgenden Tabellen)
    if last_element is not None:
        if last_element_was_table is None:
            if last_element.tag == "div":
                # Leeres div entfernen
                if not last_element.text or last_element.text.strip() == "":                    
                    fliesstext.remove(last_element)
            elif last_element.tag == "span":
                temp_element = last_element.find("./br")
                if temp_element is not None:
                    last_element.remove(temp_element)
            else:
                fliesstext.remove(last_element)
        else:
            if last_element.tag == "div":
                # Leeres div zu nbsp ändern
                if not last_element.text or last_element.text.strip() == "":
                    last_element.text = "&nbsp;"
            elif last_element.tag == "span":
                temp_element = last_element.find("./br")
                if temp_element is not None:
                    last_element.remove(temp_element)

    # Spaltenanzahl aus Tag-Name extrahieren
    spalten_anzahl = int(element.tag[8:10])
    print(f"Erkannte Spaltenanzahl: {spalten_anzahl}")
    
    # Tabellen-Konfiguration erstellen
    tab_config = _calculate_table_layout_v2(element, spalten_anzahl)
    
    # Tabellen-Layout in globalen Cache speichern
    layout_key = f"layout_t{str(spalten_anzahl).zfill(2)}v"
    TABLETYPES[layout_key] = tab_config
    
    print(f"Tabellen-Layout {layout_key} in TABLETYPES gespeichert")
    print(f"Konfiguration: {spalten_anzahl} Spalten, Font: {tab_config.get('font', 'None')}")
    
    return None  # last_element wird zurückgesetzt


def _handle_table_data_v2(element, fliesstext, tablestarted, tabelle):
    """
    Optimierte Tabellen-Datenverarbeitung: Gruppiere kompatible Zeilen in derselben HTML-Tabelle
    """
    global CURRENT_TABLE_STATE
    
    print("DEBUG: _handle_table_data_v2 - Optimierte Tabellengenerierung mit globaler Zeilengroupierung")
    
    tabletype = element.tag
    layout_key = f"layout_{tabletype}"
    
    if layout_key not in TABLETYPES:
        print(f"ERROR: Layout {layout_key} nicht in TABLETYPES gefunden")
        return tablestarted, tabelle
    
    # Alle Subelemente sammeln
    subelements = [(child.tag, child.text or "", child) for child in element]
    
    # Spezialbehandlung für Linien-Elemente: diese können leer sein
    has_line = element.get("obj") in ["linie1", "linie2"]
    
    # Spezialbehandlung für Grau-Overlay-Elemente
    is_grey_overlay = element.get("obj") == "grau"

    # Auslesen von gutab-Attribut
    gutab = element.get("gutab") or ""
    
    # Prüfe auf Leerzeilen-Element
    leerzeile_attr = element.get("leerzeile")
    is_empty_row_element = leerzeile_attr is not None and not subelements
    
    # Überspringe nur Elemente ohne Inhalt UND ohne Linie UND ohne Leerzeile UND ohne Grau-Overlay ODER Ende für gutab-Funktionalität
    if (not subelements and not has_line and not is_empty_row_element and not is_grey_overlay) or gutab.lower() == "keinedaten":
        return tablestarted, tabelle
    
    # Zeilen durch wiederholte Spalten-Nummern erkennen
    rows = []
    current_row = {}
    seen_columns = set()
    
    # Nur verarbeiten wenn Subelemente vorhanden sind
    if subelements:
        for tag, text, elem in subelements:
            # Extrahiere Spalten-Nummer aus Tag (z.B. "t11v01" -> 1)
            if len(tag) >= 3:
                try:
                    col_num = int(tag[-2:])  # Letzte 2 Zeichen als Spaltennummer
                except ValueError:
                    continue
                
                # Wenn wir eine Spalte schon gesehen haben, beginnt eine neue Zeile
                if col_num in seen_columns and current_row:
                    rows.append(current_row)
                    current_row = {}
                    seen_columns = set()
                
                # Spalte zur aktuellen Zeile hinzufügen (auch wenn leer)
                cell_text = text.rstrip() if text else ""
                
                # Spezialbehandlung: Wenn sym-Attribut im Element gesetzt ist und Zelle leer ist
                sym_attr = elem.get("sym")
                if sym_attr and not cell_text.strip():
                    cell_text = "__" + sym_attr  # Marker für Wingdings Checkbox
                    print(f"  Spalte {col_num}: sym-Attribut '{sym_attr}' erkannt - befülle mit Wingdings Checkbox")
                
                current_row[col_num] = cell_text
                seen_columns.add(col_num)
        
        # Letzte Zeile hinzufügen
        if current_row:
            rows.append(current_row)
    
    # Prüfe ob alle Zeilen komplett leer sind (alle Werte sind leer)
    all_rows_empty = False
    if rows:
        all_rows_empty = all(
            all(not str(content).strip() for content in row.values())
            for row in rows
        )
    
    # Wenn alle Zeilen leer sind UND eine Linie definiert ist, behandle als reine Linie
    if has_line and all_rows_empty:
        print(f"Alle Zeilen sind leer und Linie ist definiert - behandle als reines Linien-Element")
        rows = []  # Lösche die leeren Zeilen, damit sie nicht verarbeitet werden
    
    print(f"Erkannt: {len(rows)} Zeilen für Tabellentyp {tabletype}, Leerzeile: {leerzeile_attr}, Leeres Element: {is_empty_row_element}, Alle leer: {all_rows_empty}")
    
    # Layout-Informationen holen
    table_config = TABLETYPES.get(layout_key, {})
    if not table_config:
        print(f"Keine Layout-Konfiguration für {layout_key}")
        return tablestarted, tabelle
    
    # Spezialbehandlung für reine Leerzeilen-Elemente (ohne Spalten)
    if is_empty_row_element:
        print(f"Reines Leerzeilen-Element erkannt für Tabellentyp {tabletype}")
        
        # Prüfe ob eine aktive globale Tabelle existiert UND der gleiche Tabellentyp ist
        if (CURRENT_TABLE_STATE["active_table"] is not None and 
            CURRENT_TABLE_STATE["table_structure"] is not None and
            CURRENT_TABLE_STATE["table_type"] == tabletype):
            print(f"Füge Leerzeile zur aktiven globalen Tabelle vom gleichen Typ ({tabletype}) hinzu")
            _add_empty_row_to_table(CURRENT_TABLE_STATE["active_table"], CURRENT_TABLE_STATE["table_structure"], leerzeile_attr, table_config)
            return True, None
        else:
            # Erstelle neue Tabelle für die Leerzeile
            if CURRENT_TABLE_STATE["active_table"] is not None:
                print(f"WARNUNG: Aktive Tabelle hat anderen Typ ({CURRENT_TABLE_STATE['table_type']} vs {tabletype}) - finalisiere aktuelle Tabelle")
                _finalize_current_global_table()
            
            print(f"Erstelle neue Tabelle für Leerzeile vom Typ {tabletype}")
            
            # Alle Spalten aus allen tablelines sammeln für korrekte Tabellenbreite
            tablelines = table_config.get("tablelines", {})
            if tablelines:
                all_columns = []
                for tableline_key, columns in tablelines.items():
                    all_columns.extend(columns)
                
                # Berechne Tabellenstruktur basierend auf vollständiger Spalten-Definition
                filled_columns = [(col_info, "") for col_info in sorted(all_columns, key=lambda col: col.get("nr", 0))]
                if filled_columns:
                    table_structure = _calculate_table_structure(filled_columns, [])
                    
                    # Neue Tabelle erstellen
                    new_table_element = _create_new_html_table(table_structure, filled_columns, [], table_config)
                    fliesstext.append(new_table_element)
                    
                    # Globale Tabellenverwaltung aktualisieren
                    CURRENT_TABLE_STATE["active_table"] = new_table_element
                    CURRENT_TABLE_STATE["table_structure"] = table_structure
                    CURRENT_TABLE_STATE["table_type"] = tabletype
                    
                    # Leerzeile zur neuen Tabelle hinzufügen
                    _add_empty_row_to_table(new_table_element, table_structure, leerzeile_attr, table_config)
                    return True, None
            
            print("WARNUNG: Konnte keine Tabelle für reine Leerzeile erstellen - überspringe")
            return tablestarted, tabelle

    # Spezialbehandlung für reine Linien-Elemente
    if has_line and not rows:
        print(f"Reines Linien-Element erkannt: {element.get('obj')} für Tabellentyp {tabletype}")
        
        # Für Linien-Elemente: Erstelle vollständige Struktur basierend auf spalten_info
        # damit die Linie über ALLE Spalten geht, nicht nur über die befüllten der vorherigen Zeile
        spalten_info = table_config.get("spalten_info", {})
        full_table_structure = None
        
        if spalten_info:
            all_columns = []
            for col_num in sorted(spalten_info.keys()):
                col_data = spalten_info[col_num]
                if col_data.get("xpos") is not None and col_data.get("xlng") is not None:
                    all_columns.append({
                        "nr": col_num,
                        "xpos": col_data["xpos"],
                        "xlng": col_data["xlng"],
                        "xlng_explicit": col_data.get("xlng_explicit", False),
                        "font": col_data.get("font"),
                        "stil": col_data.get("stil")
                    })
            
            if all_columns:
                filled_columns = [(col_info, "") for col_info in all_columns]
                full_table_structure = _calculate_table_structure(filled_columns, [])
        
        # Für Linien immer eine neue Tabelle erstellen, da colspan-Probleme auftreten können
        # wenn die vorherige Zeile eine andere Spaltenstruktur hat
        if CURRENT_TABLE_STATE["active_table"] is not None:
            print(f"Finalisiere aktuelle Tabelle vor Linie")
            _finalize_current_global_table()
        
        #if full_table_structure is not None:
        if full_table_structure is not None:
            # Erstelle neue Tabelle für die Linie mit vollständiger Spaltenstruktur
            print(f"Erstelle neue Tabelle für Linie vom Typ {tabletype}")
            
            filled_columns = [(col_info, "") for col_info in all_columns]
            
            # Neue Tabelle erstellen
            new_table_element = _create_new_html_table(full_table_structure, filled_columns, [], table_config)
            fliesstext.append(new_table_element)
            
            # Globale Tabellenverwaltung aktualisieren
            CURRENT_TABLE_STATE["active_table"] = new_table_element
            CURRENT_TABLE_STATE["table_structure"] = full_table_structure
            CURRENT_TABLE_STATE["table_type"] = tabletype
            
            # Linie zur neuen Tabelle hinzufügen
            _add_line_row_to_table(new_table_element, full_table_structure, element.get("obj"), table_config)
            return True, None
        else:
            print("WARNUNG: Konnte keine vollständige Tabellenstruktur für Linie erstellen - überspringe")
            return tablestarted, tabelle


    # Alle tablelines zusammenfassen, um alle Spalten zu erhalten
    tablelines = table_config.get("tablelines", {})
    if not tablelines:
        print(f"Keine tablelines in der Konfiguration für {layout_key}")
        return tablestarted, tabelle
    
    # Alle Spalten aus allen tablelines sammeln
    all_columns = []
    for tableline_key, columns in tablelines.items():
        all_columns.extend(columns)
    
    # Nach Spalten-Nummer sortieren
    config = sorted(all_columns, key=lambda col: col.get("nr", 0))
    
    # Für jede Zeile in diesem Element
    for row_idx, row_data in enumerate(rows, 1):
        print(f"\n--- Verarbeite Element {tabletype}, Zeile {row_idx} ---")
        
        # Nur befüllte Spalten für diese Zeile filtern
        filled_columns = []
        # Prüfe ob alle Spalten der aktuellen Zeile leer sind (aber definiert)
        all_row_columns_empty = False
        defined_columns_in_row = []
        
        for col_info in config:
            col_num = col_info.get("nr", 0)
            cell_content = row_data.get(col_num, "")
            
            # Prüfe, ob diese Spalte in der aktuellen Zeile definiert ist
            if col_num in row_data:
                defined_columns_in_row.append((col_info, cell_content))
            
            # Für Linien-Elemente: auch leere Spalten mit Stil-Attributen als "befüllt" betrachten
            has_content = cell_content.strip()
            has_style_attributes = False
            
            if not has_content and has_line and col_num in row_data:
                # Prüfe das ursprüngliche Element auf Stil-Attribute
                original_elem = None
                for tag, text, elem in subelements:
                    if len(tag) >= 3:
                        try:
                            elem_col_num = int(tag[-2:])
                            if elem_col_num == col_num:
                                original_elem = elem
                                break
                        except (ValueError, IndexError):
                            pass
                
                if original_elem is not None and (original_elem.get("stil") or original_elem.get("font")):
                    has_style_attributes = True
            
            if has_content or has_style_attributes:
                filled_columns.append((col_info, cell_content))
        
        # Prüfe ob alle definierten Spalten in dieser Zeile leer sind
        if defined_columns_in_row and not filled_columns:
            all_row_columns_empty = True
            print(f"  Alle {len(defined_columns_in_row)} Spalten in Zeile {row_idx} sind leer - Zeile wird trotzdem ausgegeben")
            # Füge alle definierten Spalten als leere Spalten hinzu
            filled_columns = defined_columns_in_row
        
        if not filled_columns:
            print(f"  Keine definierten Spalten in Zeile {row_idx} - überspringe")
            continue
        
        # Prüfe auf Grau-Overlay-Spalten und identifiziere betroffene Spalten
        grey_affected_columns = []
        for tag, text, elem in subelements:
            if elem.get("obj") == "grau":
                # Finde die entsprechende Spaltenkonfiguration
                if len(tag) >= 3:
                    try:
                        overlay_col_num = int(tag[-2:])
                        # Finde die Spaltenkonfiguration für diese Overlay-Spalte
                        overlay_col_info = None
                        for col_info in config:
                            if col_info.get("nr", 0) == overlay_col_num:
                                overlay_col_info = col_info
                                break
                        
                        if overlay_col_info:
                            # Ermittele welche Spalten von diesem Overlay betroffen sind
                            affected = _get_grey_overlay_affected_columns(overlay_col_info, config)
                            grey_affected_columns.extend(affected)
                            print(f"  Grau-Overlay in Spalte {overlay_col_num} betrifft Spalten: {affected}")
                        
                    except (ValueError, IndexError):
                        pass
        
        # Entferne Duplikate
        grey_affected_columns = list(set(grey_affected_columns))
        
        # Spaltenstruktur für diese Zeile berechnen
        table_structure = _calculate_table_structure(filled_columns, subelements)
        
        print(f"  Berechnete Struktur: {len(table_structure['columns'])} Spalten, Breite: {table_structure['total_width']}mm")
        print(f"  Aktueller globaler Zustand: Typ={CURRENT_TABLE_STATE['table_type']}, Aktiv={CURRENT_TABLE_STATE['active_table'] is not None}")
        
        # Prüfe ob diese Zeile zur aktuell aktiven globalen Tabelle passt
        can_use_current_table = (
            CURRENT_TABLE_STATE["active_table"] is not None and
            CURRENT_TABLE_STATE["table_type"] == tabletype and
            _are_table_structures_compatible(CURRENT_TABLE_STATE["table_structure"], table_structure)
        )
        
        if can_use_current_table:
            print(f"  Zeile {row_idx} ist kompatibel mit globaler Tabelle - füge als neue Zeile hinzu")
            
            # Neue Zeile zur bestehenden globalen Tabelle hinzufügen
            _add_row_to_existing_table(CURRENT_TABLE_STATE["active_table"], table_structure, filled_columns, subelements, table_config, grey_affected_columns)
        else:
            print(f"  Zeile {row_idx} benötigt neue Tabelle (Struktur nicht kompatibel oder andere Tabelle)")
            
            # Neue Tabelle erstellen und global verwalten
            new_table_element = _create_new_html_table(table_structure, filled_columns, subelements, table_config)
            fliesstext.append(new_table_element)
            
            # Globale Tabellenverwaltung aktualisieren
            CURRENT_TABLE_STATE["active_table"] = new_table_element
            CURRENT_TABLE_STATE["table_structure"] = table_structure
            CURRENT_TABLE_STATE["table_type"] = tabletype
            
            # Erste Zeile zur neuen Tabelle hinzufügen  
            _add_row_to_existing_table(new_table_element, table_structure, filled_columns, subelements, table_config, grey_affected_columns)
    
    # Prüfe ob eine Leerzeile nach Zeilen mit Spalten eingefügt werden soll
    if leerzeile_attr and rows:
        print(f"  Leerzeile-Attribut erkannt für Zeile mit Spalten - füge Leerzeile hinzu")
        if can_use_current_table:
            _add_empty_row_to_table(CURRENT_TABLE_STATE["active_table"], CURRENT_TABLE_STATE["table_structure"], leerzeile_attr, table_config)
        else:
            _add_empty_row_to_table(new_table_element, table_structure, leerzeile_attr, table_config)
    
    # Prüfe ob Linien hinzugefügt werden sollen (obj="linie1" oder "linie2")
    if element.get("obj") == "linie1" or element.get("obj") == "linie2":
        print(f"Linie erkannt: {element.get('obj')} - füge Linienzeile hinzu")
        
        # Lokale Variablen prüfen um Fehler zu vermeiden
        has_table_created = 'new_table_element' in locals() and 'table_structure' in locals()
        
        # Verwende die Struktur der gerade verarbeiteten Zeile, wenn verfügbar
        if rows and has_table_created:
            # Wenn wir gerade eine neue Tabelle erstellt haben, verwende deren Struktur
            print(f"  Füge Linie zur gerade erstellten Tabelle hinzu (Breite: {table_structure['total_width']}mm)")
            _add_line_row_to_table(new_table_element, table_structure, element.get("obj"), table_config)
        elif CURRENT_TABLE_STATE["active_table"] is not None and CURRENT_TABLE_STATE["table_structure"] is not None:
            # Andernfalls verwende die aktive Tabelle
            current_structure = CURRENT_TABLE_STATE["table_structure"]
            current_table = CURRENT_TABLE_STATE["active_table"]
            print(f"  Füge Linie zur aktiven Tabelle hinzu (Breite: {current_structure['total_width']}mm)")
            _add_line_row_to_table(current_table, current_structure, element.get("obj"), table_config)
        else:
            print("WARNUNG: Keine aktive Tabelle für Linie gefunden")
    
    print(f"\nElement {tabletype} abgeschlossen - {len(rows)} Zeilen verarbeitet")
    return True, None

def _calculate_table_structure(filled_columns, subelements):
    """
    Berechnet die Tabellenstruktur einer Zeile für Kompatibilitätsprüfung.
    Rückgabe: Dictionary mit Spaltenstruktur-Informationen
    """
    if not filled_columns:
        return None
    
    # Sortiere befüllte Spalten nach xpos
    filled_columns.sort(key=lambda x: float(x[0].get("xpos", 0)))
    
    # Erste xpos bestimmen für Offset-Berechnung
    first_xpos = float(filled_columns[0][0].get("xpos", 0))
    
    # Spaltenstruktur aufbauen
    table_columns = []
    
    # Offset-Spalte falls nötig
    if first_xpos > 0:
        table_columns.append(("empty", first_xpos, ""))
    
    # Befüllte Spalten und Lücken
    for i, (col_info, content) in enumerate(filled_columns):
        col_xpos = float(col_info.get("xpos", 0))
        col_xlng = float(col_info.get("xlng", 10))
        
        # Prüfe ob dies die letzte Spalte ist und ob sie RAHMENBREITE überschreitet
        # NUR korrigieren wenn xlng NICHT explizit gesetzt wurde
        is_last_column = (i == len(filled_columns) - 1)
        xlng_explicit = col_info.get("xlng_explicit", False)
        if is_last_column and not xlng_explicit:
            max_breite = float(RAHMENBREITE)
            col_end_calculated = col_xpos + col_xlng
            if col_end_calculated > max_breite:
                # Schneide bei RAHMENBREITE ab
                col_xlng = max(10.0, max_breite - col_xpos)
                print(f"    KORREKTUR: Letzte Spalte bei xpos={col_xpos} von {col_info.get('xlng')}mm auf {col_xlng}mm begrenzt (RAHMENBREITE={max_breite}mm, xlng nicht explizit)")
        
        col_end = col_xpos + col_xlng
        
        # Aktuelle Spalte hinzufügen
        table_columns.append(("filled", col_xlng, content))
        
        if i < len(filled_columns) - 1:
            # Prüfe Lücke zur nächsten Spalte
            next_col_info, _ = filled_columns[i + 1]
            next_xpos = float(next_col_info.get("xpos", 0))
            
            if col_end < next_xpos:
                gap_width = next_xpos - col_end
                table_columns.append(("gap", gap_width, ""))
            elif col_end > next_xpos:
                # Überlappung korrigieren
                corrected_width = next_xpos - col_xpos
                table_columns[-1] = ("filled", corrected_width, content)
    
    # Strukturdefinition ohne Inhalte (nur Spaltentypen und Breiten)
    structure = {
        "columns": [(col_type, width) for col_type, width, _ in table_columns],
        "total_width": sum(width for _, width, _ in table_columns),
        "first_xpos": first_xpos
    }
    
    return structure


def _are_table_structures_compatible(structure1, structure2):
    """
    Prüft ob zwei Tabellenstrukturen kompatibel sind (gleiche Spaltenaufteilung).
    """
    if not structure1 or not structure2:
        return False
    
    # Gleiche Anzahl Spalten
    if len(structure1["columns"]) != len(structure2["columns"]):
        return False
    
    # Gleiche Spaltenbreiten und -typen (mit Toleranz für Breiten)
    tolerance = 0.1  # 0.1mm Toleranz
    
    for (type1, width1), (type2, width2) in zip(structure1["columns"], structure2["columns"]):
        if type1 != type2:
            return False
        if abs(width1 - width2) > tolerance:
            return False
    
    # Gleiche erste xpos Position (mit Toleranz)
    if abs(structure1["first_xpos"] - structure2["first_xpos"]) > tolerance:
        return False
    
    return True


def _create_new_html_table(table_structure, filled_columns, subelements, table_config):
    """
    Erstellt ein neues HTML-Tabellen-Element basierend auf der Tabellenstruktur.
    """
    total_width = table_structure["total_width"]
    # Erhöhe Gesamtbreite um 0.5mm für die vergrößerte letzte Spalte
    adjusted_total_width = total_width + 0.5
    
    # HTML-Tabelle erstellen
    table_element = ET.Element("table")
    if table_config and 'rahmen' in table_config:
        if table_config['rahmen'] == "rahmen1":
            table_element.set("border", "1")
        else:
            table_element.set("border", "0")
    else:
        table_element.set("border", "0")
    # table_element.set("cellpadding", "0")   # RKE Abstand innen von 1 auf 0 gesetzt, damit Zeilenabstand passt
    table_element.set("unit", "mm")
    
    # Basis-Style für Tabelle
    base_style = f"border-collapse:collapse; margin-left:0mm; table-layout:fixed; width:{adjusted_total_width}mm;"
    
    # Font-Style aus table_config hinzufügen
    font_style = _extract_font_style_from_layout(table_config) if table_config else ""
    
    # Line-Height aus table_config hinzufügen falls gesetzt und ungleich 1
    linesp_style = ""
    if table_config and table_config.get("linesp"):
        linesp_value = float(table_config["linesp"]) if isinstance(table_config["linesp"], str) else table_config["linesp"]
        if linesp_value != 1.0:
            linesp_style = f"line-height:{linesp_value}mm;"
            print(f"    Tabelle mit line-height: {linesp_value}mm")
    
    table_element.set("style", base_style + font_style + linesp_style)
    
    print(f"  Neue HTML-Tabelle erstellt: {len(table_structure['columns'])} Spalten, Gesamtbreite: {adjusted_total_width}mm (urspr. {total_width}mm + 0.5mm)")
    
    return table_element


def _add_row_to_existing_table(table_element, table_structure, filled_columns, subelements, table_config, grey_affected_columns=None):
    """
    Fügt eine neue Zeile zu einer bestehenden HTML-Tabelle hinzu.
    """
    # Neue Tabellenzeile erstellen
    tr_element = ET.SubElement(table_element, "tr")
    
    # Spalten nach xpos sortieren
    filled_columns.sort(key=lambda x: float(x[0].get("xpos", 0)))
    
    # Spalten für diese Zeile aufbauen (basierend auf table_structure)
    filled_content_index = 0
    
    for col_index, (col_type, col_width) in enumerate(table_structure["columns"]):
        # Prüfe ob dies die letzte Spalte ist und vergrößere sie um 0.5mm
        is_last_column = (col_index == len(table_structure["columns"]) - 1)
        adjusted_width = col_width + 0.5 if is_last_column else col_width
        
        # Basis-Zellen-Stil mit Breite
        cell_style = f'width:{adjusted_width}mm;'
        
        if col_type == "empty" or col_type == "gap":
            # Leer-/Lücken-Spalte - keine zusätzlichen Font-Eigenschaften erforderlich
            td_element = ET.SubElement(tr_element, "td")
            td_element.set("style", cell_style)
            td_element.text = " "
        else:
            # Befüllte Spalte
            if filled_content_index < len(filled_columns):
                col_info, content = filled_columns[filled_content_index]
                col_num = col_info.get("nr", 0)
                
                # Prüfe ob diese Spalte grau eingefärbt werden soll
                is_grey_column = (grey_affected_columns and col_num in grey_affected_columns)
                if is_grey_column:
                    cell_style += 'background-color:lightgrey;'
                
                # Subelement für Styling finden
                subelement = None
                for tag, text, elem in subelements:
                    if text.strip() == content.strip():
                        try:
                            if int(tag[-2:]) == col_num:
                                subelement = elem
                                break
                        except ValueError:
                            continue
                
                # Styling anwenden
                if subelement is not None:
                    # Stil-Hierarchie: Tabelle -> Spalte -> Zelle
                    stil = _merge_table_styles(table_config, subelement, col_num)
                    if stil:
                        if "r" in stil:
                            cell_style += "text-align:right;"
                        elif "z" in stil:
                            cell_style += "text-align:center;"
                        
                        if "f" in stil:
                            cell_style += "font-weight:bold;"
                        
                        if "u" in stil:
                            cell_style += "text-decoration:underline;"
                    
                    # Font-Hierarchie: Tabelle -> Spalte -> Zelle - nur Abweichungen hinzufügen
                    cell_font = _resolve_table_font(table_config, subelement, col_num)
                    optimized_font_style = _get_optimized_cell_font_style(table_config, cell_font)
                    cell_style += optimized_font_style
                
                # Tabellenzelle mit Inhalt erstellen
                td_element = ET.SubElement(tr_element, "td")
                td_element.set("style", cell_style)
                div_element = ET.SubElement(td_element, "div")
                
                # Spezialbehandlung für Wingdings Checkbox
                if content[:8] == "__kasten":
                    # Erstelle span mit Wingdings Font für das Checkbox-Symbol
                    span_element = ET.SubElement(div_element, "span")
                    span_element.set("style", "font-family:Wingdings;font-size:14pt;")
                    if content[:9] == "__kasten1":
                        span_element.text = "o"  # 'o' in Wingdings = leeres Kästchen
                    elif content[:9] == "__kasten2":
                        span_element.text = "&#253;"  # 'o' in Wingdings = leeres Kästchen
                else:
                    div_element.text = content
                
                filled_content_index += 1
            else:
                # Fallback für fehlende Inhalte
                td_element = ET.SubElement(tr_element, "td")
                td_element.set("style", cell_style)
                td_element.text = " "


def _add_line_row_to_table(table_element, table_structure, line_type, table_config=None):
    """
    Fügt eine Linienzeile zu einer bestehenden HTML-Tabelle hinzu.
    Basiert auf der Logik aus der alten Tabellenverarbeitung.
    
    Args:
        table_element: Das HTML-Tabellen-Element
        table_structure: Die Tabellenstruktur mit Spalten-Info
        line_type: "linie1" oder "linie2" für unterschiedliche Linienstärken
        table_config: Tabellen-Konfiguration mit Font-Informationen
    """
    print(f"  Füge Linienzeile hinzu: {line_type}")
    
    # Berechne Abstand basierend auf Tabellen-Font-Größe (halbe Font-Größe, abgerundet)
    table_font_size = 11  # Fallback
    if table_config and table_config.get("font") and table_config["font"].get("size"):
        table_font_size = int(table_config["font"]["size"])
    
    margin_font_size = max(1, table_font_size // 2)  # Hälfte abgerundet, mindestens 1pt
    print(f"    Verwende Tabellen-Font-Größe: {table_font_size}pt -> Abstand: {margin_font_size}pt")
    
    # Neue Tabellenzeile für Linie erstellen
    linien_zeile = ET.SubElement(table_element, "tr")
    linien_spalte = ET.SubElement(linien_zeile, "td")
    
    # Colspan auf Anzahl der Spalten setzen (alle Spalten in der Struktur)
    spalten_anzahl = len(table_structure["columns"])
    linien_spalte.set("colspan", str(spalten_anzahl))
    
    # Linien-Inhalt erstellen (basierend auf alter Logik)
    linien_spalte.set("style", "padding:0; border:0;")
    
    # Oberer Abstand
    margin_top = ET.SubElement(linien_spalte, "div")
    margin_top.set("style", f"font-size:{margin_font_size}pt;line-height:1; margin:0; padding:0;")
    margin_top.text = "&nbsp;"
    
    # Linie als interne Tabelle
    line_table = ET.SubElement(linien_spalte, "table")
    line_table.set("border", "1")
    line_table.set("cellpadding", "0")
    line_table.set("style", "border-collapse:collapse; margin:0; table-layout:fixed; width:100%;")
    line_tr = ET.SubElement(line_table, "tr")
    line_td = ET.SubElement(line_tr, "td")
    
    # Linienstärke je nach Typ
    if line_type == "linie1":
        line_td.set("style", "font-size:0.1pt;line-height:0.1pt; height:1px; padding:0;")
    else:  # linie2
        line_td.set("style", "font-size:0.1pt;line-height:0.1pt; height:2px; padding:0;")
    line_td.text = "&nbsp;"
    
    # Unterer Abstand
    margin_bottom = ET.SubElement(linien_spalte, "div")
    margin_bottom.set("style", f"font-size:{margin_font_size}pt;line-height:1; margin:0; padding:0;")
    margin_bottom.text = "&nbsp;"
    
    print(f"  Linienzeile hinzugefügt mit colspan={spalten_anzahl}, Typ: {line_type}")



def _add_empty_row_to_table(table_element, table_structure, leerzeile_value="1", table_config=None):
    """
    Fügt Leerzeilen zu einer bestehenden HTML-Tabelle hinzu.
    
    Args:
        table_element: Das HTML-Tabellen-Element
        table_structure: Die Tabellenstruktur mit Spalten-Info
        leerzeile_value: Wert des leerzeile-Attributs (str)
        table_config: Tabellen-Konfiguration mit Font-Informationen
    """
    print(f"  Füge Leerzeile hinzu: '{leerzeile_value}'")
    
    # Bestimme die Basis-Fontgröße aus der Tabellenkonfiguration oder Fallback
    base_font_size = 11  # Fallback
    base_font_family = "Liberation Sans"  # Fallback
    
    if table_config and table_config.get("font"):
        table_font = table_config["font"]
        if table_font.get("size"):
            base_font_size = int(table_font["size"])
        if table_font.get("name"):
            base_font_family = table_font["name"]
        print(f"    Verwende Tabellen-Font: {base_font_size}pt, {base_font_family}")
    else:
        print(f"    Verwende Fallback-Font: {base_font_size}pt, {base_font_family}")
    
    # Zeilenhöhe für die Basis-Fontgröße aus fonttable ermitteln
    font_linesp = fonttable_linesp.get("a" + str(base_font_size), 1)

    # Parse leerzeile_value
    leerzeile_str = str(leerzeile_value).lower().strip()
    
    # Bestimme Anzahl der Zeilen und Font-Größe
    num_rows = 1
    font_size_style = ""
    
    if leerzeile_str == "halb":
        # "halb" entspricht 0.5
        half_line_height = font_linesp * 0.5        
        font_size_style = f"line-height:" + str(half_line_height) + "mm"
        num_rows = 1
        
    elif leerzeile_str.isdigit():
        # Ganze Zahl: n Leerzeilen mit Tabellen-Schrift
        num_rows = int(leerzeile_str)
        font_size_style = f"font-size:{base_font_size}pt;font-family:{base_font_family};"
        print(f"    {num_rows} Leerzeile(n) mit Tabellen-Schrift: {base_font_size}pt, {base_font_family}")
        
    else:
        try:
            # Versuche als Kommazahl zu parsen
            float_val = float(leerzeile_str.replace(",", "."))
            half_line_height = font_linesp * float_val        
            font_size_style = f"line-height:" + str(half_line_height) + "mm"
            num_rows = 1            
            
        except (ValueError, TypeError):
            # Fallback für ungültige Werte
            print(f"    WARNUNG: Kann leerzeile-Wert '{leerzeile_str}' nicht parsen - verwende Standard")
            num_rows = 1
            font_size_style = f"font-size:{base_font_size}pt;font-family:{base_font_family};"
    
    # Erstelle die entsprechende Anzahl von Leerzeilen
    for row_idx in range(num_rows):
        empty_row = ET.SubElement(table_element, "tr")
        
        # Für jede Spalte in der Struktur eine leere Zelle erstellen
        for col_type, col_width in table_structure["columns"]:
            td_element = ET.SubElement(empty_row, "td")
            cell_style = f"width:{col_width}mm;"
            
            # Font-Stil hinzufügen
            if font_size_style:
                cell_style += font_size_style
            
            td_element.set("style", cell_style)
            td_element.text = "&nbsp;"
    
    print(f"  {num_rows} Leerzeile(n) hinzugefügt mit {len(table_structure['columns'])} Spalten")


def _finalize_current_global_table(fliesstext=None):
    """
    Schließt die aktuell aktive globale Tabelle ab und setzt den Zustand zurück.
    Sollte aufgerufen werden, wenn ein Nicht-Tabellen-Element verarbeitet wird.
    """
    global CURRENT_TABLE_STATE
    
    if CURRENT_TABLE_STATE["active_table"] is not None:
        print("DEBUG: Schließe aktive globale Tabelle ab (Nicht-Tabellen-Element erkannt)")
        
        CURRENT_TABLE_STATE["active_table"] = None
        CURRENT_TABLE_STATE["table_structure"] = None
        CURRENT_TABLE_STATE["table_type"] = None


def _handle_rahmen(element, parent_element):
    # Wenn bereits ein Rahmen geöffnet ist, müssen wir ihn wieder schließen, sonst wird Tabelle geöffnet
    global ACT_RAHMEN_ELEMENT
    if ACT_RAHMEN_ELEMENT is not None:
        ACT_RAHMEN_ELEMENT = None
    else:
        # Rahmen als HTML-Tabelle erstellen
        table_element = ET.SubElement(parent_element,"table")
        table_element.set("border", "1")

        table_element.set("cellpadding", "10")   # RKE Abstand innen von 1 auf 0 gesetzt, damit Zeilenabstand passt
        table_element.set("unit", "mm")
        
        if element.get("xlng"):
            total_width = to_float(element.get("xlng"))
        else:
            total_width = RAHMENBREITE

        # Basis-Style für Tabelle
        base_style = f"border-collapse:collapse; table-layout:fixed;width:{total_width}mm;"

        if element.get("xpos"):
            xpos = to_float(element.get("xpos"))
            if xpos > 0:
                base_style += f"margin-left:{xpos}mm;"

        table_element.set("style", base_style)

        table_row = ET.SubElement(table_element, "tr")
        ACT_RAHMEN_ELEMENT = ET.SubElement(table_row, "td")


def _get_grey_overlay_affected_columns(overlay_column_info, all_columns):
    """
    Ermittelt, welche Spalten von einem Grau-Overlay (obj="grau") betroffen sind.
    
    Args:
        overlay_column_info: Dictionary mit 'xpos' und 'xlng' der Overlay-Spalte
        all_columns: Liste aller Spalten-Konfigurationen
    
    Returns:
        Liste der Spalten-Nummern, die von dem Overlay betroffen sind
    """
    affected_columns = []
    
    # Position und Breite des Overlays
    overlay_start = to_float(overlay_column_info.get("xpos", "0"))
    overlay_width = to_float(overlay_column_info.get("xlng", "0"))
    overlay_end = overlay_start + overlay_width
    
    print(f"DEBUG: Grau-Overlay von {overlay_start}mm bis {overlay_end}mm (Breite: {overlay_width}mm)")
    
    # Prüfe jede Spalte, ob sie im Overlay-Bereich liegt
    for col_info in all_columns:
        col_start = to_float(col_info.get("xpos", "0"))
        col_width = to_float(col_info.get("xlng", "0"))
        col_end = col_start + col_width
        col_nr = col_info.get("nr", 0)
        
        # Spalte ist betroffen, wenn sie sich mit dem Overlay überschneidet
        if (col_start < overlay_end and col_end > overlay_start):
            affected_columns.append(col_nr)
            print(f"DEBUG: Spalte {col_nr} ({col_start}mm-{col_end}mm) wird grau eingefärbt")
    
    return affected_columns


def _extract_font_style_from_layout(act_layout):
    """Extrahiert Font-Style-Eigenschaften aus der Tabellen-Layout-Konfiguration."""
    font_style = ""
    
    # Font-Informationen aus der Layout-Konfiguration holen
    table_font = act_layout.get("font")
    table_stil = act_layout.get("stil")
    
    if table_font:
        # Font-Größe hinzufügen
        if table_font.get("size"):
            font_style += f"font-size:{table_font['size']}pt;"
        
        # Font-Familie hinzufügen
        if table_font.get("name"):
            font_style += f"font-family:{table_font['name']};"
    
    # Stil-Eigenschaften hinzufügen
    if table_stil:
        if "f" in table_stil:
            font_style += "font-weight:bold;"
        if "u" in table_stil:
            font_style += "text-decoration:underline;"
    
    return font_style


def _get_optimized_cell_font_style(table_config, cell_font):
    """
    Erstellt optimierte Font-Style für Zelle - nur Abweichungen von der Tabelle.
    
    Args:
        table_config: Tabellen-Konfiguration mit Font-Informationen
        cell_font: Font-Informationen der Zelle
    
    Returns:
        str: CSS-Font-Style-String nur mit abweichenden Eigenschaften
    """
    if not cell_font or not table_config:
        return ""
    
    # Tabellen-Font-Informationen extrahieren
    table_font = table_config.get("font", {})
    table_font_size = table_font.get("size", "11")
    table_font_name = table_font.get("name", "Liberation Sans")
    
    # Zellen-Font-Informationen
    cell_font_size = cell_font.get("size", table_font_size)
    cell_font_name = cell_font.get("name", table_font_name)
    
    # Nur abweichende Eigenschaften hinzufügen
    font_style = ""
    
    if cell_font_size != table_font_size:
        font_style += f"font-size:{cell_font_size}pt;"
    
    if cell_font_name != table_font_name:
        font_style += f"font-family:{cell_font_name};"
    
    return font_style


def _merge_table_styles(act_layout, subelement, column_index):
    """Merged Tabellen-Stile in der Reihenfolge: Tabelle -> Spalte -> Zelle."""
    stil = act_layout.get("stil")
    
    column_style_key = f"s{column_index}stil"
    if column_style_key in act_layout and act_layout[column_style_key]:
        if stil:
            stil = merge_stile(stil, act_layout[column_style_key])
        else:
            stil = act_layout[column_style_key]
    
    cell_style = subelement.get("stil")
    if cell_style:
        if stil:
            stil = merge_stile(stil, cell_style)
        else:
            stil = cell_style
    
    return stil


def _resolve_table_font(act_layout, subelement, column_index):
    """Löst Font-Hierarchie auf: Tabelle -> Spalte -> Zelle."""
    table_font = act_layout.get("font")
    
    column_font_key = f"s{column_index}font"
    if column_font_key in act_layout and act_layout[column_font_key]:
        table_font = act_layout[column_font_key]
    
    cell_font_attr = subelement.get("font")
    if cell_font_attr:
        cell_font = analyze_font(cell_font_attr)
        if cell_font:
            table_font = cell_font
    
    return table_font


def create_cdata_element(parent, element_name, xml_content, element_type="text"):
    """
    Erstellt ein CDATA-Element mit bereinigtem XML-Inhalt.
    
    Args:
        parent: Parent XML-Element
        element_name (str): Name des zu erstellenden Elements
        xml_content: XML-Element dessen Inhalt als CDATA gesetzt werden soll
        element_type (str): Typ-Attribut für das Element (default: "text")
    
    Returns:
        ET.Element: Das erstellte CDATA-Element
    """
    cdata_element = None
    
    # XML-Inhalt zu String konvertieren
    cdata_text = ET.tostring(xml_content, encoding="UTF-8", method="xml")
    
    # Bereinigungen durchführen
    cdata_text = cdata_text.replace(b"<text_to_delete>", b"")
    cdata_text = cdata_text.replace(b"</text_to_delete>", b"")
    cdata_text = cdata_text.replace(b"<text_to_delete/>", b"")
    cdata_text = cdata_text.replace(b"&amp;", b"&")

    # CDATA setzen
    if cdata_text.decode("UTF-8").strip() != "":
        cdata_element = ET.SubElement(parent, element_name)
        cdata_element.set("type", element_type)
        cdata_element.text = CDATA("<a hidden>[not combine]</a>" + cdata_text.decode("UTF-8"))
    
    return cdata_element


def _handle_tbx(name_tbx, element, fliesstext):

    if name_tbx.lower() == "gruss1":
        optionl_gruss1_data = element.find("./SEITE_STD_GRUSS1")
        gruss = ET.SubElement(fliesstext, "div")
        gruss.set("style", "font-size:10pt; font-family:Arial, sans-serif; margin-top:10pt;")
        if optionl_gruss1_data is not None:
            seite_gruss1_z1 = optionl_gruss1_data.find("./SEITE_GRUSS1_Z1").text if optionl_gruss1_data.find("./SEITE_GRUSS1_Z1") is not None else ""
            seite_gruss1_z2 = optionl_gruss1_data.find("./SEITE_GRUSS1_Z2").text if optionl_gruss1_data.find("./SEITE_GRUSS1_Z2") is not None else ""
            
            z1 = ET.SubElement(gruss, "span")
            z1.text = seite_gruss1_z1
            ET.SubElement(gruss, "br")
            z2 = ET.SubElement(gruss, "span")
            z2.text = seite_gruss1_z2            
        else:
            z1 = ET.SubElement(gruss, "span")
            z1.text = '$GRUSS1_Z1$'
            ET.SubElement(gruss, "br")
            z2 = ET.SubElement(gruss, "span")
            z2.text = '$GRUSS1_Z2$'
            # _add_field('GRUSS1_Z1', gruss)
            # ET.SubElement(gruss, "br")
            # _add_field('GRUSS1_Z2', gruss)


def process_page_part(seite_daten, fliesstext, statictext, parent):
    """
    Verarbeitet XML-Seitendaten und konvertiert sie zu HTML-Fließtext.
    
    Diese Funktion ist der Hauptprozessor für die Konvertierung von UDK-XML
    zu HTML. Sie behandelt verschiedene XML-Element-Typen wie Textblöcke,
    Tabellen, Zeilenumbrüche und Layout-Definitionen.
    """
    global ACT_RAHMEN_ELEMENT
    global first_bv_with_ypos
    tablestarted = None
    tabelle = None
    last_element = None
    last_element_was_table = None
    end_with_br = False
    list_element = None
    
    # Aktuelle Ziel-Variable für die Ausgabe (wird durch layout_bv gesteuert)
    target_container = fliesstext
    previous_ypos = None  # Speichert vorherigen ypos-Zustand

    xml_elemente = seite_daten.findall("./*")

    for element in xml_elemente:
        tag = element.tag

        if list_element is not None and tag != "lv":
            list_element = None
        
        # Zeilenumbrüche mit Font-Größe (v001, v102, etc.)
        if tag.startswith("v") and len(tag) >= 4:
            last_element, end_with_br = _handle_line_break_element(element, target_container, end_with_br)
            # last_element, end_with_br = _handle_line_break_element(element, fliesstext, end_with_br)
            last_element_was_table = None
            tablestarted = None
            seite_daten.remove(element)
        
        # Linien (sl101)
        elif tag == "sl101":
            last_element, end_with_br = _handle_line(target_container, end_with_br)
            last_element_was_table = None
            seite_daten.remove(element)

        # Barcode39 und Barcode
        elif tag == "barcode39" or tag == "barcode":
            # Globale Tabelle vor Barcode finalisieren
            _finalize_current_global_table()
            
            # Aktuellen Fließtext vor Barcode abschließen
            create_cdata_element(parent, "dynamicData", fliesstext, "text")
            
            seite_daten.remove(element)

            # Barcode Eintrag im XML erstellen
            barcode = ET.SubElement(parent, "dynamicData")
            barcode.set("type",tag)
            barcode.text = element.text

            # Neuen leeren Fließtext beginnen und Variable aktualisieren
            fliesstext.clear()  # Alten Inhalt löschen
            # Alternativ: fliesstext = ET.Element("text_to_delete") würde auch funktionieren
        
        elif tag == "f001":
            # Globale Tabelle vor Seitenumbruch finalisieren
            _finalize_current_global_table()
            
            # Aktuellen Fließtext vor Seitenumbruch abschließen
            create_cdata_element(parent, "dynamicData", fliesstext, "text")
            fliesstext.clear()  # Alten Inhalt löschen
            
            # Seitenumbruch im XML erstellen
            pagebreak = ET.SubElement(parent, "dynamicData")
            pagebreak.set("type","pagebreak")
            pagebreak.set("freespace",element.get("zusha"))

            subelemente = element.findall("*")
            if subelemente:
                process_page_part(element, fliesstext, statictext, parent)

            create_cdata_element(parent, "dynamicData", fliesstext, "text")

            # Neuen leeren Fließtext beginnen und Variable aktualisieren
            fliesstext.clear()  # Alten Inhalt löschen
            # Alternativ: fliesstext = ET.Element("text_to_delete") würde auch funktionieren

        # Formatierte Textelemente (b201, b401f, etc.)
        elif (tag.startswith("b") and not tag.startswith("bv")):
            last_element, end_with_br = _handle_text_element(element, target_container, end_with_br)
            last_element_was_table = None
            tablestarted = None
            seite_daten.remove(element)
        
        # Formatierte Hyperlinks (h201)
        elif (tag.startswith("h201")):
            last_element, end_with_br = _handle_text_element(element, target_container, end_with_br)
            last_element_was_table = None
            tablestarted = None
            seite_daten.remove(element)
        
        # Textblöcke (bv)
        elif tag == "bv":
            last_element, end_with_br = _handle_block_element(element, target_container, end_with_br,)
            last_element_was_table = None
            tablestarted = None
            seite_daten.remove(element)
            if first_bv_with_ypos: 
                first_bv_with_ypos = False

        
        # Textblöcke mit finaler Markierung (bvF)
        elif tag == "bvF":
            last_element, end_with_br = _handle_block_element(element, target_container, end_with_br, is_final=True)
            last_element_was_table = None
            tablestarted = None
            seite_daten.remove(element)
        
        # Überschriften-Font-Definitionen (layout_uv)
        elif tag == "layout_uv":
            _handle_uv_font(element)
            seite_daten.remove(element)

        # Gruppenüberschriften-Font-Definitionen (layout_guv)
        elif tag == "layout_guv":
            _handle_guv_font(element)
            seite_daten.remove(element)

        # Überschriften (uv)
        elif tag == "uv":
            # ACTFONTUV            
            last_element, end_with_br = _handle_uv_element(element, target_container, end_with_br)
            last_element_was_table = None
            tablestarted = None
            seite_daten.remove(element)

        # Gruppenüberschriften (guv)
        elif tag == "guv":            
            # ACTFONTGUV  
             
            if element.text is not None and element.text == "keineDaten":
                seite_daten.remove(element)
                continue
                  
            subelemente = element.findall("*")
            for subelement in subelemente:    
                last_element, end_with_br = _handle_guv_element(subelement, target_container, end_with_br)
            if ACTFONTGUV['leerzeile'] is not None:
                ET.SubElement(target_container, "br")
            last_element_was_table = None
            tablestarted = None
            seite_daten.remove(element)

        elif tag == "rahmen":
            # Rahmen-Elemente werden ignoriert
            _handle_rahmen(element,target_container)
            if ACT_RAHMEN_ELEMENT is not None:
                target_container = ACT_RAHMEN_ELEMENT
            seite_daten.remove(element)

        # Layout-Font-Definitionen (layout_bv)
        elif tag == "layout_bv":
            _handle_layout_font(element)
            # Prüfe ob vorheriges statictext abgeschlossen werden muss
            # if previous_ypos is not None and ACTFONT.get("ypos") is not None:
            if previous_ypos is not None:

                # Vorheriges statictext hatte ypos gesetzt - jetzt abschließen
                print(f"DEBUG: Schließe statictext ab (vorherige ypos={previous_ypos})")
                create_cdata_element(seite_daten, "staticData", statictext, "text")
                statictext.clear()  # Statictext für neuen Block leeren
            
            
            first_bv_with_ypos = False
            # Prüfe ob ypos gesetzt ist und schalte Ziel-Container um
            if ACTFONT.get("ypos") is not None:
                target_container = statictext
                previous_ypos = ACTFONT.get("ypos")
                first_bv_with_ypos = True
                print(f"DEBUG: Wechsel zu statictext (ypos={ACTFONT['ypos']})")
            else:
                # if previous_ypos is not None:
                #     target_container = statictext
                # else:
                target_container = fliesstext
                previous_ypos = None
            
            seite_daten.remove(element)
        
        # Layout-Listen-Definitionen (layout_lv)
        elif tag == "layout_lv":
            _handle_list_font(element)
            seite_daten.remove(element)

        elif tag == "lv":
            list_element = _handle_lv(element, target_container, list_element)
            seite_daten.remove(element) 

        # Tabellen-Layout-Definitionen (layout_t01v, layout_t02v, etc.)
        elif tag.startswith("layout_t") and len(tag) >= 10:
            last_element = _handle_table_layout_v2(element, last_element, last_element_was_table, target_container)
            tablestarted = None
            
            # Layout-Definitionen finalisieren aktuelle globale Tabelle
            _finalize_current_global_table()
            
            seite_daten.remove(element)
        
        # Tabellen-Daten (t01v, t02v, etc.)
        elif tag.startswith("t") and tag.endswith("v") and len(tag) >= 4:
            tablestarted, tabelle = _handle_table_data_v2(element, target_container, tablestarted, tabelle)
            last_element_was_table = True
            seite_daten.remove(element)

        elif tag == "SEITE_STD":
            name_tbx = element.find("./SEITE_STD_ELEMENT/SEITE_STD_NAME").text if element.find("./SEITE_STD_ELEMENT/SEITE_STD_NAME") is not None else None
            if name_tbx is not None and name_tbx.strip() != "":
                if name_tbx.lower() in ("gruss1"):
                    _handle_tbx(name_tbx, element, target_container)
                    seite_daten.remove(element) 

        # Zentrale Prüfung am Ende der Schleife: Finalisiere globale Tabelle bei Nicht-Tabellen-Elementen
        is_table_element = (
            (tag.startswith("t") and tag.endswith("v") and len(tag) >= 4) or  # Tabellen-Daten
            (tag.startswith("layout_t") and len(tag) >= 10)  # Tabellen-Layout
        )
        
        if not is_table_element:
            _finalize_current_global_table()
       



def main(XML):
    # Automatische Encoding-Erkennung und -Behandlung
    try:
        # Schritt 1: Encoding aus XML-Deklaration erkennen
        detected_encoding = 'utf-8'  # Default
        
        if isinstance(XML, bytes):
            # Versuche Encoding aus XML-Deklaration zu extrahieren
            xml_header = XML[:200].decode('ascii', errors='ignore').lower()
            if 'encoding=' in xml_header:
                import re
                encoding_match = re.search(r'encoding=["\']([^"\']+)["\']', xml_header)
                if encoding_match:
                    detected_encoding = encoding_match.group(1)
                    print(f"Erkanntes Encoding aus XML-Deklaration: {detected_encoding}")
            
            # Spezialfall: Prüfe ob die Daten bereits als UTF-8 konvertiert wurden 
            # aber die XML-Deklaration noch das ursprüngliche Encoding angibt
            is_already_utf8_converted = False
            if detected_encoding.lower() in ['iso-8859-1', 'latin-1']:
                try:
                    # Probiere ISO-8859-1 Dekodierung - wenn das nicht funktioniert oder
                    # seltsame Zeichen produziert, dann sind die Daten bereits UTF-8
                    try:
                        iso_test = XML.decode('iso-8859-1')
                        # Wenn ISO-8859-1 Dekodierung UTF-8 Multi-Byte-Zeichen produziert,
                        # dann sind die Daten bereits UTF-8
                        if 'Ã' in iso_test or 'Â' in iso_test:
                            print("Erkannt: Daten sind bereits UTF-8 (enthalten UTF-8 Multibyte-Marker)")
                            is_already_utf8_converted = True
                    except UnicodeDecodeError:
                        # ISO-8859-1 Dekodierung fehlgeschlagen, Daten sind bereits UTF-8
                        print("Erkannt: Daten sind bereits UTF-8 (ISO-8859-1 Dekodierung fehlgeschlagen)")
                        is_already_utf8_converted = True
                        
                except UnicodeDecodeError:
                    # UTF-8 Dekodierung fehlgeschlagen, also sind es wahrscheinlich echte ISO-8859-1 Daten
                    pass
            
            # Schritt 2: Versuche mit erkanntem Encoding zu dekodieren
            try:
                if is_already_utf8_converted:
                    print("Verwende bereits konvertierte UTF-8 Daten und passe XML-Deklaration an")
                    xml_string = XML.decode('utf-8')
                    # XML-Deklaration auf UTF-8 korrigieren
                    xml_string = re.sub(
                        r'encoding=["\'][^"\']*["\']', 
                        'encoding="UTF-8"', 
                        xml_string, 
                        count=1
                    )
                    xml_bytes = xml_string.encode('utf-8')
                    parser = ET.XMLParser(recover=True, encoding='utf-8')
                    xml_in = ET.parse(io.BytesIO(xml_bytes), parser)
                elif detected_encoding.lower() in ['iso-8859-1', 'latin-1']:
                    print("ISO-8859-1 Encoding erkannt - konvertiere zu UTF-8")
                    xml_string = XML.decode('iso-8859-1')
                    # XML-Deklaration von ISO-8859-1 auf UTF-8 ändern
                    xml_string = re.sub(
                        r'encoding=["\'][^"\']*["\']', 
                        'encoding="UTF-8"', 
                        xml_string, 
                        count=1
                    )
                    # Konvertiere zu UTF-8 bytes für konsistente Verarbeitung
                    xml_bytes = xml_string.encode('utf-8')
                    parser = ET.XMLParser(recover=True, encoding='utf-8')
                    xml_in = ET.parse(io.BytesIO(xml_bytes), parser)
                else:
                    # UTF-8 oder anderes Encoding
                    print(f"Verwende Encoding: {detected_encoding}")
                    xml_string = XML.decode(detected_encoding)
                    xml_bytes = xml_string.encode('utf-8')
                    parser = ET.XMLParser(recover=True, encoding='utf-8')
                    xml_in = ET.parse(io.BytesIO(xml_bytes), parser)
                    
            except UnicodeDecodeError as e:
                print(f"Dekodierung mit {detected_encoding} fehlgeschlagen: {e}")
                # Fallback: Versuche verschiedene Encodings
                encodings_to_try = ['utf-8', 'iso-8859-1', 'cp1252', 'latin-1']
                xml_in = None
                
                for encoding in encodings_to_try:
                    try:
                        print(f"Versuche Encoding: {encoding}")
                        xml_string = XML.decode(encoding)
                        # Wenn es ISO-8859-1 ist, XML-Deklaration anpassen
                        if encoding.lower() in ['iso-8859-1', 'latin-1']:
                            xml_string = re.sub(
                                r'encoding=["\'][^"\']*["\']', 
                                'encoding="UTF-8"', 
                                xml_string, 
                                count=1
                            )
                        xml_bytes = xml_string.encode('utf-8')
                        parser = ET.XMLParser(recover=True, encoding='utf-8')
                        xml_in = ET.parse(io.BytesIO(xml_bytes), parser)
                        print(f"Erfolgreich mit Encoding: {encoding}")
                        break
                    except (UnicodeDecodeError, UnicodeError):
                        continue
                
                if xml_in is None:
                    # Letzter Ausweg: errors='replace'
                    print("Alle Encodings fehlgeschlagen - verwende errors='replace'")
                    xml_string = XML.decode('utf-8', errors='replace')
                    xml_bytes = xml_string.encode('utf-8')
                    parser = ET.XMLParser(recover=True, encoding='utf-8')
                    xml_in = ET.parse(io.BytesIO(xml_bytes), parser)
                    
        elif isinstance(XML, str):
            # String zu UTF-8 bytes konvertieren
            xml_bytes = XML.encode('utf-8')
            parser = ET.XMLParser(recover=True, encoding='utf-8')
            xml_in = ET.parse(io.BytesIO(xml_bytes), parser)
        else:
            # Fallback
            xml_bytes = str(XML).encode('utf-8')
            parser = ET.XMLParser(recover=True, encoding='utf-8')
            xml_in = ET.parse(io.BytesIO(xml_bytes), parser)
            
    except Exception as e:
        print(f"Parsing-Fehler: {e}")
        # Finaler Fallback
        try:
            if isinstance(XML, bytes):
                xml_string = XML.decode('utf-8', errors='replace')
            else:
                xml_string = str(XML)
            
            xml_bytes = xml_string.encode('utf-8')
            parser_fallback = ET.XMLParser(recover=True, encoding='utf-8')
            xml_in = ET.parse(io.BytesIO(xml_bytes), parser_fallback)
        except Exception as e2:
            print(f"Auch Fallback fehlgeschlagen: {e2}")
            raise

    xml_in, convert = normalize_udk_dok(xml_in)

    xml_base_path = "./UDK_DOK"

    subset = "STREAMSERVE_DRUCKDATEI.UDK_DOK"  # Berechnet den Wert für DCS XMLSUBSET
    xml_doctype = "XML:STREAMSERVE_DRUCKDATEI.UDK_DOK.<aufbereitung>"  # Berechnet den Pfad für DOCTYPE

    if convert:
        seiten = xml_in.findall(xml_base_path + "/DOK_SEITE")

        for seite in seiten:
            fliesstext = ET.Element("text_to_delete")
            statictext = ET.Element("text_to_delete")
            seite_daten = seite.find("./SEITE_DATEN")

            if seite_daten.find("./UDKXML") is not None:
                udkxml_daten = seite_daten.findall("./UDKXML")
                for udk_daten in udkxml_daten:
                    process_page_part(udk_daten, fliesstext, statictext, seite_daten)
                    seite_daten.remove(udk_daten)
            else:
                process_page_part(seite_daten, fliesstext, statictext, seite_daten)

            create_cdata_element(seite_daten, "dynamicData", fliesstext, "text")
            create_cdata_element(seite_daten, "staticData", statictext, "text")


    # Datei-Ausgabe nur wenn als Hauptprogramm ausgeführt (nicht als Modul)
    # XML als bytes und als String für verschiedene Verwendungszwecke bereitstellen
    xml_bytes = ET.tostring(xml_in, encoding="UTF-8", method="xml", xml_declaration=True)
    xml_string = xml_bytes.decode('utf-8')
    
    return {
        "XML_OUT": xml_bytes,
        "XML_OUT_STRING": xml_string,  # Neue Option für direkten String-Zugriff
        "SUBSET": subset,
        "XML_DOCTYPE": xml_doctype,
    }


if __name__ == "__main__":    
    with open("dummy.xml", "rb") as f:
        xml_data = f.read()
    ret = main(xml_data)
    
    with open("xml_out.xml", "wb") as f:
        f.write(ret["XML_OUT"])