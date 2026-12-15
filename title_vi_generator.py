"""
title_vi_generator.py - U.S. Department of Education Title VI Narrative & Table Generator

Synthesizes collection assessment metrics (Language Profiles, Historical Eras,
Disciplinary Conspectus, and Consortial WorldCat Benchmarks) into standard
grant narrative templates and submission tables for:
- Title VI National Resource Center (NRC) Section C: Library Collections
- Foreign Language and Area Studies (FLAS) Fellowship Applications
"""

import datetime

def generate_title_vi_narrative(
    analysis_data: dict,
    consortial_data: dict = None,
    center_name: str = "Center for Russian, East European & Eurasian Studies (CREES)",
    area_focus: str = "Slavic, East European & Eurasian Studies",
    grant_cycle: str = "2026–2030 Quadrennial Review"
) -> dict:
    """
    Generates drafted grant prose paragraphs and structured tables ready for submission.
    """
    total_records = analysis_data.get("total_records", 0)
    rd = analysis_data.get("research_depth", {})
    eras = analysis_data.get("imprint_eras", [])
    lit = analysis_data.get("literary_profile", {})
    super_divs = analysis_data.get("super_divisions", {})
    disciplines = analysis_data.get("disciplines", [])

    # Vernacular & English metrics
    vern = rd.get("vernacular", {})
    eng = rd.get("english", {})
    multi = rd.get("multilingual", {})
    vern_pct = vern.get("percentage", 0.0)
    vern_cnt = vern.get("count", 0)
    eng_pct = eng.get("percentage", 0.0)
    eng_cnt = eng.get("count", 0)
    multi_cnt = multi.get("count", 0)
    tier_label = rd.get("tier_label", "Tier 1: Deep Primary Vernacular")

    # Consortial metrics
    c_metrics = consortial_data.get("metrics", {}) if consortial_data else {}
    c_name = consortial_data.get("consortium_name") or "Big Ten Academic Alliance (BTAA)"
    c_short = consortial_data.get("consortium_short_name") or "BTAA"
    c_bench_label = consortial_data.get("benchmark_label") or f"{c_name} Benchmark"
    unique_ku = c_metrics.get("unique_ku", {}).get("count", 0)
    unique_pct = c_metrics.get("unique_ku", {}).get("percentage", 0.0)
    rare_consortial = c_metrics.get("rare_consortial", {}).get("count") or c_metrics.get("rare_btaa", {}).get("count", 0)
    rare_pct = c_metrics.get("rare_consortial", {}).get("percentage") or c_metrics.get("rare_btaa", {}).get("percentage", 0.0)
    shared_core = c_metrics.get("shared_core", {}).get("count", 0)

    # Historical era highlights
    era_map = {e.get("era"): e for e in eras}
    pre1900_cnt = era_map.get("Pre-1900", {}).get("count", 0)
    pre1900_pct = era_map.get("Pre-1900", {}).get("percentage", 0.0)
    postwar_cnt = era_map.get("1946–1989", {}).get("count", 0)
    postwar_pct = era_map.get("1946–1989", {}).get("percentage", 0.0)
    contemp_cnt = era_map.get("2011–Present", {}).get("count", 0)
    contemp_pct = era_map.get("2011–Present", {}).get("percentage", 0.0)

    # Belles-lettres & linguistics
    belles_cnt = lit.get("belles_lettres", {}).get("count", 0)
    belles_pct = lit.get("belles_lettres", {}).get("percentage", 0.0)
    crit_cnt = lit.get("criticism", {}).get("count", 0)
    ling_cnt = lit.get("linguistics", {}).get("count", 0)

    # -----------------------------------------------------------------------
    # Synthesize Professional Executive Grant Prose
    # -----------------------------------------------------------------------
    if eng_cnt > 0:
        eng_prose = (
            f"This robust vernacular foundation is complemented by {eng_cnt:,} English-language "
            f"critical monographs and reference works ({eng_pct}%), providing balanced support for undergraduate "
            f"curricula while sustaining specialized faculty scholarship."
        )
    elif multi_cnt > 0:
        eng_prose = (
            f"This primary vernacular foundation is complemented by {multi_cnt:,} multilingual and parallel-text "
            f"works ({multi.get('percentage', 0.0)}%), providing rich bilingual research and instructional utility "
            f"across regional languages."
        )
    else:
        eng_prose = (
            f"This focused vernacular collecting profile reflects KU's strategic commitment to acquiring rare, "
            f"on-the-ground regional publications and indigenous language resources for doctoral scholarship."
        )

    p1 = (
        f"The University of Kansas (KU) Libraries maintain an internationally recognized research "
        f"collection in support of the {center_name}. As demonstrated in Table 1, the evaluated holdings "
        f"encompass {total_records:,} cataloged bibliographic titles. Most significantly, "
        f"{vern_cnt:,} titles ({vern_pct}%) constitute primary vernacular sources published in regional languages, "
        f"surpassing the Department of Education's benchmark for advanced doctoral-level research capacity "
        f"({tier_label}). {eng_prose}"
    )

    p2 = (
        f"A chronological conspectus of imprint dates (Table 2) demonstrates both exceptional historical "
        f"continuity and aggressive contemporary collection maintenance. Retrospective depth is anchored by "
        f"{pre1900_cnt:,} antiquarian and pre-modern imprints ({pre1900_pct}%) and {postwar_cnt:,} mid-century "
        f"and Cold War publications ({postwar_pct}%), preserving rare regional documents, dissident imprints, "
        f"and state publishing output. Simultaneously, contemporary acquisitions remain vigorous, with {contemp_cnt:,} "
        f"titles ({contemp_pct}%) published since 2011, ensuring immediate student access to active scholarly discourse."
    )

    if lit.get("total_literary", 0) > 0:
        p3 = (
            f"Within language and philological studies, the collection balances primary textual expression with analytical "
            f"scholarship. Primary creative literature (belles-lettres, poetry, drama, and prose) represents {belles_cnt:,} "
            f"titles ({belles_pct}% of philological holdings), supported by {crit_cnt:,} works of literary history and "
            f"critical interpretation and {ling_cnt:,} specialized linguistic treatises, grammars, and regional dialect lexicons."
        )
    else:
        p3 = (
            f"Across academic divisions, collections are anchored in the Humanities ({super_divs.get('Humanities', {}).get('count', 0):,} titles, "
            f"{super_divs.get('Humanities', {}).get('percentage', 0.0)}%) and Social Sciences ({super_divs.get('Social Sciences', {}).get('count', 0):,} titles, "
            f"{super_divs.get('Social Sciences', {}).get('percentage', 0.0)}%), providing comprehensive interdisciplinary support for regional area studies."
        )

    if consortial_data:
        p4 = (
            f"Consortial analysis cross-referenced against peer institutions in the {c_name} "
            f"(Table 4) affirms KU's role as a vital regional and national repository. Of the evaluated corpus, "
            f"{unique_ku:,} titles ({unique_pct}%) are held uniquely by KU within this cohort, with an additional "
            f"{rare_consortial:,} titles ({rare_pct}%) held by fewer than three peer institutions nationwide. By supplying "
            f"these distinctive materials through reciprocal consortial lending and resource-sharing networks, "
            f"KU serves as an indispensable research node for scholars across North America."
        )
    else:
        p4 = (
            f"Through reciprocal lending agreements and consortial resource sharing with the {c_name} "
            f"and regional research partners, KU ensures that these deep bibliographic resources are actively accessible "
            f"to scholars, graduate fellows, and instructional faculty nationwide."
        )

    # -----------------------------------------------------------------------
    # Physical Browseability & Access Profile
    # -----------------------------------------------------------------------
    loc_sum = analysis_data.get("locations_summary") or analysis_data.get("location_summary") or {}
    branch_titles = loc_sum.get("branch_titles", 0)
    annex_titles = loc_sum.get("annex_titles", 0)
    branch_pct = loc_sum.get("branch_percentage", 0.0)
    annex_pct = loc_sum.get("annex_percentage", 0.0)

    p_access = ""
    if branch_titles > 0 or annex_titles > 0:
        p_access = (
            f"Physical collection access is strategically managed across campus facilities to balance direct user "
            f"engagement with long-term material preservation. As documented in Table 5, {branch_titles:,} titles ({branch_pct}%) "
            f"are maintained on the open, browsable shelves of Watson Library and disciplinary branch libraries, "
            f"providing faculty and students immediate discovery. The remaining {annex_titles:,} titles ({annex_pct}%) "
            f"are safeguarded in the climate-controlled high-density Library Annex, supported by rapid 24-hour retrieval "
            f"and digital chapter delivery services."
        )

    paragraphs_list = [p1, p2, p3]
    if p_access:
        paragraphs_list.append(p_access)
    paragraphs_list.append(p4)

    full_narrative = "\n\n".join(paragraphs_list)

    # -----------------------------------------------------------------------
    # Table 1: Language Profile & Research Depth
    # -----------------------------------------------------------------------
    table1_rows = [
        ["Primary Vernacular Sources", f"{vern_cnt:,}", f"{vern_pct}%", "Doctoral research capacity; primary source analysis"]
    ]
    if eng_cnt > 0:
        table1_rows.append(
            ["English Secondary Literature", f"{eng_cnt:,}", f"{eng_pct}%", "Undergraduate curriculum; critical monographs & translations"]
        )
    if multi_cnt > 0:
        table1_rows.append(
            ["Multilingual / Dual Language", f"{multi_cnt:,}", f"{multi.get('percentage', 0.0)}%", "Parallel texts, bilingual editions, lexicons"]
        )
    table1_rows.append(
        ["Total Bibliographic Collection", f"{total_records:,}", "100.0%", f"{tier_label}"]
    )

    table1 = {
        "title": "Table 1: Language Profile & Research Depth (Title VI NRC Metric)",
        "headers": ["Collection Category", "Cataloged Titles", "% of Collection", "Research & Instructional Utility"],
        "rows": table1_rows
    }

    # -----------------------------------------------------------------------
    # Table 2: Chronological Imprint Distribution
    # -----------------------------------------------------------------------
    table2_rows = []
    for e in eras:
        table2_rows.append([
            e.get("era", ""),
            e.get("description", ""),
            f"{e.get('count', 0):,}",
            f"{e.get('percentage', 0.0)}%"
        ])
    table2 = {
        "title": "Table 2: Historical Chronology & Imprint Depth",
        "headers": ["Chronological Era", "Historical Context", "Cataloged Titles", "% of Total"],
        "rows": table2_rows
    }

    # -----------------------------------------------------------------------
    # Table 3: Disciplinary Holdings Conspectus
    # -----------------------------------------------------------------------
    table3_rows = []
    for d in disciplines[:8]:
        table3_rows.append([
            d.get("discipline", ""),
            f"{d.get('count', 0):,}",
            f"{d.get('percentage', 0.0)}%"
        ])
    table3 = {
        "title": "Table 3: Academic Disciplinary Distribution (Conspectus)",
        "headers": ["Academic Discipline", "Cataloged Titles", "% of Collection"],
        "rows": table3_rows
    }

    # -----------------------------------------------------------------------
    # Table 4: Consortial Distinctiveness (Peer Overlap)
    # -----------------------------------------------------------------------
    table4_rows = [
        [f"Unique to KU (No {c_short} Peer Holdings)", f"{unique_ku:,}", f"{unique_pct}%", "High National Distinctiveness (Unique to KU)"],
        [f"Scarcely Held (< 3 {c_short} Peer Holdings)", f"{rare_consortial:,}", f"{rare_pct}%", "Specialized Research Holdings"],
        ["Shared Consortial Core (3+ Peer Holdings)", f"{shared_core:,}", f"{shared_core_pct if (shared_core_pct := c_metrics.get('shared_core', {}).get('percentage', 0.0)) else '0.0'}%", "Consortial Core Literature"],
        ["Total Consortially Evaluated", f"{total_records:,}", "100.0%", c_bench_label]
    ]
    table4 = {
        "title": f"Table 4: Regional Consortial Distinctiveness & National Research Impact ({c_short})",
        "headers": ["Holding Rarity Tier", "Cataloged Titles", "% of Corpus", "Consortial Significance"],
        "rows": table4_rows
    }

    tables_dict = {
        "table1": table1,
        "table2": table2,
        "table3": table3,
        "table4": table4
    }

    if branch_titles > 0 or annex_titles > 0:
        table5_rows = [
            ["Watson & Branch Libraries (Open Stacks)", f"{branch_titles:,}", f"{branch_pct}%", "Immediate browsing, active undergraduate & doctoral discovery"],
            ["Library Annex (Off-Site High-Density)", f"{annex_titles:,}", f"{annex_pct}%", "Archival climate preservation; 24-hr on-demand delivery"],
            ["Total Evaluated Corpus", f"{(branch_titles + annex_titles):,}", "100.0%", "Balanced campus accessibility and long-term research stewardship"]
        ]
        table5 = {
            "title": "Table 5: Physical Shelving Distribution & Collection Browseability",
            "headers": ["Shelving Location", "Cataloged Titles", "% of Holdings", "Access & Preservation Profile"],
            "rows": table5_rows
        }
        tables_dict["table5"] = table5

    return {
        "center_name": center_name,
        "area_focus": area_focus,
        "grant_cycle": grant_cycle,
        "generated_at": datetime.datetime.now().strftime("%B %d, %Y"),
        "full_narrative": full_narrative,
        "paragraphs": paragraphs_list,
        "tables": tables_dict
    }

def generate_title_vi_word_doc(report_data: dict) -> str:
    """
    Renders a formatted Word-compatible document (.doc HTML MIME format)
    complete with tables, headings, and styling that opens cleanly in MS Word.
    """
    center = report_data.get("center_name", "Center for Area Studies")
    focus = report_data.get("area_focus", "Area Studies Collection")
    cycle = report_data.get("grant_cycle", "2026–2030")
    dt = report_data.get("generated_at", "")

    paras_html = "".join(f"<p style='text-indent: 0.5in; line-height: 1.5; margin-bottom: 12pt; font-size: 11pt; font-family: Calibri, sans-serif;'>{p}</p>" for p in report_data.get("paragraphs", []))

    def render_html_table(t):
        if not t:
            return ""
        hdr = "".join(f"<th style='background-color: #0369a1; color: white; padding: 6pt; border: 1px solid #cbd5e1; font-size: 10pt; text-align: left;'>{h}</th>" for h in t.get("headers", []))
        rows_str = ""
        for r in t.get("rows", []):
            cells = "".join(f"<td style='padding: 5pt; border: 1px solid #cbd5e1; font-size: 9.5pt;'>{c}</td>" for c in r)
            rows_str += f"<tr>{cells}</tr>"
        return f"""
        <div style='margin-top: 14pt; margin-bottom: 18pt;'>
            <h4 style='font-family: Calibri, sans-serif; font-size: 11pt; font-weight: bold; color: #0f172a; margin-bottom: 4pt;'>{t.get("title", "")}</h4>
            <table style='width: 100%; border-collapse: collapse; font-family: Calibri, sans-serif;'>
                <thead><tr>{hdr}</tr></thead>
                <tbody>{rows_str}</tbody>
            </table>
        </div>
        """

    t1_html = render_html_table(report_data.get("tables", {}).get("table1"))
    t2_html = render_html_table(report_data.get("tables", {}).get("table2"))
    t3_html = render_html_table(report_data.get("tables", {}).get("table3"))
    t4_html = render_html_table(report_data.get("tables", {}).get("table4"))
    t5_html = render_html_table(report_data.get("tables", {}).get("table5"))

    doc_html = f"""<!DOCTYPE html>
<html xmlns:o='urn:schemas-microsoft-com:office:office' xmlns:w='urn:schemas-microsoft-com:office:word' xmlns='http://www.w3.org/TR/REC-html40'>
<head>
    <meta charset="utf-8">
    <title>Title VI Library Collections Narrative</title>
    <!--[if gte mso 9]>
    <xml>
        <w:WordDocument>
            <w:View>Print</w:View>
            <w:Zoom>100</w:Zoom>
            <w:DoNotOptimizeForBrowser/>
        </w:WordDocument>
    </xml>
    <![endif]-->
    <style>
        body {{
            font-family: Calibri, Arial, sans-serif;
            color: #1e293b;
            margin: 1in;
        }}
        h1 {{
            font-size: 16pt;
            color: #0369a1;
            margin-bottom: 2pt;
        }}
        .meta-bar {{
            font-size: 10pt;
            color: #64748b;
            border-bottom: 2px solid #0284c7;
            padding-bottom: 6pt;
            margin-bottom: 16pt;
        }}
    </style>
</head>
<body>
    <h1>U.S. Department of Education Title VI Grant Proposal</h1>
    <h3 style="font-size: 13pt; color: #334155; margin-top: 2pt;">Section C: Quality of Library Collections & National Resource Capacity</h3>
    <div class="meta-bar">
        <strong>Institution:</strong> University of Kansas Libraries &nbsp;|&nbsp;
        <strong>Center:</strong> {center} &nbsp;|&nbsp;
        <strong>Focus:</strong> {focus} &nbsp;|&nbsp;
        <strong>Cycle:</strong> {cycle} &nbsp;|&nbsp;
        <strong>Date:</strong> {dt}
    </div>

    <h3 style="color: #0f172a; font-size: 12pt; border-bottom: 1px solid #cbd5e1; padding-bottom: 4pt;">1. Executive Collection Assessment Narrative</h3>
    {paras_html}

    <h3 style="color: #0f172a; font-size: 12pt; border-bottom: 1px solid #cbd5e1; padding-bottom: 4pt; margin-top: 24pt;">2. Title VI Empirical Submission Tables</h3>
    {t1_html}
    {t2_html}
    {t3_html}
    {t4_html}
    {t5_html}

    <div style="font-size: 9pt; color: #94a3b8; border-top: 1px solid #e2e8f0; padding-top: 8pt; margin-top: 30pt; text-align: center;">
        Generated automatically by FOLIO Collection Harvester &bull; University of Kansas Libraries &bull; Verified Unicode NFC
    </div>
</body>
</html>
"""
    return doc_html
