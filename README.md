# Pathfinder IMPACT V4.3

A browser-based application and transparent calculation engine for selected Pathfinder IMPACT 2.6 family-planning impact pathways. The August 2023 IMPACT 2.6 workbook and methodology paper are the reference sources. V4.2 added a secondary-data management centre with Excel/CSV import, provenance requirements, draft/approval workflow, version history, export, audit trail and automatic application of approved reference profiles to new calculations.

## V4.3 user interface and reporting

V4.3 introduces a persistent application header and section navigation, an overview dashboard with recent scenarios and approved-profile counts, quick links into the main workflows, and a report workspace with annual trend visualisation, method contribution, service-lifespan cohort detail, and assumption/profile provenance. Reports can be printed or saved as PDF using the browser print dialogue. The interface uses native HTML, CSS and SVG and does not depend on third-party chart libraries.

## Run the application

**Windows:** double-click `run_windows.bat`.

**Linux/macOS:** run `./run_linux_mac.sh`.

Open `http://127.0.0.1:8000` in a browser.

Manual setup:

```bash
python -m venv .venv
# activate the environment
pip install -r requirements.txt
python -m uvicorn main:app --reload
```

## Implemented calculation pathways

- Short-term method annual-equivalent users and pregnancies averted.
- Supply-chain wastage adjustment.
- LAPM cohort continuation using method-specific cumulative continuation curves and average start/end annual users.
- Permanent-method cohorts using supplied annual survival probabilities, with reproductive age-out at 50.
- Age-specific fertility adjustment for LAPM and permanent-method pregnancy impact.
- Annual calendar-year impact and service-lifespan cohort impact as separate views.
- Incremental organisation impact using adopters plus continuers, excluding provider changers.
- Births averted using the workbook-derived birth coefficient.
- Maternal deaths and DALYs only when required assumptions are supplied; maternal mortality remains provisional pending independent review and cell-level parity.
- Optional CYPs using adjusted service units multiplied by the entered method-specific CYP factor, consistent with the workbook's `Total CYPs` formula structure.
- SQLite project persistence and Excel export of annual results, service-lifespan cohort results, assumptions and method inputs.
- CSV parsing endpoint and API health checks.

## Secondary Data Management Centre (V4.2)

The browser interface includes a Data Management Centre for global, country and method profiles. Administrators can add data items manually or download the Excel template, populate it and import an `.xlsx` or `.csv` file. Each data item requires a value, unit, reference year and source. Supported model keys and expected units are listed by `GET /api/data/dictionary`.

Profiles are saved as drafts and do not affect calculations until explicitly approved. New versions preserve prior versions; approval supersedes the prior approved profile for the same scope/country while retaining the history. Profile exports include the data rows and metadata. An audit log records draft creation and approval. New calculations automatically apply approved global data, the matching country profile and method-specific values matched by method name. The exact profile IDs and versions applied are snapshotted in the saved project and Excel export. Approved values are authoritative for mapped keys and override values entered in the scenario form; review the active profile before calculating.

The workflow is an application-level governance aid, not a security boundary. This build does not include user authentication, role-based access control or identity verification. Names entered as preparer/approver are audit labels only. Before multi-user or production deployment, integrate Pathfinder authentication and enforce administrator/approver permissions at the server/API layer.

The import dictionary defines keys and units, not approved values. The application intentionally does not populate missing country or method values. Users remain responsible for entering authoritative source values and reference years.

## Standalone utilities, not full workbook replacements

- `POST /api/tools/cpr`: simple contraceptive users divided by women of reproductive age. It is not the complete national CPR/baseline model.
- `POST /api/tools/goal-check`: progress from baseline to target and percentage-point gap.
- `POST /api/tools/market-share`: service-volume mix by method. It is not the workbook's national method market-share/user estimation model.

## Important implementation boundary

V4.2 is a tested application foundation, **not a certified, complete, cell-for-cell replacement** for all 116 worksheets of IMPACT 2.6. The following workbook workflows remain unimplemented or not parity-validated: full national CPR and market-share forecasting, goal-setting workflows, national baseline service reconstruction, safe abortion/PAC health impact, national contribution attribution, healthcare cost savings, environmental impact, automated model-life-table family mapping and five-year-to-annual survival conversion, complete country lookup data, and full Excel parity testing.

The workbook formula register identifies possible IUS continuation and aggregation anomalies and omitted IUS rows in the DALY grand totals. V4.1 does not silently resolve those issues. An IMPACT model owner must decide whether strict compatibility or a corrected candidate is required before these pathways are finalised.

Country and method assumptions are not populated as universal defaults. The 44% comparison pregnancy rate is the documented global comparison value and is editable. Other country-specific rates, method continuation curves, survival curves, CYP factors and DALY coefficients must be entered from an approved source. Missing assumptions are not invented.

The permanent cohort method requires an annual survival vector. The methodology describes deriving annual survival from five-year model-life-table probabilities; V4.1 accepts the annual vector but does not automate family mapping and conversion. The maternal-death pathway is provisional and requires independent clinical/methodological review and cell-level parity testing before formal reporting.

The example scenario is for software demonstration only. It is not an approved country estimate.

## API

- `GET /api/health`
- `GET /api/method-categories`
- `GET /api/data/dictionary`
- `GET /api/data/template`
- `GET /api/data/profiles` and `GET /api/data/profiles/{id}`
- `POST /api/data/profiles` (save draft)
- `POST /api/data/profiles/{id}/approve`
- `GET /api/data/profiles/{id}/export`
- `GET /api/data/active?country={country}`
- `POST /api/data/import` (Excel/CSV import to reviewable draft groups)
- `GET /api/data/audit`
- `POST /api/calculate`
- `GET /api/projects`
- `GET /api/projects/{id}`
- `GET /api/projects/{id}/export`
- `POST /api/import-csv` (parses and validates required columns; does not yet calculate directly from uploaded CSV)
- `POST /api/tools/cpr`
- `POST /api/tools/goal-check`
- `POST /api/tools/market-share`

See `examples/example_scenario.json` for the calculation request structure.

## Verification

Run:

```bash
pytest -q
python -m compileall -q .
node --check static/app.js
```

The current test suite includes formula-level and integration checks for short-term service conversion, wastage, LAPM cohort averaging, the workbook-visible birth coefficient, annual/lifespan separation, missing assumptions, incremental attribution and CYP calculation. API smoke tests and Excel export tests have also been run. These checks are not full Excel parity testing.

## Source and method notes

- `docs/IMPLEMENTATION_STATUS.md`: implementation scope, formula mapping, risks and outstanding validation gates.
- `docs/SECONDARY_DATA_MANAGEMENT_GUIDE.md`: user instructions, supported data keys, versioning and governance controls.
- `docs/Pathfinder_IMPACT_2.6_Formula_Register_v1.1.xlsx`: formula and assumption register used during implementation.
- `docs/Pathfinder_IMPACT_2.6_Detailed_Formula_Assumptions_Register_v1.1.docx`: detailed formula and assumption register.
- Methodology paper sections 2.5.1, 2.5.2, 3.1.1–3.1.3 and 3.3.1–3.3.4 informed the implemented pathways.

## V4.3.1 interface and reporting improvements

The workspace now has persistent top navigation for Overview, Scenario Builder, Results & Reports, and Data Management. The overview dashboard displays saved scenario and approved profile counts plus recent scenario activity. The reporting area includes an executive summary, annual impact chart and table, method contribution, service-lifespan cohort table, and assumptions/provenance view. Excel export remains available, and browser print styling supports Save as PDF. See `docs/USER_INTERFACE_AND_REPORTING_GUIDE.md` for details and limitations.


## V4.6 Scale-up Workspace

V4.6 adds year-specific service entry, validated CSV bulk import, saved-scenario comparison (2 to 6 scenarios), and a leadership comparison view. See `docs/V4.6_SCALE_UP_WORKSPACE.md` for usage and limitations. The calculation engine is unchanged.


## Programme Portfolio Dashboard (V4.6)

Select **Portfolio dashboard** in the navigation to view saved scenarios across countries and regions. Filter by region, country and programme, drill down to country/programme results, review method contribution, and export a leadership-ready Excel workbook or print the dashboard. See `docs/V4.6_PORTFOLIO_DASHBOARD_USER_GUIDE.md` and `docs/V4.6_PORTFOLIO_DASHBOARD_RELEASE_NOTES.md`.


## V5.0 foundation: original workbook reference library

This release includes a read-only extraction of 48 worksheets and 12,220 populated rows from the supplied original IMPACT 2.6 XLSB workbook. Open **Original reference library** in the application to inspect the source inventory and worksheet rows, or download the JSON snapshot from `/api/reference/download`.

The extraction is provenance-preserving: each row retains its source worksheet and row number, and blank cells are retained to preserve original column positions. It reads cached cell values and does not recalculate Excel formulas. See `docs/ORIGINAL_WORKBOOK_REFERENCE_IMPORT_REPORT.md` and `docs/V5.0_FOUNDATION_STATUS.md` before using any imported values.

To refresh the reference snapshot, install requirements and run:

```bash
python tools/extract_original_workbook.py /path/to/original-impact-workbook.xlsb
```

This is a foundation release, not the completed multi-organisation V5 platform. Secure tenancy, user authentication and role enforcement, configurable organisational hierarchies, targets, financial intelligence, issue management and GIS are not yet implemented. Do not deploy this build as a multi-tenant production system.


## V5.0 organisation console

The V5.0 management console is available at `/v5`. See `docs/V5.0_IMPLEMENTATION_UPDATE.md` for secure bootstrap, user management, endpoint documentation and the current release boundary. Set `IMPACT_V5_BOOTSTRAP_KEY` in the server environment before creating the first organisation. Do not expose the legacy V4 calculation and profile endpoints to untrusted multi-user networks; they have not yet been migrated to V5 tenant authentication.

## V5.0 RC2
See docs/V5.0_RC2_HANDOVER.md for changes, compatibility and limitations. Default entry point is /v5.

## V5.0 RC3
See docs/V5.0_RC3_HANDOVER.md for implementation, tests and remaining limitations.

## V5.0 RC4
See docs/V5.0_RC4_HANDOVER.md for changes and limitations.

## RC5
See docs/V5.0_RC5_HANDOVER.md for scope and limitations.

## RC6 scoped operations
Managers can create assigned-unit scenarios, targets and issues, and submit scenarios for independent review. Administrators and approvers review submissions from the performance workspace before annual reporting selection. See `docs/V5.0_RC6_HANDOVER.md` and `docs/RC6_WORKBOOK_CHECKS.json`. This is a pre-production release; full Excel parity and browser acceptance are not established.

RC7: see docs/V5.0_RC7_HANDOVER.md for validation scope and limitations.

RC8: partial BF001 reconciliation; see docs/V5.0_RC8_HANDOVER.md and docs/RC8_BF001.json.

## RC9
See docs/V5.0_RC9_HANDOVER.md and docs/RC9_BF001.json.

## RC10.1
Authenticated country context browser: see docs/V5.0_RC10.1_HANDOVER.md.

## RC10.2a
Read-only original workbook archive: 116 worksheets, 339893 stored cells. See docs/V5.0_RC10.2a_HANDOVER.md.

## RC10.2
Structured reference editor, validated import previews, version history, submission and review, full reference payload snapshots. See docs/V5.0_RC10.2_HANDOVER.md for limitations.

RC10.3: open /v5, sign in, choose Executive intelligence. Approve a reporting selection to populate the dashboard. Annual and lifetime totals must never be added. See docs/V5.0_RC10.3_HANDOVER.md.

RC10.4: Executive intelligence now supports unit-based drill-down and assigned portfolio dashboards. See docs/V5.0_RC10.4_HANDOVER.md.

## RC10.5
Five-year approved trends and lifetime impact method shares; matched reporting coverage required for annual change. Browser acceptance pending.

## RC10.6
Annual target dashboard with scoped descendant actuals, gaps and achievement. Existing targets are not approval-versioned; unassigned targets excluded; units require verification. Browser acceptance pending.

## RC10.7
Currency-separated financial dashboard; exact unit/programme cost ratios; no FX or overlap reconciliation. Browser acceptance pending.

## RC10.8
BF001 benchmark now reads the workbook converted cost coefficient Single Country Set Up!D172 (2022 GBP), rather than reconstructing it from incomplete inputs. All eleven cached output comparisons pass at existing tolerance. This is coefficient-based validation, not independent reconstruction; no engine equation changed.

Current release: RC10.17 Final UAT. Start with START_HERE.md; acceptance limitations in docs/FINAL_ACCEPTANCE.md.
