# ASC Brochure — Frappe Technical Handover

## Purpose

`asc_brochure` is the Australian Sports Camps brochure tool inside Frappe. It replaces the legacy PHP portal brochure workflow while retaining its data, templates, branding, talent management, and timetable management.

It is installed on the local Frappe site:

- Bench: `/Users/himanshujoshi/Desktop/frappe/frappe-bench`
- Site: `crm.localhost`
- App: `asc_brochure`

## User routes

| Screen | Route | Purpose |
| --- | --- | --- |
| Brochure Generator | `/app/brochure-generator` | Select a camp, validate partner status, choose talents, preview and download PDF. |
| Talents | `/app/talents-list` | Search, filter, add, update, and delete Talent records. |
| Timetable | `/app/timetable-list` | Search, filter, add, update, and delete Timetable Content records. |
| ASC Brochure app entry | `/asc-brochure` | Redirects into the ASC Brochure workspace. |

The sidebar intentionally shows only **Brochures**, **Talents**, and **Timetable**. Legacy links such as Events, Camp Schedules, Staff, and Swap Camps are not part of this Frappe app.

## Current data totals

Recorded on 10 August 2026:

- Camps: **1,956**
- Talents: **141**
- Timetable Content records: **343**
- Brochure working documents: **10**

The first three figures are migrated business data. Brochure records are saved preview/download drafts and can grow as staff use the tool.

## Main workflow

1. Open **Brochure Generator**.
2. Select a Camp. State, sport, suburb, dates, season, year, venue name, and venue address fill automatically.
3. The app reads the Camp's actual `is_partner` value.
4. For a partner Camp, staff must tick **Is Partner** before a preview is created. For a standard Camp, the checkbox must remain unticked.
5. The preview is generated automatically once the selection is valid. Changing talents or partner status refreshes it.
6. The preview opens in a fixed right-hand PDF panel; the form scrolls separately on the left.
7. **Download** streams the same rendered PDF as a file.

The partner check is enforced in both JavaScript and Python. This prevents a partner camp from silently using a non-partner template or the reverse.

## Frappe DocTypes

| DocType | Responsibility | Important fields |
| --- | --- | --- |
| `Camp` | Source record for a brochure | camp ID, state, suburb, sport, dates, venue, season, year, `is_partner` |
| `Sport` | Connects a sport to a template | `sport_name`, `template_slug` |
| `Talent` | Talent/coach profile | talent name, sport, headshot, full bio, short bio, active |
| `Timetable Content` | Brochure timetable/marketing copy | suburb, sport, state, sample day, time data, abilities, overview |
| `Brochure` | Saved generator selection and generated PDF reference | camp, partner status, talents, display options, status, generated PDF |

`Camp.is_partner` is the source of truth. Do not manually change a Brochure's partner value to override the Camp; select the correct Camp and match the checkbox.

## Backend API

File: `asc_brochure/brochure/api.py`

| Whitelisted method | What it does |
| --- | --- |
| `get_camp_details(camp_id)` | Returns the Camp and matching Timetable Content. |
| `get_all_camps()` | Returns Camp records for the generator selector. |
| `get_all_talents(sport=None)` | Returns Talent records, optionally filtered by sport. |
| `get_all_timetable(suburb=None, sport=None)` | Returns Timetable Content filtered by suburb/sport. |
| `save_brochure_and_get_preview(...)` | Validates partner status, creates or updates a Brochure draft, and returns the preview URL. |
| `generate_brochure_pdf(brochure_name, output)` | Renders the selected Jinja template through WeasyPrint and returns inline preview or download output. |

## PDF generation

- Engine: **WeasyPrint**.
- Do **not** change this to Frappe/wkhtmltopdf: wkhtmltopdf is unavailable on this machine.
- Renderer wrapper: `asc_brochure/utils/pdf.py`.
- Template selection is in `resolve_template()` in `brochure/api.py`.

Template resolution:

```text
Partner Camp: partner_<template_slug>.html
Standard Camp: <template_slug>.html
No matching original source template: clear validation error; no substitute PDF
```

`default.html`, `master_asc.html`, and `master_partner.html` are retained only
as historical migration files. They are no longer selected by the generator.

Images and fonts are passed to WeasyPrint as local `file://` URIs. This is important: browser `/files/...` URLs work in the UI, but WeasyPrint needs readable local paths to embed Talent headshots reliably.

## Templates, assets, and fonts

| Item | Location |
| --- | --- |
| Sport-specific Jinja brochure templates | `asc_brochure/templates/brochures/` |
| Shared Jinja parts | `asc_brochure/templates/brochures/parts/` |
| Brochure images | `asc_brochure/public/images/brochures/` |
| ASC UI logo | `asc_brochure/public/images/asc-logo.png` |
| Montserrat fonts | `asc_brochure/public/fonts/montserrat/` |

Naming convention:

- Standard template: `<slug>.html`, for example `tennis.html`.
- Partner template: `partner_<slug>.html`, for example `partner_tennis.html`.
- `Sport.template_slug` must match the file name without `.html`.

To add a new sport:

1. Add the Sport record and set `template_slug`.
2. Add `templates/brochures/<slug>.html`.
3. Add `templates/brochures/partner_<slug>.html` if partner camps need distinct branding/content.
4. Put every referenced image in `public/images/brochures/`.
5. Build assets and test both a standard and partner Camp.

## Page and UI structure

```text
asc_brochure/
├── asc_brochure_generator/
│   ├── doctype/
│   │   ├── camp/
│   │   ├── sport/
│   │   ├── talent/
│   │   ├── timetable_content/
│   │   └── brochure/
│   ├── page/
│   │   ├── brochure_generator/
│   │   │   ├── brochure_generator.html   # ASC shell and generator layout
│   │   │   ├── brochure_generator.js     # auto-fill, partner guard, preview
│   │   │   └── brochure_generator.json   # Frappe Page metadata
│   │   ├── talents_list/
│   │   │   ├── talents_list.html
│   │   │   ├── talents_list.js           # search, pagination, CRUD dialogs
│   │   │   └── talents_list.json
│   │   └── timetable_list/
│   │       ├── timetable_list.html
│   │       ├── timetable_list.js         # search, pagination, CRUD dialogs
│   │       └── timetable_list.json
│   └── workspace/asc_brochure/           # Frappe workspace/app entry
├── brochure/api.py                        # Whitelisted generator APIs
├── migration/
│   ├── import_legacy_data.py              # legacy SQL import process
│   └── sql_dump_reader.py                 # SQL dump reader
├── public/
│   ├── css/asc_portal.css                 # shared ASC sidebar/topbar shell
│   ├── css/brochure.css                   # app-level CSS
│   ├── images/
│   ├── fonts/
│   └── js/brochure.js                     # Brochure DocType support script
├── templates/brochures/
├── utils/pdf.py
└── hooks.py
```

Note: the module path is `asc_brochure/asc_brochure_generator/`, which is intentional for this app and is not the default `doctype` path used in some Frappe examples.

## Legacy data migration

The importer reads legacy MySQL dump files without restoring them to a temporary database:

```text
/Users/himanshujoshi/Downloads/both-databases-sql-backup/
```

Important source: `asc_datastudio_reportingnew.sql` contains the Camp, Talent, and timetable source tables used here. Do not use the unrelated cost-reporting `zoho_camps` table in `asc.sql`.

Run migration/import only when new legacy data needs to be loaded:

```bash
cd /Users/himanshujoshi/Desktop/frappe/frappe-bench
source env/bin/activate
bench --site crm.localhost execute asc_brochure.migration.import_legacy_data.run
```

The importer is idempotent: existing rows are skipped using their business keys.

## Build, cache, and local development

Use the normal local Frappe stack:

```bash
cd /Users/himanshujoshi/Desktop/frappe/frappe-bench
source env/bin/activate
bench start
```

After changing DocType JSON, Python, JavaScript, CSS, templates, or static assets:

```bash
bench --site crm.localhost migrate
bench --site crm.localhost clear-cache
bench build --app asc_brochure
```

Hard-refresh the browser after an asset build. When Python changes do not appear, restart the running development stack rather than starting a second standalone `bench serve` process.

## Important issues already solved

| Previous issue | Resolution |
| --- | --- |
| Blank PDF cover/images | Bundled assets and Talent images are resolved as local file URIs for WeasyPrint. |
| Preview error after choosing Talent | `Path.as_uri()` now uses an absolute resolved path. |
| PDF preview repeatedly saved/locked the Brochure record | Preview updates use `frappe.db.set_value()` rather than full `doc.save()` to avoid optimistic-lock collisions. |
| Partner template could be wrong | UI and API both block preview until the checkbox matches the Camp partner status. |
| Preview moved the whole page | Generator uses a fixed application shell with independent form and PDF panel scrolling. |
| Talents/Timetable appeared as empty/generic pages | Both pages now use the same ASC sidebar shell and routes. |
| Add Talent could demand optional bios | Bio and short bio are optional, matching the Talent DocType. |
| A camp could use the wrong generic brochure | Removed the automatic `default.html` fallback. A missing original template now stops generation with a clear message. |
| PHP brochure content was simplified during conversion | Restored the original PHP HTML structure for date suffixes, timetable rows, time paragraphs, and one/two-column talent panels. |
| Template title used a canonical Frappe sport name | Templates now use `Sport.sport_key` (for example `AFL`) to match the legacy portal. |

## 16 August 2026 brochure audit

### Confirmed active path

```text
Brochure Generator page
  → save_brochure_and_get_preview()
  → Camp.is_partner guard
  → Sport.template_slug
  → exact legacy-format template selected by resolve_template()
  → build_context() formats legacy date/timetable/talent HTML
  → WeasyPrint in utils/pdf.py
  → inline PDF preview or downloaded File
```

### Source of truth used for the audit

- Legacy PHP controller: `portal/brochure_preview.php`
- Legacy template source: `portal/brochure_templates/`
- Visual reference: `/Users/himanshujoshi/Desktop/VIC AFL Brighton Sept 21-23.pdf`

The PHP source was used as the layout source of truth. It builds HTML
fragments—not generic text lists—for timetable rows, the time section and
talent panels. The Frappe renderer now follows the same structure.

### Cleanup completed

Removed a verified unused nested duplicate at:

```text
asc_brochure/asc_brochure_generator/apps/asc_brochure/
```

It contained 149 duplicated app files (about 98 MB) and was not on any
Frappe, Python or asset path. The live application, raw PHP reference and
active assets were not removed.

The following remain intentionally because they are historical source files
and should not be deleted without a retained-layout decision:

```text
*_old.html, golf_2.html, master_asc.html, master_partner.html, default.html
```

They are not selected by `resolve_template()`.

### Verification status

- Local Brighton AFL render after restoration: **5 A4 pages**, with a populated
  information/FAQ final page and no sixth blank page.
- Every legacy-derived template: Jinja syntax parsed successfully.
- Pending before a release can be declared visually complete: rebuild/cache
  refresh and a live-browser comparison of the final WeasyPrint FAQ column
  sizing against the supplied Brighton PDF.

## Verification completed

The running `crm.localhost` site was visually tested:

- Partner Camp selected and checkbox unticked: clear message displayed and no preview created.
- Checkbox ticked: a branded PDF appeared, including the Parkour cover photograph and ASC logo.
- Talents page: route, sidebar, list, search, pagination, and Add Talent dialog opened correctly.
- Timetable page: route, sidebar, table, suburb/sport filtering, and return navigation worked.

## Operational cautions

1. Always keep Camp sport and `Sport.template_slug` aligned; a missing source template now blocks generation instead of substituting another layout.
2. If a Talent headshot is missing from `/files/`, the PDF still renders but without that headshot.
3. Template image file names are case-sensitive on production Linux even if they appear to work on macOS.
4. The generator intentionally creates Brochure drafts during preview so Download uses the same saved selection.
5. Do not remove `public/fonts/montserrat/` or `public/images/brochures/`; templates depend on them.
6. For a production deployment, use Frappe process management (Supervisor/systemd) rather than `bench start`, which is for local development.
