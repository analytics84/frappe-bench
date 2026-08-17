### ASC Brochure Generator

Branded PDF brochure generator for Australian Sports Camps, replacing the
PHP/jQuery/Deluge portal at `create_brochure.php`. Staff pick a Camp, the
form auto-fills state/suburb/sport/venue/dates from it, they optionally
attach up to two Talents and toggle which sections appear, and get a live
preview plus a downloadable branded PDF - same workflow as the legacy tool,
now living in the same Frappe desk as CRM and WhatsApp Inbox.

Talents and Timetable Content are modeled as standalone DocTypes so a
Talents management screen and a Timetable viewer are natural follow-on
modules, without changing the data model.

## Installation

Already installed on this bench, on the `crm.localhost` site, alongside
`crm` and `whatsapp_inbox`. To reproduce on another bench:

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app asc_brochure /path/to/apps/asc_brochure
bench --site your-site install-app asc_brochure
```

## PDF rendering: WeasyPrint, not wkhtmltopdf

Frappe's built-in `frappe.utils.pdf.get_pdf()` shells out to `wkhtmltopdf`,
but that package has been pulled from Homebrew (unmaintained) and isn't
installable there anymore. This app renders PDFs with
[WeasyPrint](https://weasyprint.org/) instead, via
`asc_brochure/utils/pdf.py::html_to_pdf()`. WeasyPrint needs Cairo/Pango/GLib,
installed via Homebrew:

```bash
brew install cairo pango gdk-pixbuf glib harfbuzz
```

(On this machine, `cairo`, `pango`, `glib`, and `harfbuzz` were already
present from other tooling.) The Python package itself is a normal bench
dependency - see `pyproject.toml` / `requirements.txt`.

## DocTypes

- **Sport** - one row per sport, with `template_slug` (the filename base
  used to find a brochure template) and `has_standard_template` /
  `has_partner_template` flags. Seeded from the legacy portal's hardcoded
  sports list; editable afterwards without touching code.
- **Talent** - coach/talent profiles. `bio` is used in the single-talent
  (1-column) layout, `bio_short` when two talents share a brochure
  (2-column layout) - this mirrors the legacy template split exactly.
- **Timetable Content** - keyed by suburb + sport + state (matches the
  legacy `is_partner_sample_data` table). Holds the camp overview,
  abilities blurb, sample-day run sheet, and daily time description shown
  on a brochure.
- **Camp** - one row per camp. `camp_type` (`asc` / `partner`) is derived
  from `is_partner` on every save; never set it directly.
- **Brochure** - the working document. Selecting a `camp` auto-fills the
  read-only fields (both client-side via `public/js/brochure.js` and
  server-side as a safety net in `Brochure.validate()`). `show_timetable`,
  `show_talents`, `show_venue_map`, and `is_partner` render as slider
  toggles and each triggers a preview refresh.

## Brochure templates

`asc_brochure/templates/brochures/` holds Jinja HTML templates, one file
per sport, with a `partner_` prefix for the partner-branded variant -
mirroring the legacy `brochure_templates/` folder, where partner camps
render an entirely different file, not just a re-skinned one.

Currently ported: `tennis.html` / `partner_tennis.html`,
`netball.html` / `partner_netball.html`, and a new **`default.html`**
fallback that isn't in the legacy system at all - it renders for any sport
without a dedicated template instead of the old "Template Not Found"
dead end. To add another sport, drop in `<slug>.html` (and optionally
`partner_<slug>.html`) and set `Sport.template_slug` to match; the
`has_standard_template` / `has_partner_template` checkboxes are cosmetic
bookkeeping only, `generate_brochure_pdf` re-checks the filesystem at
render time.

Template resolution order (`asc_brochure/brochure/api.py::resolve_template`):
`partner_<slug>.html` (if `is_partner`) or `<slug>.html` -> `default.html`.

Shared partials live in `templates/brochures/parts/`: `fonts.html` (the
`@font-face` block, shared instead of duplicated per template),
`talent_section.html` (picks 1-column vs 2-column talent layout),
and the two column-layout partials it includes.

Images and fonts were copied from the legacy portal into
`asc_brochure/public/images/brochures/` and `asc_brochure/public/fonts/`,
served at `/assets/asc_brochure/...` once the app is installed.

## Data migration

The legacy backup lives in two local MySQL dumps:
`/Users/himanshujoshi/Downloads/both-databases-sql-backup/asc.sql` and
`asc_datastudio_reportingnew.sql`. All four tables this app needs -
`brochure_talents`, `is_partner_sample_data`, `zoho_camps`,
`zoho_venues_booked` - live in `asc_datastudio_reportingnew.sql` (note:
`asc.sql` also has a table called `zoho_camps`, but it's an unrelated
cost-reporting table - don't import from it).

`asc_brochure/migration/import_legacy_data.py` reads the dump **directly**,
without restoring it into a database first - only the Frappe site's own
scoped DB user was available while building this, not MariaDB root, so a
scratch `asc_legacy` database couldn't be created. `sql_dump_reader.py`
streams the mysqldump file and parses `INSERT` statements itself. If root
access becomes available later and a live-DB approach via `pymysql` is
preferred instead, that's a reasonably small swap in `import_legacy_data.py`
- `requirements.txt` already includes `pymysql` for that.

Run it with:

```bash
bench --site crm.localhost execute asc_brochure.migration.import_legacy_data.run
```

By default this imports **camps from 2024 onward** (`min_year=2024`), plus
all talents and all timetable-content rows regardless of year - matching
the agreed migration scope (recent seasons, not the full history back to
2018). To pull in more history later:

```bash
bench --site crm.localhost execute asc_brochure.migration.import_legacy_data.run --kwargs '{"min_year": 2018}'
```

The importer is idempotent - re-running it skips Camps/Talents/Timetable
Content rows that already exist (matched by `camp_id` / `talent_name` /
the suburb-sport-state key), so re-running with a lower `min_year` only
adds the newly-included older rows.

Last run imported: 141 talents, 343 timetable-content rows, 1,956 camps
(2024+).

## Shopify sync (scaffolded, not live-tested)

`asc_brochure/utils/shopify_sync.py::sync_camps_from_shopify` pulls
products from the Shopify Admin API and upserts them as Camp records
(`camp_id` prefixed `SHOPIFY-<product_id>` to avoid colliding with
Zoho-sourced camps). No Shopify Admin API credentials were available while
building this, so the tag-based field mapping (`sport:`, `state:`,
`suburb:` tags) is a best guess from the API's public docs, not confirmed
against how australiansportscamps.com.au actually tags its products -
check that mapping before relying on it.

To configure, add to `sites/crm.localhost/site_config.json`:

```json
{
  "shopify_store": "your-store.myshopify.com",
  "shopify_api_key": "shpat_..."
}
```

Then call `sync_camps_from_shopify` (whitelisted, callable from the desk
or `bench execute`).

## Google Sheets integration (scaffolded, not live-tested)

`asc_brochure/utils/sheets.py` reads a Google Sheet via a service account.
No credentials were available while building this either.

Setup:

1. Create a Google Cloud service account with Sheets API read access.
2. Download its JSON key to
   `sites/crm.localhost/private/files/gcp_service_account.json`.
3. Share the target sheet with the service account's email address.

**Tab mapping** (current scope - talent bios only, the one manually-
maintained dataset called out in the original brief):

| Sheet tab | Maps to               | Matched by       | Function                                    |
| --------- | ---------------------- | ----------------- | -------------------------------------------- |
| `Talents` | `Talent.bio` / `bio_short` | `talent_name`  | `utils.sheets.sync_talent_bios(sheet_url)`   |

`sync_talent_bios` only **updates** talents that already exist (imported
from the legacy DB); it doesn't create new ones. Extend `sheets.py` with
another tab-reader function the same way if more manually-maintained data
(e.g. a template-mapping override sheet) shows up later.

## Known gaps / next steps

- Only Tennis and Netball have ported sport-specific templates; every
  other sport currently renders through `default.html`. Port more from
  `backup/portal/brochure_templates/*.html` the same way (see the
  placeholder -> Jinja variable mapping in `tennis.html`).
- Shopify sync and Google Sheets integration need real credentials and a
  test pass against actual store/sheet data before going live.
- `show_venue_map` is a new toggle (not in the legacy system) - it
  currently renders a "View on Google Maps" link built from the venue
  address, no Maps API key required. A real embedded map tile would need
  a Google Maps (or similar) API key.
