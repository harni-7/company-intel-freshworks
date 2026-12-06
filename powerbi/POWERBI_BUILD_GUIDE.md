# Power BI build guide: Freshworks Company Intelligence

This folder is self-contained. Copy the whole `powerbi/` folder to a Windows laptop with
Power BI Desktop and follow the steps. Budget about 60–90 minutes.

```
powerbi/
├── data/                        <- 14 CSVs produced by the pipeline (same as data/processed/csv)
├── company_intel_theme.json     <- dark theme matching the website (CVD-checked palette)
└── POWERBI_BUILD_GUIDE.md       <- this file
```

Save the report as **`powerbi/Freshworks_Company_Intelligence.pbix`**, then export
**File → Export → PDF** to `powerbi/Freshworks_Company_Intelligence.pdf`.

---

## 1. Load the data (10 min)

1. **Recommended: Home → Get data → Excel workbook** → `freshworks_intel.xlsx` (in the ZIP's
   `dataset/` folder, or `data/processed/` in the repo). In the Navigator, tick these sheets:
   `people`, `person_experience`, `person_education`, `offices`, `products`, `financials`,
   `relationships`, `organisations`, `timeline`, `data_quality`, `company`, `kpis`, `sources` → **Transform Data**.
   The column types (numbers, True/False) already come through correctly from Excel.
   *(CSV alternative: the files in `data/` work too, but 6 bios in `people.csv` contain line breaks. In
   the CSV dialog set **Line breaks → Ignore quoted line breaks**, then check that `people` has 21 rows.)*
2. In **Power Query**, check the column types (Excel usually gets them right; fix any that show as text):
   | Table | Column | Type |
   |---|---|---|
   | people | joined_year, tenure_years, seniority_tier, data_completeness_pct | Whole number |
   | people | is_executive, is_board_member, is_founder | True/False |
   | offices | latitude, longitude | Decimal number |
   | offices | is_hq | True/False |
   | financials | revenue, gross_profit, operating_income, net_income, rd_expense, sales_marketing_expense | Decimal number |
   | financials | fiscal_year | Whole number |
   | timeline, relationships | year | Whole number |
3. In **people**, add a custom column `Current` = `Text.StartsWith([status], "Current")` (True/False).
4. **Close & Apply.**

## 2. Model relationships (5 min)

In **Model view**, create these relationships, all *one-to-many, single direction*:

| From (one) | To (many) |
|---|---|
| people[person_id] | person_experience[person_id] |
| people[person_id] | person_education[person_id] |
| people[person_id] | relationships[source_id_node] |
| organisations[org_id] | relationships[target_id_node] *(set inactive if PBI complains about ambiguity)* |

`offices`, `products`, `financials`, `timeline`, `data_quality` and `kpis` stay as stand-alone tables.

## 3. Theme (1 min)

**View → Themes → Browse for themes** → `company_intel_theme.json`.
Set the page size to **16:9**.

## 4. DAX measures (10 min)

Create a table named **_Measures** (Home → Enter data → OK), then add:

```DAX
Leaders Listed = CALCULATE ( COUNTROWS ( people ), people[Current] = TRUE () )

Executives = CALCULATE ( COUNTROWS ( people ), people[Current] = TRUE (), people[is_executive] = TRUE () )

Board Members = CALCULATE ( COUNTROWS ( people ), people[Current] = TRUE (), people[is_board_member] = TRUE () )

LinkedIn Coverage % =
DIVIDE (
    CALCULATE ( COUNTROWS ( people ), people[Current] = TRUE (), NOT ISBLANK ( people[linkedin_url] ) ),
    [Leaders Listed]
)

Avg Profile Completeness % = AVERAGEX ( FILTER ( people, people[Current] = TRUE () ), people[data_completeness_pct] ) / 100

Avg Exec Tenure (yrs) = AVERAGEX ( FILTER ( people, people[Current] = TRUE () && NOT ISBLANK ( people[tenure_years] ) ), people[tenure_years] )

Offices = COUNTROWS ( offices )

Countries = DISTINCTCOUNT ( offices[country] )

Revenue ($M) = DIVIDE ( SUM ( financials[revenue] ), 1e6 )

Net Income ($M) = DIVIDE ( SUM ( financials[net_income] ), 1e6 )

Gross Margin % = DIVIDE ( SUM ( financials[gross_profit] ), SUM ( financials[revenue] ) )

Operating Margin % = DIVIDE ( SUM ( financials[operating_income] ), SUM ( financials[revenue] ) )

Revenue YoY % =
VAR y = MAX ( financials[fiscal_year] )
VAR cur = CALCULATE ( SUM ( financials[revenue] ), financials[fiscal_year] = y )
VAR prev = CALCULATE ( SUM ( financials[revenue] ), financials[fiscal_year] = y - 1 )
RETURN DIVIDE ( cur - prev, prev )

Revenue CAGR % =
VAR y0 = MIN ( financials[fiscal_year] )
VAR y1 = MAX ( financials[fiscal_year] )
VAR r0 = CALCULATE ( SUM ( financials[revenue] ), financials[fiscal_year] = y0 )
VAR r1 = CALCULATE ( SUM ( financials[revenue] ), financials[fiscal_year] = y1 )
RETURN POWER ( DIVIDE ( r1, r0 ), 1 / ( y1 - y0 ) ) - 1

Shared Org People = DISTINCTCOUNT ( person_experience[person_id] )

Open Conflicts = CALCULATE ( COUNTROWS ( data_quality ), data_quality[issue_type] IN { "Conflict", "Stale record" } )

Missing Fields = CALCULATE ( COUNTROWS ( data_quality ), data_quality[issue_type] = "Missing" )
```

Format the `%` measures as **Percentage, 1 decimal place**, and `$M` as **Decimal, 1 decimal place**.

Expected values as a check: Leaders Listed **16**, Executives **9**, Board Members **8**
(the CEO is on both), Offices **12**, Countries **7**, Revenue FY2025 **838.8**,
Revenue CAGR **30.2%**, Gross Margin FY2025 **85.0%**.

## 5. Report pages (40–60 min)

Picture of each finished page, with every visual labelled with its type and fields: `reference/page1_overview.png` … `reference/page6_data_quality.png`.

Keep one row of slicers at the top of each page and a title text box at the top-left.

### Page 1 — Company Overview
- **Cards** (top row): Leaders Listed · Offices · Countries · Revenue ($M) (filter fiscal_year = 2025) · Gross Margin % · Revenue CAGR %
- **Multi-row card** from `company`: legal_name, ticker, founded_year, founders, hq_city, sic_description
- **Clustered bar**: products[category] (axis) × Count of product (values)
- **Table**: products[product], category, audience
- **Text box**: paste `company[summary_long]` and label it *"AI summary (verified against sources)"*

### Page 2 — Leadership
- **Slicers**: people[group], people[function], people[status]
- **Clustered bar**: people[role_category] × Count of person_id (page filter Current = True)
- **Clustered bar**: people[function] × Count, legend = is_executive
- **Table** with conditional formatting: name, designation, role_category, joined_year, tenure_years,
  linkedin_url (**Column tools → Data category: Web URL**, then in the visual turn on *URL icon*),
  data_completeness_pct (data bars)
- **Card**: LinkedIn Coverage % · Avg Exec Tenure (yrs)
- Optional **image** column: set people[photo_url] **Data category = Image URL** and use a *Table* to show headshots

### Page 3 — Network & Talent
- **Clustered bar**: person_experience[organisation] × Shared Org People. In **Filters on this visual**, filter on
  **Shared Org People → Show items when the value is greater than or equal to 2** (don't use Top N: ties at 1 would show dozens of bars)
- **Table**: relationships[relationship], source_id_node, target_id_node, year, evidence_source, with a slicer on relationship
- **Donut** (or bar): organisations[org_type] × Count
- **Decomposition tree** (great talking point): Analyse = Count of person_experience, explain by organisation → person_id

### Page 4 — Locations
- **Map** (or Azure Map): latitude / longitude from `offices`, legend = region, size = Offices.
  If the map visuals are disabled by your tenant, use a **Filled map** on `country` or a bar chart instead.
- **Clustered bar**: offices[region] × Offices; **bar**: offices[country] × Offices
- **Table**: label, address, phone, is_hq

### Page 5 — Financials
- **Clustered column**: financials[fiscal_year] × Revenue ($M)
- **Clustered column**: fiscal_year × Net Income ($M) with conditional colours
  (Format → Columns → fx → rules: value < 0 → red `#eb6263`, ≥ 0 → blue `#338ced`)
- **Line chart**: fiscal_year × Gross Margin %, Operating Margin % (one axis only, all percentages)
- **Cards**: Revenue YoY %, Revenue CAGR %

### Page 6 — Data Quality & Method
- **Table**: data_quality (issue_type, severity, entity, field, detail, resolution) + slicer on issue_type
- **Cards**: Open Conflicts · Missing Fields
- **Table**: sources (name, type, method)
- **Text box**: 3–4 lines on the pipeline (scrape → APIs → AI extract → verify → build)

## 6. Finish
- Turn off unused visual headers; align visuals with **Format → Align**.
- Add **page navigation buttons** (Insert → Buttons → Navigator → Page navigator) to make it interactive.
- **Save** the `.pbix` → **Export to PDF** → take 2–3 screenshots (Win + Shift + S) into
  `docs/screenshots/powerbi_*.png`.
- Optional: *Publish to web* needs a work or school account and is often disabled, so the
  `.pbix` + PDF in the ZIP are enough.
