import csv
import datetime
import io
import re
import unicodedata

DEFAULT_LOCATE_BASE_URL = "https://ku.locate.ebsco.com"
_ILLEGAL_XLSX_CHARS_RE = re.compile(r"[\x00-\x08\x0b-\x0c\x0e-\x1f]")


def clean_text(val):
    if val is None:
        return ""
    text = str(val).strip()
    # Normalize Unicode to Canonical Composition (NFC)
    # Merges decomposed MARC combining diacritics into precomposed characters
    return unicodedata.normalize("NFC", text)


def clean_excel_text(val):
    text = clean_text(val)
    if not text:
        return ""
    return _ILLEGAL_XLSX_CHARS_RE.sub("", text)


def is_instance_suppressed(item):
    if not item or not isinstance(item, dict):
        return False
    if item.get("discoverySuppress") is True or item.get("discovery_suppress") is True:
        return True
    raw = item.get("raw")
    if isinstance(raw, dict) and raw.get("discoverySuppress") is True:
        return True
    return False


def get_instance_locate_url(item, locate_base_url=DEFAULT_LOCATE_BASE_URL):
    """
    Returns the public KU Locate permalink for a non-suppressed FOLIO instance,
    or an empty string if the record is suppressed from discovery or lacks an ID.
    """
    if not item or not isinstance(item, dict):
        return ""
    if is_instance_suppressed(item):
        return ""
    base = (locate_base_url or DEFAULT_LOCATE_BASE_URL).strip().rstrip("/")
    inst_id = clean_text(item.get("id"))
    if inst_id:
        return f"{base}/instances/{inst_id}"
    locate_url = clean_text(item.get("locate_url"))
    if locate_url.startswith("http"):
        return locate_url
    return ""


def generate_ris(instances_with_details, locate_base_url=DEFAULT_LOCATE_BASE_URL):
    """
    Converts a list of parsed instance dictionaries into RIS format compatible with Zotero.
    Guaranteed defensive against None values and normalized for diacritics.
    Includes public KU Locate UR tag for non-suppressed instances and omits it if suppressed.
    """
    lines = []
    
    for item in (instances_with_details or []):
        if not item or not isinstance(item, dict):
            continue
            
        lines.append("TY  - BOOK")
        
        # Title
        title = clean_text(item.get("title"))
        if title:
            lines.append(f"TI  - {title}")
            
        # Authors
        authors = item.get("authors") or []
        for author in authors:
            c_auth = clean_text(author)
            if c_auth:
                lines.append(f"AU  - {c_auth}")
            
        # Publication Year
        year = clean_text(item.get("year"))
        if year:
            lines.append(f"PY  - {year}")
            
        # Publisher
        pub = clean_text(item.get("publisher"))
        if pub:
            lines.append(f"PB  - {pub}")

        # Place of Publication (CY) & MARC 008 Country Code (N1)
        place = clean_text(item.get("place") or item.get("publication_place"))
        if place:
            lines.append(f"CY  - {place}")
        cc_val = clean_text(item.get("country_code"))
        if cc_val:
            lines.append(f"N1  - MARC 008 Country Code: {cc_val}")
            
        # Call number
        cn = clean_text(item.get("call_number"))
        if cn:
            lines.append(f"CN  - {cn}")
            
        # Subjects as Keywords (KW)
        subjects = item.get("subjects") or []
        for subj in subjects:
            if isinstance(subj, dict):
                val = subj.get("value")
            else:
                val = str(subj)
            c_subj = clean_text(val)
            if c_subj:
                lines.append(f"KW  - {c_subj}")
                
        # Languages
        languages = item.get("languages") or []
        for lang in languages:
            c_lang = clean_text(lang)
            if c_lang:
                lines.append(f"LA  - {c_lang}")
            
        # Persistent Public KU Locate URL (omitted if suppressed from discovery)
        locate_url = get_instance_locate_url(item, locate_base_url=locate_base_url)
        if locate_url:
            lines.append(f"UR  - {locate_url}")
            
        # Identifiers (ISBN, OCLC, LCCN)
        oclc_val = clean_text(item.get("oclc_number"))
        if oclc_val:
            for num in oclc_val.split(";"):
                c_num = num.strip()
                if c_num:
                    lines.append(f"M3  - OCLC:{c_num}")

        lccn_val = clean_text(item.get("lccn"))
        if lccn_val:
            for l in lccn_val.split(";"):
                c_l = l.strip()
                if c_l:
                    lines.append(f"C1  - LCCN:{c_l}")

        identifiers = item.get("identifiers") or []
        for ident in identifiers:
            if isinstance(ident, dict):
                val = ident.get("value", "")
            else:
                val = str(ident)
            c_ident = clean_text(val)
            if ("(OCoLC)" in c_ident or "ocm" in c_ident) and not oclc_val:
                lines.append(f"M3  - OCLC:{c_ident}")
            elif len(c_ident.replace("-", "")) in (10, 13):
                lines.append(f"SN  - {c_ident}")

        # Accession / HRID
        hrid = clean_text(item.get("hrid"))
        if hrid:
            lines.append(f"AN  - HRID:{hrid}")
            
        lines.append("ER  - \n")
        
    return "\n".join(lines)


def generate_csv(instances_with_details, locate_base_url=DEFAULT_LOCATE_BASE_URL):
    """
    Generates CSV string of the records for spreadsheet review.
    All text fields are normalized to NFC Unicode.
    Includes 'KU Locate Link' (blank if suppressed from discovery).
    """
    output = io.StringIO()
    fieldnames = [
        "Title", "Call Number", "Subjects", "Primary Author", "Publication Year", 
        "Physical Volumes (Items)", "Volume Details",
        "Shelving Location Status", "Specific Locations", "Watson / Branch Volumes", "Annex Volumes",
        "Publisher", "Publication Place", "Country Code (008)", 
        "OCLC Number", "LCCN", "Languages", "Translation Details", "All Authors", "HRID", "Locate Catalog Link", "KU Locate Link"
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    
    for item in (instances_with_details or []):
        if not item or not isinstance(item, dict):
            continue
            
        # Format subjects comprehensively
        subjs = []
        raw_subjs = item.get("subjects") or item.get("subjectHeadings") or (item.get("raw") or {}).get("subjects") or []
        for s in raw_subjs:
            if isinstance(s, dict):
                val = s.get("value") or s.get("name") or s.get("subject") or ""
            else:
                val = str(s)
            c_subj = clean_text(val)
            if c_subj and c_subj not in subjs:
                subjs.append(c_subj)
        subjs_str = " ; ".join(subjs)
        
        langs_str = ", ".join(clean_text(l) for l in (item.get("languages") or []))
        authors_str = " ; ".join(clean_text(a) for a in (item.get("authors") or []))
        
        locate_url = get_instance_locate_url(item, locate_base_url=locate_base_url)
            
        # Excel Clickable Formula (blank if suppressed)
        excel_link_formula = f'=HYPERLINK("{locate_url}", "View in Locate")' if locate_url else ""
        
        writer.writerow({
            "Title": clean_text(item.get("title")),
            "Call Number": clean_text(item.get("call_number")),
            "Subjects": subjs_str,
            "Primary Author": clean_text(item.get("primary_author")),
            "Publication Year": clean_text(item.get("year")),
            "Physical Volumes (Items)": item.get("item_count", 0),
            "Volume Details": clean_text(item.get("volume_details")),
            "Shelving Location Status": clean_text(item.get("location_label") or item.get("location_status")),
            "Specific Locations": clean_text(item.get("locations_str")),
            "Watson / Branch Volumes": item.get("branch_item_count", 0),
            "Annex Volumes": item.get("annex_item_count", 0),
            "Publisher": clean_text(item.get("publisher")),
            "Publication Place": clean_text(item.get("place") or item.get("publication_place")),
            "Country Code (008)": clean_text(item.get("country_code")),
            "OCLC Number": clean_text(item.get("oclc_number")),
            "LCCN": clean_text(item.get("lccn")),
            "Languages": langs_str,
            "Translation Details": f"Translated into English (orig: {item.get('original_language', '').lower()})" if item.get("is_translation") else "",
            "All Authors": authors_str,
            "HRID": clean_text(item.get("hrid")),
            "Locate Catalog Link": excel_link_formula,
            "KU Locate Link": locate_url
        })
        
    return output.getvalue()


def generate_disciplinary_csv(classified_instances, locate_base_url=DEFAULT_LOCATE_BASE_URL):
    """
    Generates CSV string with high-level disciplinary classification columns,
    including Imprint Era, Language Profile, and OCLC/LCCN identifiers for consortial overlap.
    All text fields are normalized to NFC Unicode.
    """
    output = io.StringIO()
    fieldnames = [
        "Super-Division", "Academic Discipline", "Literary & Linguistic Function", "Title", "Call Number", "Subjects",
        "Primary Author", "Publication Year", "Imprint Era", "Language Profile", "Shelving Location Status", "Specific Locations",
        "Classification Basis", "Consortial Status (BTAA)", "KU Unique", "BTAA Holding Symbols",
        "OCLC Number", "LCCN", "Publisher", "Publication Place", "Country Code (008)", "Languages", "Translation Details",
        "HRID", "Locate Catalog Link", "KU Locate Link"
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    
    for item in (classified_instances or []):
        if not item or not isinstance(item, dict):
            continue
            
        subjs = []
        raw_subjs = item.get("subjects") or item.get("subjectHeadings") or (item.get("raw") or {}).get("subjects") or []
        for s in raw_subjs:
            val = (s.get("value") or s.get("name") or s.get("subject") or "") if isinstance(s, dict) else str(s)
            c_subj = clean_text(val)
            if c_subj and c_subj not in subjs:
                subjs.append(c_subj)
        subjs_str = " ; ".join(subjs)
        
        langs_str = ", ".join(clean_text(l) for l in (item.get("languages") or []))
        locate_url = get_instance_locate_url(item, locate_base_url=locate_base_url)
        excel_link_formula = f'=HYPERLINK("{locate_url}", "View in Locate")' if locate_url else ""
        
        writer.writerow({
            "Super-Division": clean_text(item.get("super_division", "Unclassified")),
            "Academic Discipline": clean_text(item.get("discipline", "General Collections")),
            "Literary & Linguistic Function": clean_text(item.get("literary_function", "Non-Literary / Other")),
            "Classification Basis": clean_text(item.get("classified_by", "")),
            "Shelving Location Status": clean_text(item.get("location_label") or item.get("location_status")),
            "Specific Locations": clean_text(item.get("locations_str")),
            "Imprint Era": clean_text(item.get("imprint_era", "Unknown")),
            "Language Profile": clean_text(item.get("language_category", "")),
            "Consortial Status (BTAA)": clean_text(item.get("consortial_status", "")),
            "KU Unique": clean_text(item.get("is_ku_unique", "")),
            "BTAA Holding Symbols": clean_text(item.get("btaa_symbols", "")),
            "OCLC Number": clean_text(item.get("oclc_number")),
            "LCCN": clean_text(item.get("lccn")),
            "Call Number": clean_text(item.get("call_number")),
            "Title": clean_text(item.get("title")),
            "Primary Author": clean_text(item.get("primary_author")),
            "Publication Year": clean_text(item.get("year") or item.get("publication_year")),
            "Publisher": clean_text(item.get("publisher")),
            "Publication Place": clean_text(item.get("place") or item.get("publication_place")),
            "Country Code (008)": clean_text(item.get("country_code")),
            "Languages": langs_str,
            "Translation Details": f"Translated into English (orig: {item.get('original_language', '').lower()})" if item.get("is_translation") else "",
            "Subjects": subjs_str,
            "HRID": clean_text(item.get("hrid")),
            "Locate Catalog Link": excel_link_formula,
            "KU Locate Link": locate_url
        })
        
    return output.getvalue()


def generate_locate_xlsx(
    instances_with_details,
    locate_base_url=DEFAULT_LOCATE_BASE_URL,
    search_locate_url="",
    criteria_summary="",
    locate_note="",
):
    """
    Generates a formatted Excel (.xlsx) workbook containing clickable KU Locate
    permalinks alongside patron/librarian-friendly bibliographic columns.
    Omits and flags URLs for any suppressed record (discoverySuppress == True).
    When search_locate_url is provided (Locate-compatible query), adds a clickable
    'View full search in KU Locate' link in the sheet header.
    Returns raw .xlsx bytes.
    """
    import openpyxl
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "KU Locate Links"

    records = [i for i in (instances_with_details or []) if isinstance(i, dict)]
    suppressed_count = sum(1 for i in records if is_instance_suppressed(i))
    public_count = len(records) - suppressed_count

    # Palette & Styles (KU Blue theme)
    ku_blue = "0051BA"
    header_fill = PatternFill(start_color=ku_blue, end_color=ku_blue, fill_type="solid")
    banner_fill = PatternFill(start_color="EFF6FF", end_color="EFF6FF", fill_type="solid")
    zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    suppressed_fill = PatternFill(start_color="FEF2F2", end_color="FEF2F2", fill_type="solid")

    title_font = Font(name="Calibri", size=14, bold=True, color=ku_blue)
    meta_label_font = Font(name="Calibri", size=10, bold=True, color="334155")
    meta_val_font = Font(name="Calibri", size=10, color="1E293B")
    meta_muted_font = Font(name="Calibri", size=10, italic=True, color="64748B")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    cell_font = Font(name="Calibri", size=10, color="0F172A")
    link_font = Font(name="Calibri", size=10, color="0051BA", underline="single", bold=True)
    url_font = Font(name="Calibri", size=9.5, color="0369A1", underline="single")
    suppressed_font = Font(name="Calibri", size=10, italic=True, color="B91C1C")

    thin_side = Side(style="thin", color="CBD5E1")
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    headers = [
        "#",
        "KU Locate Link",
        "KU Locate URL",
        "Title",
        "Author / Contributor",
        "Year",
        "Languages",
        "Call Number",
        "Shelving Location",
        "Specific Locations",
        "Volumes",
        "Publisher",
        "Publication Place",
        "Country (008)",
        "OCLC Number",
        "HRID",
        "Discovery Status",
    ]
    num_cols = len(headers)
    last_col_letter = get_column_letter(num_cols)

    # Row 1: Title Banner
    ws.merge_cells(f"A1:{last_col_letter}1")
    ws["A1"] = "University of Kansas Libraries — KU Locate Catalog Links"
    ws["A1"].font = title_font
    ws["A1"].fill = banner_fill
    ws["A1"].alignment = Alignment(vertical="center", horizontal="left", indent=1)
    ws.row_dimensions[1].height = 26

    # Row 2: Search Summary & Export Metadata
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    crit_text = clean_excel_text(criteria_summary) or "Harvested ICAT Records"
    count_summary = f"{len(records):,} records ({public_count:,} public"
    if suppressed_count:
        count_summary += f", {suppressed_count:,} suppressed — links omitted"
    count_summary += f") • Exported {now_str}"

    ws["A2"] = "Criteria:"
    ws["A2"].font = meta_label_font
    ws["A2"].alignment = Alignment(vertical="center", horizontal="right")
    ws.merge_cells(f"B2:{last_col_letter}2")
    ws["B2"] = f"{crit_text}  |  {count_summary}"
    ws["B2"].font = meta_val_font
    ws["B2"].alignment = Alignment(vertical="center", horizontal="left")
    ws.row_dimensions[2].height = 20

    # Row 3: Top-level "View full search in KU Locate" link (only when strictly Locate-compatible)
    ws["A3"] = "Full Search:"
    ws["A3"].font = meta_label_font
    ws["A3"].alignment = Alignment(vertical="center", horizontal="right")
    ws.merge_cells(f"B3:{last_col_letter}3")
    clean_search_url = clean_excel_text(search_locate_url)
    if clean_search_url and clean_search_url.startswith("http"):
        ws["B3"] = "View full search in KU Locate"
        ws["B3"].hyperlink = clean_search_url
        ws["B3"].font = link_font
        ws["B3"].alignment = Alignment(vertical="center", horizontal="left")
    else:
        note_msg = clean_excel_text(locate_note) or "Individual record links listed below (search criteria not directly reproducible as a single KU Locate URL)"
        ws["B3"] = note_msg
        ws["B3"].font = meta_muted_font
        ws["B3"].alignment = Alignment(vertical="center", horizontal="left")
    ws.row_dimensions[3].height = 20

    # Row 4: Blank spacer
    ws.row_dimensions[4].height = 8

    # Row 5: Table Headers
    header_row = 5
    for col_idx, col_title in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=col_title)
        cell.font = header_font
        cell.fill = header_fill
        cell.border = cell_border
        cell.alignment = Alignment(vertical="center", horizontal="center" if col_idx in (1, 6, 11, 14, 17) else "left", wrap_text=True)
    ws.row_dimensions[header_row].height = 24

    # Data Rows
    for idx, item in enumerate(records, start=1):
        row_num = header_row + idx
        suppressed = is_instance_suppressed(item)
        locate_url = get_instance_locate_url(item, locate_base_url=locate_base_url)

        authors_list = [clean_excel_text(a) for a in (item.get("authors") or []) if clean_excel_text(a)]
        author_display = "; ".join(authors_list) if authors_list else clean_excel_text(item.get("primary_author"))
        if author_display.lower() == "unknown author":
            author_display = ""

        langs_display = ", ".join(clean_excel_text(l) for l in (item.get("languages") or []) if clean_excel_text(l))
        loc_label = clean_excel_text(item.get("location_label") or item.get("location_status") or "")
        # Strip decorative leading emojis for cleaner patron spreadsheet display
        loc_label_clean = re.sub(r"^[^\w(]+", "", loc_label).strip() if loc_label and loc_label != "—" else loc_label
        specific_locs = clean_excel_text(item.get("locations_str") or "")
        if specific_locs == "—":
            specific_locs = ""

        row_values = [
            idx,
            "View in KU Locate" if locate_url else ("Suppressed (No Public Link)" if suppressed else ""),
            locate_url if locate_url else "",
            clean_excel_text(item.get("title")),
            author_display,
            clean_excel_text(item.get("year") or item.get("publication_year")),
            langs_display,
            clean_excel_text(item.get("call_number")),
            loc_label_clean,
            specific_locs,
            item.get("item_count", 0) if item.get("item_count") is not None else 0,
            clean_excel_text(item.get("publisher")),
            clean_excel_text(item.get("place") or item.get("publication_place")),
            clean_excel_text(item.get("country_code")),
            clean_excel_text(item.get("oclc_number")),
            clean_excel_text(item.get("hrid")),
            "Suppressed (Staff Only)" if suppressed else "Public",
        ]

        row_fill = suppressed_fill if suppressed else (zebra_fill if idx % 2 == 0 else None)

        for col_idx, val in enumerate(row_values, start=1):
            c = ws.cell(row=row_num, column=col_idx, value=val)
            c.border = cell_border
            if row_fill:
                c.fill = row_fill

            if col_idx == 2:
                if locate_url:
                    c.hyperlink = locate_url
                    c.font = link_font
                elif suppressed:
                    c.font = suppressed_font
                else:
                    c.font = cell_font
                c.alignment = Alignment(vertical="top", horizontal="left")
            elif col_idx == 3:
                if locate_url:
                    c.hyperlink = locate_url
                    c.font = url_font
                else:
                    c.font = suppressed_font if suppressed else cell_font
                c.alignment = Alignment(vertical="top", horizontal="left")
            elif col_idx == 17 and suppressed:
                c.font = suppressed_font
                c.alignment = Alignment(vertical="top", horizontal="center")
            elif col_idx in (1, 6, 11, 14, 17):
                c.font = cell_font
                c.alignment = Alignment(vertical="top", horizontal="center")
            elif col_idx in (4, 5, 10, 12):
                c.font = cell_font
                c.alignment = Alignment(vertical="top", horizontal="left", wrap_text=True)
            else:
                c.font = cell_font
                c.alignment = Alignment(vertical="top", horizontal="left")

    # Freeze header row & add auto-filter
    ws.freeze_panes = f"A{header_row + 1}"
    last_data_row = max(header_row, header_row + len(records))
    ws.auto_filter.ref = f"A{header_row}:{last_col_letter}{last_data_row}"

    # Sensible column widths
    col_widths = {
        1: 6,    # #
        2: 24,   # KU Locate Link
        3: 54,   # KU Locate URL
        4: 46,   # Title
        5: 30,   # Author / Contributor
        6: 9,    # Year
        7: 14,   # Languages
        8: 22,   # Call Number
        9: 24,   # Shelving Location
        10: 28,  # Specific Locations
        11: 10,  # Volumes
        12: 24,  # Publisher
        13: 20,  # Publication Place
        14: 13,  # Country (008)
        15: 16,  # OCLC Number
        16: 15,  # HRID
        17: 20,  # Discovery Status
    }
    for col_idx, width in col_widths.items():
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()



def generate_count_csv(count_records):
    """
    Generates a CSV report summarizing collection assessment count queries.
    """
    output = io.StringIO()
    fieldnames = [
        "Query #", "Date/Time", "Criteria Summary", "Total Matching Titles (Bibliographic Units)",
        "Subject", "Subdivision", "Language", "Author", "Date Range",
        "Call Number", "MARC Country (008)", "Publication Place", "Format", "Geographic Area (043)",
        "Exclude Suppressed", "FOLIO CQL Query"
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()

    for idx, row in enumerate(count_records or [], start=1):
        writer.writerow({
            "Query #": idx,
            "Date/Time": clean_text(row.get("timestamp")),
            "Criteria Summary": clean_text(row.get("summary")),
            "Total Matching Titles (Bibliographic Units)": clean_text(row.get("totalRecords")),
            "Subject": clean_text(row.get("subject")),
            "Subdivision": clean_text(row.get("subdivision")),
            "Language": clean_text(row.get("language")),
            "Author": clean_text(row.get("author")),
            "Date Range": clean_text(row.get("date_range")),
            "Call Number": clean_text(row.get("call_number")),
            "MARC Country (008)": clean_text(row.get("country")),
            "Publication Place": clean_text(row.get("place")),
            "Format": clean_text(row.get("format_type")),
            "Geographic Area (043)": clean_text(row.get("geo_code")),
            "Exclude Suppressed": clean_text(row.get("suppress_discovery")),
            "FOLIO CQL Query": clean_text(row.get("cql"))
        })

    return output.getvalue()
