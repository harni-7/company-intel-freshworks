"""Build the submission package: Word document + ZIP named "<Name> - <Branch>.zip".

    python scripts/make_submission.py --branch BTM \
        --repo https://github.com/<user>/company-intel-freshworks \
        --live https://<user>.github.io/company-intel-freshworks/

Links that are not given stay as clearly marked placeholders. When links are given, they are
also written into README.md and the website (GitHub button), so re-run before the final push.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import zipfile
from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "submission"
NAME = "Harini Dhandapani"
SHORT = "Harini"
SHOTS = ROOT / "docs" / "screenshots"
ACCENT = RGBColor(0x0E, 0x74, 0x90)


# ------------------------------------------------------------------ docx helpers
def shade(cell, hex_fill: str) -> None:
    tc = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), hex_fill)
    tc.append(shd)


def hyperlink(paragraph, url: str, text: str | None = None) -> None:
    part = paragraph.part
    r_id = part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    link = OxmlElement("w:hyperlink"); link.set(qn("r:id"), r_id)
    run = OxmlElement("w:r"); rpr = OxmlElement("w:rPr")
    color = OxmlElement("w:color"); color.set(qn("w:val"), "0563C1"); rpr.append(color)
    u = OxmlElement("w:u"); u.set(qn("w:val"), "single"); rpr.append(u)
    run.append(rpr)
    t = OxmlElement("w:t"); t.text = text or url; run.append(t)
    link.append(run); paragraph._p.append(link)


def table(doc, header: list[str], rows: list[list], widths: list[float] | None = None) -> None:
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]; c.text = ""
        r = c.paragraphs[0].add_run(h); r.bold = True; r.font.size = Pt(9.5); r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        shade(c, "0E7490")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run(str(v)); run.font.size = Pt(9.5)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph()


def bullets(doc, items: list[str]) -> None:
    for it in items:
        p = doc.add_paragraph(style="List Bullet")
        m = re.match(r"\*\*(.+?)\*\*(.*)", it)
        if m:
            p.add_run(m.group(1)).bold = True; p.add_run(m.group(2))
        else:
            p.add_run(it)


def link_line(doc, label: str, url: str | None, placeholder: str) -> None:
    p = doc.add_paragraph()
    p.add_run(f"{label}: ").bold = True
    if url:
        hyperlink(p, url)
    else:
        r = p.add_run(placeholder); r.font.color.rgb = RGBColor(0xC0, 0x39, 0x2B); r.bold = True


# ------------------------------------------------------------------ content
def build_doc(repo: str | None, live: str | None, branch: str) -> Path:
    D = json.loads((ROOT / "data" / "processed" / "freshworks_intel.json").read_text())
    ver = json.loads((ROOT / "data" / "processed" / "ai_verification_report.json").read_text())
    C = D["company"]
    current = [p for p in D["people"] if p["status"].startswith("Current")]
    fin = D["financials"]; f0, f1 = fin[0], fin[-1]
    cagr = ((f1["revenue"] / f0["revenue"]) ** (1 / (f1["fiscal_year"] - f0["fiscal_year"])) - 1) * 100
    execs_known = [p for p in current if p["is_executive"] and p["joined_year"]]
    recent = [p for p in execs_known if p["joined_year"] >= 2024]
    dq = {}
    for q in D["data_quality"]:
        dq[q["issue_type"]] = dq.get(q["issue_type"], 0) + 1

    doc = Document()
    st = doc.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(10.5)
    for s in doc.sections:
        s.left_margin = s.right_margin = Cm(2); s.top_margin = s.bottom_margin = Cm(1.8)

    h = doc.add_heading("Company Intelligence Dashboard & Website", 0)
    h.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p = doc.add_paragraph()
    p.add_run("Stage-X Space · Practical Technical Assessment – Data Analyst · Job Code 12638").bold = True
    table(doc, ["Candidate", "Branch", "Company analysed", "Date"],
          [[NAME, branch, f"{C['legal_name']} (Nasdaq: {C['ticker']})", date.today().strftime("%d %B %Y")]], [4, 3, 6, 3.5])

    doc.add_heading("Submission links", 1)
    link_line(doc, "1. Live website", live, "[LIVE WEBSITE URL — add before sending]")
    link_line(doc, "2. GitHub repository", repo, "[GITHUB REPOSITORY URL — add before sending]")
    p = doc.add_paragraph(); p.add_run("3. Dataset: ").bold = True
    p.add_run("in this ZIP (dataset/ folder: SQLite, Excel, CSV, JSON) and in the repository under data/processed/.")
    p = doc.add_paragraph(); p.add_run("4. Screenshots: ").bold = True
    p.add_run("in this ZIP (screenshots/ folder) and in section 6 below.")

    doc.add_heading("Summary", 1)
    doc.add_paragraph(
        f"I built an automated pipeline that collects public information about {C['name']} from its official website "
        f"and four public APIs (Wikipedia, Wikidata, SEC EDGAR, OpenStreetMap). It uses Claude to extract and categorise "
        f"people, roles and entities from unstructured text, then mechanically verifies every AI-extracted fact against "
        f"its source ({ver['passed']}/{ver['checks']} verified). The data is stored in a SQLite database with "
        f"{len(D) - 3} tables and presented in an interactive, responsive company-intelligence website: leadership hierarchy "
        "with searchable, clickable profiles, a relationship network, an office map, financial trends, a timeline and a "
        "data-quality log. One command (python run_pipeline.py) rebuilds everything in about 90 seconds.")
    bullets(doc, [
        f"**Leadership:** {len(current)} current leaders ({sum(p['is_executive'] for p in current)} executives, "
        f"{sum(p['is_board_member'] for p in current)} board members), {sum(1 for p in current if p['linkedin_url'])} with LinkedIn "
        "links taken from the official bios, plus founders and 4 former / unlisted profiles detected automatically.",
        f"**Network:** {len(D['relationships'])} relationships across {len(D['organisations'])} organisations: "
        f"{sum(1 for o in D['organisations'] if o['org_type'].startswith('Investor'))} investors, "
        f"{sum(1 for o in D['organisations'] if o['org_type'] == 'Acquired company')} acquisitions, comparable companies, "
        "and the former employers / outside boards of every leader.",
        f"**Presence:** {len(D['offices'])} offices in {len({o['country'] for o in D['offices']})} countries, geocoded and mapped.",
        f"**Financials:** FY{f0['fiscal_year']}–FY{f1['fiscal_year']} from SEC 10-K filings; revenue grew from "
        f"${f0['revenue'] / 1e6:,.1f}M to ${f1['revenue'] / 1e6:,.1f}M ({cagr:.1f}% CAGR) and FY{f1['fiscal_year']} was the first "
        f"profitable year (net income ${f1['net_income'] / 1e6:,.1f}M).",
    ])

    doc.add_heading("Key insights from the data", 2)
    shared = sorted([o for o in D["organisations"] if o["linked_people"] >= 2 and o["org_type"] in ("Former employer", "Board affiliation")],
                    key=lambda o: -o["linked_people"])
    bullets(doc, [
        f"**A recently rebuilt executive team:** {len(recent)} of the {len(execs_known)} executives whose bios give a joining year "
        f"joined in 2024 or later, and revenue is currently led by an interim officer (appointed November 2026).",
        f"**Talent network:** {', '.join(f'{o['name']} ({o['linked_people']})' for o in shared[:4])} are the organisations most "
        "often shared by Freshworks leaders. Three board members also sit on CrowdStrike's board.",
        "**Investor on the board:** director Sameer Gandhi is a partner at Accel, one of Freshworks' early investors.",
        f"**Margin expansion:** gross margin rose from {f0['gross_margin_pct']}% to {f1['gross_margin_pct']}% and operating "
        f"margin from {f0['operating_margin_pct']}% to {f1['operating_margin_pct']}% over the period.",
        f"**Source conflicts matter:** {dq.get('Conflict', 0)} conflicts and {dq.get('Stale record', 0)} stale records were found "
        "(for example, Wikipedia still lists the founder as executive chairman and a CRO who is no longer on the official page).",
    ])

    doc.add_heading("3. Structured dataset", 1)
    doc.add_paragraph("Database: freshworks_intel.db (SQLite). The same tables are provided as CSV files, one Excel workbook "
                      "(one sheet per table) and a JSON file. Column definitions: docs/DATA_DICTIONARY.md in the repository.")
    desc = {"company": "Profile, identifiers, KPIs, AI summary", "people": "Leaders, founders and unlisted profiles with designation, role category, function, LinkedIn, summary",
            "person_experience": "Previous employers and outside board seats", "person_education": "Institutions and degrees",
            "offices": "Global offices with address, phone, region, coordinates", "products": "Products with AI business category",
            "financials": "Annual revenue, profit and margins (SEC)", "organisations": "Investors, acquisitions, comparable companies, employers",
            "relationships": "Network edges with evidence source", "timeline": "Dated company events with source",
            "data_quality": "Conflicts, stale records, missing fields, cross-checks", "sources": "Every source and collection method",
            "kpis": "Headline figures from the website", "social_links": "Official social media profiles"}
    table(doc, ["Table", "Rows", "Content"], [[k, len(D[k]) if isinstance(D[k], list) else 1, v] for k, v in desc.items()], [3.5, 1.5, 12])

    doc.add_heading("4. Scraping and automation process", 1)
    bullets(doc, [
        "**Official website (requests + BeautifulSoup):** the leadership, about and contact pages. These are Next.js pages, so "
        "the scraper reads the CMS JSON embedded in the page (__NEXT_DATA__) rather than fragile CSS classes. It joins each "
        "leadership card to its bio pop-up and extracts the name, title, photo, bio and the LinkedIn URL Freshworks publishes.",
        "**Public APIs:** Wikipedia (infobox + article text), Wikidata (structured claims), SEC EDGAR (company profile, filing "
        "history, XBRL financial facts) and OpenStreetMap Nominatim (geocoding the 12 offices).",
        "**Polite and reproducible:** robots.txt checked, per-host rate limiting, retries with backoff, an identifying "
        "User-Agent, every raw response archived (data/raw/) and every request logged (data/raw/sources.jsonl).",
        "**One command:** python run_pipeline.py runs scrape → APIs → clean → AI → verify → build. --offline rebuilds from the "
        "archive without network access.",
        "**No LinkedIn scraping:** LinkedIn's terms forbid it, so profile links come only from Freshworks' own bios.",
    ])
    table(doc, ["Source", "Method", "Data collected"], [[s["name"], s["method"], s["type"]] for s in D["sources"]], [5, 7, 4.5])

    doc.add_heading("5. AI tools and technologies used", 1)
    bullets(doc, [
        "**Claude Opus 5.5 (Anthropic) as the extraction model:** structured outputs with Pydantic schemas for (1) 20 person "
        "profiles: standard designation, C-suite acronym, role category, function, seniority, joining year, previous employers, "
        "education, board seats, summary; (2) entity extraction from the unstructured Wikipedia article: founders, acquisitions, "
        "investors, competitors, dated timeline; (3) company summary and product categorisation.",
        f"**Verification:** every organisation, school, founder, investor, year and number the AI returns must appear in the "
        f"source text it was given, or it is dropped. {ver['passed']}/{ver['checks']} facts passed. A unit test proves invented "
        "facts are rejected.",
        "**Reproducibility:** every AI request and response is cached with its prompt (data/ai_cache/). No API key was available "
        "on my machine, so the cached answers were produced by Claude Opus 5.5 inside Claude Code using exactly the same prompts "
        "and schemas; python run_pipeline.py --live-ai re-runs them against the Claude API.",
        "**AI coding assistant:** I used Claude Code to help write and review the code, as the assessment allows. I designed the "
        "approach, checked the outputs and can explain every step.",
        "**Non-AI processing (pandas):** name normalisation and de-duplication, stale-record and conflict detection, "
        "missing-information report, cross-source checks (SEC revenue vs Wikipedia; SEC address vs contact page).",
    ])
    table(doc, ["Area", "Technology"], [
        ["Programming", "Python 3 (requests, BeautifulSoup, lxml, pandas, pydantic)"],
        ["AI", "Claude Opus 5.5 via the Anthropic Python SDK (structured outputs); Claude Code as coding assistant"],
        ["Database / storage", "SQLite (14 tables, 6 SQL views), CSV, Excel (openpyxl), JSON"],
        ["Visualisation", "Chart.js, vis-network (relationship graph), Leaflet + OpenStreetMap (map); Power BI pack provided"],
        ["Website", "HTML, CSS, JavaScript (responsive single-page app, no framework)"],
        ["Deployment / version control", "GitHub, GitHub Actions, GitHub Pages"],
        ["Testing / screenshots", "Python test for the AI verifier; Playwright + Chrome for screenshots"],
    ], [4.5, 12])

    doc.add_heading("6. Screenshots of the dashboard", 1)
    captions = [("01_home.png", "Home: company profile, quick facts and KPI tiles"),
                ("03_leadership.png", "Leadership hierarchy with search, group and function filters"),
                ("04_profile_modal.png", "Clickable executive profile: LinkedIn, education, board seats, AI summary, data flags"),
                ("06_analytics.png", "Leadership analytics: designation mix, C-suite coverage, joining years, talent network, education, completeness"),
                ("07_network.png", "Company network: investors, acquisitions, people and affiliations (Accel selected)"),
                ("08_locations.png", "Global offices: interactive map, region and country charts"),
                ("09_financials.png", "Financial trend from SEC filings"),
                ("11_methodology.png", "Data & method: pipeline, AI verification, sources, data-quality log, downloads"),
                ("13_mobile.png", "Responsive mobile layout")]
    for fname, cap in captions:
        f = SHOTS / fname
        if not f.exists():
            continue
        doc.add_picture(str(f), width=Cm(8) if "mobile" in fname else Cm(16.5))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        c = doc.add_paragraph(cap); c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        c.runs[0].italic = True; c.runs[0].font.size = Pt(9); c.runs[0].font.color.rgb = ACCENT

    doc.add_heading("7. Challenges faced and how I solved them", 1)
    table(doc, ["Challenge", "How I solved it"], [
        ["The leadership page is a JavaScript (Next.js) app; bios are hidden in pop-ups and the HTML uses generated class names. My first version found only 1 of 17 bios.",
         "Read the page's embedded CMS JSON (__NEXT_DATA__) and joined each card to its pop-up by its modalId: 17/17 bios, 16 LinkedIn links."],
        ["LinkedIn cannot be scraped (terms of service).", "Used the LinkedIn URLs Freshworks publishes in its own bios; the one missing link is reported."],
        ["Sources disagree: Wikipedia lists the founder as executive chairman and a CRO appointed in March 2026, but the official page lists neither.",
         "Official page treated as current; both people shown as 'not currently listed' and the conflict explained in the data-quality log and on their profiles."],
        ["Hidden stale data: 4 bios still in the page's CMS with no visible card; an old bio says 67,000 customers / 13 locations.",
         "Detected automatically and flagged; current figures (74,000+, 12 offices) used."],
        ["Duplicates: the CEO is listed both as an executive and as a director.", "Normalised person IDs and merged the records (groups and titles combined)."],
        ["Wikidata had almost no data (no founders, CEO or subsidiaries).", "Reported as missing; filled from Wikipedia and SEC filings, keeping the source of every value."],
        ["AI can hallucinate names and numbers.", f"Strict schemas, 'use only this text' prompting, and mechanical verification of every fact ({ver['passed']}/{ver['checks']}), plus a test with planted fake facts."],
        ["No API key on my machine.", "Designed a cached-response layer with recorded prompts and provenance; --live-ai runs the same prompts on the API."],
        ["The map tile provider started requiring an API key, and headless screenshots of pop-ups came out blank.",
         "Switched to OpenStreetMap tiles with a dark filter; used Playwright with Chrome to click through the real UI for screenshots."],
        ["Power BI Desktop needs Windows; I built on Linux.", "Built the dashboard as a web app, and prepared a Power BI import set, theme and step-by-step guide (powerbi/ folder)."],
    ], [7.5, 9])

    doc.add_heading("Files in this ZIP", 1)
    bullets(doc, ["**This document** (links + explanation)", "**dataset/**: freshworks_intel.db, freshworks_intel.xlsx, freshworks_intel.json, csv/ (14 tables), ai_verification_report.json",
                  "**screenshots/**: 13 dashboard screenshots", "**powerbi/**: Power BI import data, theme, build guide (and .pbix / PDF if included)",
                  "**source_code.zip**: full repository snapshot (also on GitHub)"])
    p = doc.add_paragraph(); p.add_run("Data sources are all public: freshworks.com, Wikipedia, Wikidata, SEC EDGAR and OpenStreetMap. "
                                       "This is an independent educational analysis, not affiliated with Freshworks Inc.").italic = True

    OUT.mkdir(exist_ok=True)
    path = OUT / f"{SHORT}_StageX_DataAnalyst_Submission.docx"
    doc.save(path)
    return path


def set_links(repo: str | None, live: str | None) -> None:
    readme = ROOT / "README.md"
    s = readme.read_text()
    if live:
        s = re.sub(r"\*\*Live website:\*\* .*", f"**Live website:** {live}", s)
    if repo:
        s = re.sub(r"(- \*\*Live website:\*\* .*\n)(- \*\*Source code:\*\* .*\n)?", rf"\1- **Source code:** {repo}\n", s, count=1)
    readme.write_text(s)
    if repo:
        idx = ROOT / "website" / "index.html"
        idx.write_text(re.sub(r'<meta name="repo-url" content="[^"]*">', f'<meta name="repo-url" content="{repo}">', idx.read_text()))


def build_zip(docx: Path, branch: str) -> Path:
    zpath = OUT / f"{SHORT} - {branch}.zip"
    zpath.unlink(missing_ok=True)
    src = OUT / "source_code.zip"
    subprocess.run(["git", "-C", str(ROOT), "archive", "--format=zip", "-o", str(src), "HEAD"], check=True)
    root = f"{SHORT} - {branch}"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(docx, f"{root}/{docx.name}")
        proc = ROOT / "data" / "processed"
        for f in ["freshworks_intel.db", "freshworks_intel.xlsx", "freshworks_intel.json", "ai_verification_report.json"]:
            z.write(proc / f, f"{root}/dataset/{f}")
        for f in sorted((proc / "csv").glob("*.csv")):
            z.write(f, f"{root}/dataset/csv/{f.name}")
        for f in sorted(SHOTS.glob("*.png")):
            z.write(f, f"{root}/screenshots/{f.name}")
        for f in sorted((ROOT / "powerbi").rglob("*")):
            if f.is_file():
                z.write(f, f"{root}/powerbi/{f.relative_to(ROOT / 'powerbi')}")
        z.write(src, f"{root}/source_code.zip")
    src.unlink()
    return zpath


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--branch", default="BRANCH")
    ap.add_argument("--repo")
    ap.add_argument("--live")
    a = ap.parse_args()
    set_links(a.repo, a.live)
    docx = build_doc(a.repo, a.live, a.branch)
    z = build_zip(docx, a.branch)
    print(f"Word: {docx}\nZIP:  {z} ({z.stat().st_size / 1e6:.1f} MB)")
    if not (a.repo and a.live):
        print("NOTE: repo/live links not given - placeholders are in the document.")


if __name__ == "__main__":
    main()
