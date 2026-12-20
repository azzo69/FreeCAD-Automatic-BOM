# SPDX-License-Identifier: LGPL-2.1-or-later
# Bom_macro.py - Generazione automatica della distinta (BOM) in TechDraw
# Copyright (c) 2026 - azzo69
#
# Questo programma è software libero: puoi ridistribuirlo e/o modificarlo
# secondo i termini della GNU Lesser General Public License, versione 2.1
# o (a tua scelta) qualsiasi versione successiva.
# Viene distribuito SENZA ALCUNA GARANZIA.
#
# This program is free software; see the GNU LGPL v2.1 or later.
# It is distributed WITHOUT ANY WARRANTY.

import datetime
import os
import re
import FreeCAD as App
import FreeCADGui as Gui

TEMPLATE_PATH = "/home/cea/Scrivania/Claudio/Lavoro/Template/Distinta00.FCStd"
START_ROW = 2
VIEW_LABEL = "BOM - Spreadsheet"

Y_BASE = 75
ROW_STEP_MM = 4

# Larghezza della distinta e distanza dal bordo destro del foglio.
BOM_WIDTH_MM = 189.0
MARGIN_RIGHT_MM = 10.0


def resolve_object(obj):
    """Segue eventuali Link fino all'oggetto reale."""
    seen = set()
    while obj and hasattr(obj, "LinkedObject"):
        key = (obj.Document.Name, obj.Name)
        if key in seen:
            break
        seen.add(key)
        linked = obj.LinkedObject
        if linked is None:
            break
        obj = linked
    return obj


CONTAINER_TYPES = ("Assembly::AssemblyObject", "App::Part")


def expand_sources(objs, depth=0):
    """Scende dentro assiemi e contenitori fino ai singoli componenti.

    Restituisce gli oggetti da usare come righe della BOM (di solito Link).
    Gli oggetti che non sono contenitori restano così come sono."""
    result = []
    for obj in objs:
        real = resolve_object(obj)
        if real is not None and real.TypeId in CONTAINER_TYPES and depth < 6:
            result += expand_sources(getattr(real, "Group", []), depth + 1)
        else:
            result.append(obj)
    return result


def find_page(doc, target_view):
    """Trova la pagina che contiene la vista, anche dentro un gruppo."""
    target_name = target_view.Name

    def contains(obj):
        if getattr(obj, "Name", None) == target_name:
            return True
        return any(contains(child) for child in getattr(obj, "Views", []))

    for obj in doc.Objects:
        if obj.TypeId == "TechDraw::DrawPage":
            if any(contains(v) for v in getattr(obj, "Views", [])):
                return obj
    return None


# --- MODIFICA 3: posizione X calcolata dal formato del foglio -------------

def page_width_mm(page):
    """Larghezza reale della pagina in mm."""
    for getter in (lambda: page.PageWidth, lambda: page.Template.Width):
        try:
            value = getter()
            value = float(getattr(value, "Value", value))
            if value > 0:
                return value
        except Exception:
            pass
    raise RuntimeError("Larghezza della pagina non leggibile.")


def bom_x(page):
    """X del centro della distinta, a MARGIN_RIGHT_MM dal bordo destro."""
    return page_width_mm(page) - MARGIN_RIGHT_MM - BOM_WIDTH_MM / 2.0


# --- MODIFICA 1: una BOM indipendente per ogni pagina ---------------------

def bom_sheet_label(page):
    return "BOM_" + page.Name


def bom_view_name(page):
    return "BOMView_" + page.Name


def find_bom_sheet(doc, label):
    for obj in doc.getObjectsByLabel(label):
        if obj.TypeId == "Spreadsheet::Sheet":
            return obj
    return None


def import_template(doc, path=TEMPLATE_PATH):
    """Importa il template e restituisce lo Spreadsheet appena creato."""
    if not os.path.isfile(path):
        raise FileNotFoundError("Template non trovato: " + path)
    before = {o.Name for o in doc.Objects}
    doc.mergeProject(path)
    doc.recompute()
    new = [o for o in doc.Objects if o.Name not in before]
    sheets = [o for o in new if o.TypeId == "Spreadsheet::Sheet"]
    if len(sheets) != 1:
        raise RuntimeError(
            "Attesa 1 spreadsheet nel template, trovate %d" % len(sheets)
        )
    return sheets[0]


def get_bom_sheet(doc, page):
    """Ritrova la BOM della pagina; se manca la importa dal template."""
    label = bom_sheet_label(page)
    sheet = find_bom_sheet(doc, label)
    if sheet is None:
        sheet = import_template(doc)
        sheet.Label = label
        print("Template importato come:", label)
    return sheet


# --------------------------------------------------------------------------

def get_cell(sheet, cell):
    try:
        return sheet.getContents(cell).strip()
    except Exception:
        return ""


def set_if_empty(sheet, cell, value):
    if not get_cell(sheet, cell):
        sheet.set(cell, str(value))


def material_name(obj):
    """Restituisce il nome leggibile del materiale."""
    try:
        material = obj.ShapeMaterial

        if isinstance(material, dict):
            for key in ("Name", "Material", "CardName"):
                value = material.get(key)
                if value:
                    return str(value)

        for attr in ("Name", "CardName", "Label"):
            value = getattr(material, attr, None)
            if value:
                return str(value)

        return ""
    except Exception:
        return ""


# Tipi del Fasteners workbench che non hanno una norma ISO/DIN vera: nella
# colonna Dimensioni si scrive la norma o la filettatura usata di solito.
# Correggi o amplia questa tabella secondo le tue abitudini.
STANDARD_LABELS = {
    "THREADEDRODINCH": "UNC",
    "THREADEDROD": "DIN 975",
}


def format_standard(text):
    """'ISO4032' -> 'ISO 4032'; i tipi in STANDARD_LABELS usano la loro voce."""
    key = re.sub(r"[\s_]", "", str(text)).upper()
    if key in STANDARD_LABELS:
        return STANDARD_LABELS[key]
    return re.sub(r"^([A-Za-z]+)\s*(\d)", r"\1 \2", str(text).strip())


def format_diameter(diameter):
    """'1/4in' -> '1/4"' (pollici); i diametri metrici restano come sono."""
    return re.sub(r"\s*in$", '"', str(diameter).strip())


# Sigla del tipo di testa delle viti, ricavata dalla norma (Type).
# Correggi o amplia questa tabella quando incontri norme nuove: per una norma
# che non è qui la macro scrive solo misura e norma, senza sigla.
SCREW_HEAD_TYPES = {
    "ISO4014": "TE",
    "ISO4016": "TE",
    "ISO4017": "TE",
    "DIN931": "TE",
    "DIN933": "TE",
    "ISO4762": "TCEI",
    "DIN912": "TCEI",
    "ISO10642": "TSEI",
    "DIN7991": "TSEI",
    "ISO7380": "TBEI",
}


def screw_head_type(type_text):
    """Sigla della testa (TE, TCEI, ...) oppure '' se la norma non è in tabella."""
    key = re.sub(r"[\s_]", "", str(type_text)).upper()
    if key in SCREW_HEAD_TYPES:
        return SCREW_HEAD_TYPES[key]
    return SCREW_HEAD_TYPES.get(key.split("-")[0], "")


# Nome da usare al posto di quello della Label per certe norme (es. i grani,
# che sono viti senza testa). Amplia la tabella quando serve.
SCREW_NAMES = {
    "ISO4026": "Grano",
    "ISO4027": "Grano",
    "ISO4028": "Grano",
    "ISO4029": "Grano",
    "DIN913": "Grano",
    "DIN914": "Grano",
    "DIN915": "Grano",
    "DIN916": "Grano",
    "THREADEDROD": "Barra filettata",
    "THREADEDRODINCH": "Barra filettata",
}


def screw_forced_name(type_text):
    """Nome imposto dalla norma (es. 'Grano') oppure '' se non c'è."""
    key = re.sub(r"[\s_]", "", str(type_text)).upper()
    if key in SCREW_NAMES:
        return SCREW_NAMES[key]
    return SCREW_NAMES.get(key.split("-")[0], "")


def fastener_length(obj):
    """Lunghezza in mm come testo ('50'), oppure '' se il fissaggio non ne ha."""
    if not hasattr(obj, "Length"):
        return ""
    raw = str(obj.Length).strip()
    if raw.lower() == "custom" and hasattr(obj, "LengthCustom"):
        value = obj.LengthCustom
        return format_dim(float(getattr(value, "Value", value)))
    text = raw.lower().replace("mm", "").strip()
    try:
        return format_dim(float(text.replace(",", ".")))
    except ValueError:
        return raw


def fastener_denomination(info, label):
    """Denominazione di un fissaggio dalla sua Label.

    Il nome è ciò che segue il "-" senza i numeri finali, messo davanti alla
    misura: "M8-Dado001" -> "Dado M8"; per le viti "M8x50-Vite" ->
    "Vite TE M8x50" (senza sigla se la norma non è in tabella).
    La misura viene dalle proprietà dell'oggetto, non dalla Label."""
    norm, diameter, length, head, forced_name = info
    name = ""
    if "-" in label:
        name = re.sub(r"\d+$", "", label.split("-", 1)[1]).strip()
    name = forced_name or name
    if length:
        size = "{}x{}".format(format_diameter(diameter), length)
        parts = [name or "Vite", head, size]
    else:
        if not name:
            return label
        parts = [name, format_diameter(diameter)]
    return " ".join(part for part in parts if part)


def fastener_info(obj):
    """Se l'oggetto è un fissaggio del Fasteners workbench restituisce
    (norma, diametro, lunghezza, sigla testa, nome imposto) come stringhe,
    altrimenti None. Lunghezza, sigla e nome imposto sono vuoti per dadi e
    rondelle."""
    if obj.TypeId != "Part::FeaturePython":
        return None
    if not (hasattr(obj, "Type") and hasattr(obj, "Diameter")):
        return None
    if obj.getGroupOfProperty("Type") != "Parameters":
        return None
    standard = str(obj.Type).strip()
    diameter = str(obj.Diameter).strip()
    if not standard or not diameter:
        return None
    length = fastener_length(obj)
    head = screw_head_type(standard) if length else ""
    forced_name = screw_forced_name(standard) if length else ""
    return (format_standard(standard), diameter, length, head, forced_name)


def format_dim(value):
    """Una misura con al massimo un decimale, senza lo zero finale."""
    text = "{:.1f}".format(value)
    if text.endswith(".0"):
        text = text[:-2]
    return text


def format_dimensions(box):
    """Ingombro in ordine decrescente: lunghezza × larghezza × spessore."""
    sizes = sorted((box.XLength, box.YLength, box.ZLength), reverse=True)
    return " × ".join(format_dim(size) for size in sizes)


def density_kg_mm3(obj):
    """Densità del materiale in kg/mm^3, oppure None se non leggibile."""
    try:
        quantity = obj.ShapeMaterial.getPhysicalValue("Density")
    except Exception:
        return None
    try:
        value = float(quantity.getValueAs("kg/mm^3"))
    except Exception:
        try:
            value = float(getattr(quantity, "Value", quantity))
        except Exception:
            return None
    return value if value > 0 else None


def set_material_if_empty_or_placeholder(sheet, cell, value):
    """Scrive il materiale solo se la cella è vuota o contiene il vecchio repr."""
    current = get_cell(sheet, cell)
    if not current or current.startswith("<Material at "):
        sheet.set(cell, str(value))


# --- Peso totale nel cartiglio --------------------------------------------

WEIGHT_FIELD = "Weight"


def cell_number(sheet, cell):
    """Valore numerico di una cella, oppure None se vuota o non numerica."""
    try:
        value = sheet.get(cell)
    except Exception:
        return None
    value = getattr(value, "Value", value)
    try:
        return float(value)
    except (TypeError, ValueError):
        pass
    try:
        return float(str(value).replace(",", "."))
    except ValueError:
        return None


def sum_weight_column(sheet, first_row, last_row):
    """Somma la colonna G (kg tot); le celle non numeriche vengono saltate."""
    total = 0.0
    for row in range(first_row, last_row + 1):
        cell = "G{}".format(row)
        number = cell_number(sheet, cell)
        if number is None:
            print("ATTENZIONE: {} vuota o non numerica, saltata nel totale".format(cell))
        else:
            total += number
    return total


def set_page_weight(page, total):
    """Scrive il totale nel campo Weight del cartiglio, lasciando gli altri."""
    template = getattr(page, "Template", None)
    if template is None:
        print("ATTENZIONE: la pagina non ha un template, peso non scritto")
        return
    texts = dict(template.EditableTexts)
    if WEIGHT_FIELD not in texts:
        print("ATTENZIONE: campo '{}' non presente nel cartiglio".format(WEIGHT_FIELD))
        return
    texts[WEIGHT_FIELD] = "{:.2f}".format(total)
    template.EditableTexts = texts


# --- Campi del cartiglio ---------------------------------------------------

def author_name(doc):
    """Nome autore impostato in FreeCAD (Preferenze > Generale > Documento).

    Se è vuoto, usa l'autore memorizzato nel documento."""
    params = App.ParamGet("User parameter:BaseApp/Preferences/Document")
    name = params.GetString("prefAuthor", "").strip()
    if not name:
        name = str(getattr(doc, "CreatedBy", "") or "").strip()
    return name


def view_scale(page, view):
    """Scala della vista; se segue la pagina, usa la scala della pagina."""
    if getattr(view, "ScaleType", "") == "Page":
        return float(page.Scale)
    return float(view.Scale)


def format_scale(scale):
    """0.5 -> '1 : 2', 2 -> '2 : 1', 1 -> '1 : 1'."""
    if scale <= 0:
        return ""
    if scale < 1:
        return "1 : " + format_dim(1.0 / scale)
    return format_dim(scale) + " : 1"


def format_creation_date(doc):
    """Data di creazione del documento in formato gg/mm/aaaa."""
    raw = str(getattr(doc, "CreationDate", "")).strip()
    try:
        return datetime.datetime.strptime(raw[:10], "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return raw


def drawing_number(doc):
    """Nome del file senza estensione; se non è salvato, l'etichetta."""
    file_name = getattr(doc, "FileName", "") or ""
    if file_name:
        return os.path.splitext(os.path.basename(file_name))[0]
    return doc.Label


def sheet_number(doc, page):
    """Posizione della pagina tra quelle del documento: '1 / 3'."""
    names = [o.Name for o in doc.Objects if o.TypeId == "TechDraw::DrawPage"]
    if page.Name not in names:
        return ""
    return "{} / {}".format(names.index(page.Name) + 1, len(names))


def set_title_block_fields(doc, page, view):
    """Scrive nel cartiglio i campi derivati, sovrascrivendoli sempre.

    SupervisorName, CheckDate e Weight non vengono toccati."""
    template = getattr(page, "Template", None)
    if template is None:
        print("ATTENZIONE: la pagina non ha un template, campi non scritti")
        return
    texts = dict(template.EditableTexts)
    values = {
        "AuthorName": author_name(doc),
        "CreationDate": format_creation_date(doc),
        "scale": format_scale(view_scale(page, view)),
        "FC-Title": drawing_number(doc),
        "SheetNumber": sheet_number(doc, page),
    }
    if not values["AuthorName"]:
        del values["AuthorName"]
        print("ATTENZIONE: nessun nome autore trovato, AuthorName non scritto")
    for field, value in values.items():
        if field not in texts:
            print("ATTENZIONE: campo '{}' non presente nel cartiglio".format(field))
            continue
        texts[field] = value
        print("Cartiglio:", field, "=", value)
    template.EditableTexts = texts


# --------------------------------------------------------------------------

def main():
    doc = App.ActiveDocument
    if doc is None:
        raise RuntimeError("Nessun documento attivo.")

    selection = Gui.Selection.getSelection()
    if len(selection) != 1:
        raise RuntimeError("Seleziona una sola vista TechDraw e rilancia la macro.")

    selected_view = selection[0]
    if not (hasattr(selected_view, "Source") or hasattr(selected_view, "XSource")):
        raise RuntimeError("L'oggetto selezionato non espone Source né XSource.")

    page = find_page(doc, selected_view)
    if page is None:
        raise RuntimeError("Non trovo la pagina TechDraw della vista selezionata.")

    # Raggruppa per documento e oggetto reale; conta i Link distinti.
    parts = {}
    all_sources = expand_sources(
        list(getattr(selected_view, "Source", []))
        + list(getattr(selected_view, "XSource", []))
    )
    for source in all_sources:
        real = resolve_object(source)
        if real is None or not hasattr(real, "Shape") or real.Shape.isNull():
            continue

        fastener = fastener_info(real)
        if fastener:
            # I fissaggi uguali (stessa norma, diametro, lunghezza) sono una
            # sola riga; il "~" li ordina dopo i pezzi.
            key = ("~FISSAGGIO",) + fastener
        else:
            key = (real.Document.Name, real.Name)
        if key not in parts:
            parts[key] = {
                "real": real,
                "links": set(),
                "link_labels": set(),
                "fastener": fastener,
            }

        link_key = (source.Document.Name, source.Name)
        parts[key]["links"].add(link_key)

        parts[key]["link_labels"].add(
            str(getattr(source, "Label", source.Name))
        )

    if not parts:
        raise RuntimeError(
            "Source/XSource non contengono oggetti con una Shape utilizzabile."
        )

    # Ordinamento ripetibile per documento e nome oggetto.
    ordered = sorted(parts.items(), key=lambda item: item[0])

    # MODIFICA 1: la BOM dipende dalla pagina della vista selezionata.
    # Si importa/ritrova solo dopo che i componenti sono stati verificati.
    sheet = get_bom_sheet(doc, page)

    for position, (key, data) in enumerate(ordered, start=1):
        real = data["real"]
        row = START_ROW + position - 1

        shape = real.Shape
        box = shape.BoundBox
        if data["fastener"]:
            dims = data["fastener"][0]  # solo la norma, es. "ISO 4014"
        else:
            dims = format_dimensions(box)
        volume = shape.Volume
        density = density_kg_mm3(real)
        qty = len(data["links"]) or 1

        label = sorted(data["link_labels"])[0] if data["link_labels"] else real.Label
        if data["fastener"]:
            label = fastener_denomination(data["fastener"], label)

        # Colonne: Pos., Q.tà, Denominazione, Dimensioni, Materiale,
        # kg cad., kg tot.
        values = {
            "A": position,
            "B": qty,
            "C": label,
            "D": dims,
        }
        if density is not None:
            values["F"] = "{:.3f}".format(volume * density)
        else:
            print("ATTENZIONE: densità non leggibile per", real.Label)

        for column, value in values.items():
            set_if_empty(sheet, "{}{}".format(column, row), value)

        set_material_if_empty_or_placeholder(
            sheet, "E{}".format(row), material_name(real)
        )

        # kg tot: la formula si scrive solo se kg cad. (F) contiene qualcosa,
        # altrimenti FreeCAD segnala un errore sulla cella.
        # Non sostituisce formule o valori già presenti.
        if get_cell(sheet, "F{}".format(row)):
            set_if_empty(sheet, "G{}".format(row), "=F{}*B{}".format(row, row))

    # MODIFICA 2: una Spreadsheet View per pagina, con nome BOMView_<pagina>.
    view_name = bom_view_name(page)
    spreadsheet_view = doc.getObject(view_name)

    if spreadsheet_view is None:
        spreadsheet_view = doc.addObject("TechDraw::DrawViewSpreadsheet", view_name)
        spreadsheet_view.Source = sheet
        spreadsheet_view.Label = VIEW_LABEL
        page.addView(spreadsheet_view)
    elif getattr(spreadsheet_view, "Source", None) != sheet:
        spreadsheet_view.Source = sheet

    # Intervallo completo: intestazione più tutte le righe componente.
    last_row = START_ROW + len(ordered) - 1
    spreadsheet_view.CellStart = "A1"
    spreadsheet_view.CellEnd = "G{}".format(last_row)

    # Posizione: Y cresce di 4 mm per ogni riga, intestazione compresa.
    # MODIFICA 3: X calcolata dalla larghezza della pagina.
    spreadsheet_view.X = bom_x(page)
    spreadsheet_view.Y = Y_BASE + (len(ordered) + 1) * ROW_STEP_MM

    doc.recompute()

    # Peso totale nel cartiglio: somma della colonna G (kg tot) già calcolata.
    total_weight = sum_weight_column(sheet, START_ROW, last_row)
    set_page_weight(page, total_weight)
    set_title_block_fields(doc, page, selected_view)
    doc.recompute()
    Gui.updateGui()

    print("BOM compilata dal foglio:", sheet.Label, "(", sheet.Name, ")")
    print("Vista TechDraw:", selected_view.Label)
    print("Pagina:", page.Label, "|", page.Name)
    print("Componenti distinti:", len(ordered))
    print("Spreadsheet View:", spreadsheet_view.Name)
    print("Intervallo celle:", "A1:G{}".format(last_row))
    print("Coordinate:", spreadsheet_view.X, spreadsheet_view.Y)
    print("Peso totale nel cartiglio: {:.2f} kg".format(total_weight))


main()
