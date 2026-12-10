
## RC10.11
Adds authenticated stateless POST /api/v5/scenario-sensitivity for fixed-assumption service-volume multipliers (0–10), baseline differences, separate annual and lifetime totals, and multi-year input. No scenario UI, parameter sensitivity beyond volume, or saved scenario integration. Existing scoped-role restrictions retained. API-level tests only; no browser acceptance.

## RC10.10
Adds hand-calculated synthetic downstream validation, safe abortion output, impossible pregnancy outcome rejection and nonnegative DALY assumptions. Validates arithmetic conditional on supplied maternal risk, not independent derivation of maternal mortality or child DALY coefficients. BF001 cached report not rerun; scientific certification remains open.

## RC10.9
Scientific guardrail increment: validates permanent survival coverage, age range and all survival probabilities; tests age-out and provisional SDM continuation arithmetic. No independent male/female life-table reconstruction or SDM methodological parity; existing coefficient-based BF001 report retained, not rerun. Partial scientific reconciliation only.
# Pathfinder IMPACT V5.0 RC1

This package contains the existing IMPACT calculation application and original workbook reference library, plus the first integrated V5 organisation-management console and tenant-scoped calculation/portfolio API.

Start with:
1. `README.md`
2. `docs/V5.0_IMPLEMENTATION_UPDATE.md`
3. `docs/V5.0_RC1_TEST_REPORT.md`
4. `docs/V5.0_FOUNDATION_STATUS.md`

The new organisation console is served at `/v5`. Set `IMPACT_V5_BOOTSTRAP_KEY` on the server before first-time organisation setup. The bootstrap key is not stored in the package.

Important: this is a release candidate, not a final secure multi-tenant production release. Legacy V4 calculation, projects and secondary-data routes are not yet migrated to V5 tenant authentication. Do not expose those endpoints to untrusted multi-user networks. The package documents the outstanding release gates explicitly.

## V5.0 RC2
Secure reference profile integration and default legacy route closure. See docs/V5.0_RC2_HANDOVER.md.

## RC3
Approved annual reporting, target linkage, currency-separated efficiency, scenario export and responsive navigation. See RC3 handover.

## V5.0 RC4
Comparative analytics, approved trends, dashboard currency safeguards, guided short-term entry and account administration. 29 tests passed.

## RC5
Scoped read-only workspace, descendant target rollups, geographic points and offline DHIS2 preview.

## RC6
Scoped operational endpoints and manager forms, independent scenario review transitions, reporting selection scope guard, workbook-derived short-term numerical checks. See RC6 handover for limitations.

## V5.0 RC7
See docs/V5.0_RC7_HANDOVER.md for changes and unresolved acceptance gates.

RC8: lifetime outcomes and reporting-span guard; BF001 reconciliation incomplete.

## RC9
Year-specific maternal lifespan outcomes and BF-001 reconciliation; cost discrepancy unresolved.

## RC10.1
Country reference search and provenance-preserving read-only country profiles. See handover for coverage and limitations.

## RC10.2a
Added authenticated workbook archive and browser; 45 regression tests passed. Existing calculation references unchanged.

## RC10.2
Consolidated reference governance release. 48 regression tests passed. See handover for compatibility and acceptance limitations.

## RC10.3
Executive dashboard: approved annual and provision-year lifetime KPI cards, country/programme/year filters, method contribution bars, portfolio table and organisation-wide workflow/quality counts. Missing CYP factors are flagged as unavailable. Bootstrap validation errors now display field messages. Existing scientific equations unchanged. Uses inherited navy/teal palette; formal brand verification and live browser acceptance outstanding.

## RC10.4
- Hierarchy breadcrumbs, child-unit comparisons, scoped executive reporting and overlap safeguards.

## RC10.5
Five-year approved trends and lifetime impact method shares; matched reporting coverage required for annual change. Browser acceptance pending.

## RC10.6
Annual target dashboard with scoped descendant actuals, gaps and achievement. Existing targets are not approval-versioned; unassigned targets excluded; units require verification. Browser acceptance pending.

## RC10.7
Currency-separated financial dashboard; exact unit/programme cost ratios; no FX or overlap reconciliation. Browser acceptance pending.

## RC10.8
BF001 benchmark now reads the workbook converted cost coefficient Single Country Set Up!D172 (2022 GBP), rather than reconstructing it from incomplete inputs. All eleven cached output comparisons pass at existing tolerance. This is coefficient-based validation, not independent reconstruction; no engine equation changed.

## RC10.12
Spatial portfolio increment; see docs/V5.0_RC10.12_HANDOVER.md.

## RC10.13
Enterprise UX and sensitivity comparison increment; see docs/V5.0_RC10.13_HANDOVER.md.

## RC10.14
Security headers, API no-store, password length limits, expired session cleanup and logout regression. External penetration testing and distributed login throttling remain outstanding.

## RC10.15
Offline SQLite backup and verified restore for main and tenant profile databases; persistent disk deployment guidance.

## RC10.16
FY26 private UAT loader and country/method mapping regression; separate populated database and executed UAT report. Provisional estimates, not production certification.

## RC10.16b
Corrected stale frontend version and isolated FY26 startup database. 79 tests passed; authenticated FY26 executive API returned 23 projects. Existing databases preserved.

## RC10.17a
Experimental combined PAC/SAC preview; see docs/RC10.17a_HANDOVER.md. Existing approved results unchanged.

## RC10.17b experimental increment
Adds an organisation-scoped, read-only FP maternal mortality preview using archived 2015/2020 MMR and national abortion ratio with saved pregnancy cohorts. Projection and outcome accounting are methodology-derived, not verified Excel formula parity. No changes to approved results, seed data, or existing calculation engine. Permanent survival, costing, SAC/PAC mortality, reference editing integration and browser acceptance remain outstanding.

## RC10.17c
Experimental SAC/PAC mortality and DALY preview using archived country coefficients. No cost or survival parity yet.

## RC10.17d
Organisation-scoped immutable research profile versions for SAC/PAC preview parameters. API only; not approved production references.

## RC10.17e
Guided SAC/PAC preview with reference selection, input review, accessible comparison bars and provenance. Browser interaction not tested.

## RC10.17f
Experimental permanent-method survival API using archived country life-table family, median age and annual female life expectancy. Linear interpolation is provisional; Excel lookup parity and integration with approved results pending.

## RC10.17g
Archive-backed 24-component healthcare costing preview, full care, 2011 USD to 2022 GBP. Workbook parity pending; no approved results changed.

## RC10.17h
Unified research preview from saved raw FP method inputs plus explicitly supplied combined services and PAC share. Eleven indicators, 23 FY26 projects independently recalculated using 0% PAC compatibility assumption. No approved records overwritten. Cost, mortality, survival and SDM parity pending. UI syntax checked, browser acceptance pending.

## RC10.17i
Country-scoped immutable research context versions: 17 optional validated overrides, source/year/author, audit and explicit selection in unified preview. Existing archive and saved scenarios remain default. JSON editor is preliminary; no approval workflow for these new versions, cost/life-table editing or approved portfolio integration. 106 tests passed; JS syntax checked. No live deployment or browser acceptance.

## RC10.17jk
Combined guided saved-scenario workflow and unified research results dashboard. Four steps, explicit PAC allocation, contextual version selection, eleven metrics, comparative charts and JSON provenance export. Approved records unchanged. Manual PAC/SAC entry; no new scenario creation in wizard. Browser interaction and scientific reconciliation pending.

## RC10.17l (research increment)
Delivery and maternal birth-related cost components now use all births, including stillbirths; newborn components retain live births. Cached MSI Single Country Set Up G133/D133/F133 and G152/D152/F152 confirm distinct bases. FY26 recalculation improves costs to GBP 127791688.58; residual -4.48%. Maternal mortality and DALYs unchanged; not scientific equivalence. Existing approved records unchanged. Validation uses prior benchmark and service mapping, 0% PAC assumption.

## RC10.17m — FY26 portfolio integration
Adds an explicitly provisional unified scientific portfolio section to the executive dashboard, respecting existing reporting selection filters and scope. Combined services are bundled from the prior FY26 validation input mapping (source row, project and country), not benchmark outputs. Requires explicit portfolio-wide PAC allocation. Only FY26 UAT is supported; approved annual and lifetime results are not overwritten. No scientific formula changes. 109 regression tests passed; JS syntax passed. Chromium acceptance blocked by environment administrator policy; live Render not tested. Scientific variances from RC10.17l remain. Not production certified.

## RC10.17 Final UAT
Consolidation and stale-result protection; see docs/FINAL_ACCEPTANCE.md.

## V5.1 RC2 UAT
See docs/V5.1_RC2.md for cohort corrections and limitations.

## V5.1 RC3 UAT
Task-first home and reporting-purpose help. See docs/V5.1_RC3.md.

## V5.1 RC4–7 combined UAT increment
New single-country, single-provision-year manual analysis without a saved scenario, archived method defaults, explicit PAC allocation, five-step wizard, restartable stepwise help dialog, eleven computed indicators, comparison bars and JSON download. No new persisted analysis or approval is created. Existing saved analyses remain available. Annual results are partial; no scientific formula changes. Browser acceptance, multi-country entry, import, persistent saved-analysis integration and scientific parity remain pending. Catalog availability is not proof that every country/method combination is valid.

## V5.1 Final UAT / RC8
Personal immutable research snapshots can be saved and reopened from New impact analysis. Server recalculates on save; snapshots are scoped to owner and organisation, not approved reporting. 115 regression tests passed. Browser acceptance, multi-country wizard, historical import and MSI scientific parity remain pending. No scientific formula changes.

## V5.2 RC3
See docs/V5.2_RC3.md for the experimental organisation planning API.

## V5.2 RC4
Market share research API: see docs/V5.2_RC4.md.

## V5.2 RC5
Planning data snapshots and CSV validation API; see docs/V5.2_RC5.md.

## V5.2 Final UAT
See docs/V5.2_FINAL_UAT.md for scope and limitations.
