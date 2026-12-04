# V4 implementation status and technical notes

## Compatibility design

V4 retains the IMPACT 2.6 distinctions that materially affect interpretation:

1. Annual results are calendar-year columns and include active cohorts from prior service years.
2. Service-lifespan results are cohort rows and follow a service-year cohort across its protected duration.
3. FP user numbers remain annual estimates.
4. LAPM users are estimated from method-specific continuation curves and average start/end users within each year.
5. Short-term users are annual service provision divided by method-specific units per year.
6. Organisation-mode incremental attribution includes adopters and continuers and excludes provider changers.

## Implemented calculation register

| Calculation | Implementation | Methodology source | Status |
|---|---|---|---|
| Supply-chain wastage | `apply_wastage` | §3.1, Accounting for supply chain wastage | Implemented |
| Short-term users | `short_term_users` | §3.1.3 | Implemented |
| Short-term pregnancies averted | `short_term_pregnancies_averted` | §3.3.1(b) | Implemented |
| LAPM cohort users | `lapm_cohort_users` | §3.1.2(b) | Implemented with supplied CCRs |
| Permanent cohort users | `permanent_cohort_users` | §3.1.1(c) | Implemented with supplied annual survival |
| LAPM fertility adjustment | `fertility_discount` | §3.3.1(a), Table 3 | Implemented using factors transcribed from workbook/starter register; verify complete workbook provenance |
| LAPM pregnancies averted | `run_model` cohort path | §3.3.1(a) | Implemented |
| Birth coefficient | `birth_coefficient` | §3.3.2 | Implemented; workbook-visible reference test |
| Maternal deaths | `maternal_death_coefficient` | §3.3.4 | Provisional; independent review and Excel parity required |
| Maternal and PBI DALYs | `run_model` downstream | §3.3.6–3.3.7 | Conditional on explicit coefficients; parity incomplete |
| Incremental impact | `run_model` client profile | §2.5.2 and ch.4 | Partial: client-profile incremental pregnancies/births/deaths only |

## Known gaps and controls

- Full 116-sheet workflow parity has not been established.
- Country lookup database, source vintage and fallback logic are not bundled as approved data.
- Model-life-table family assignment and five-year-to-annual survival conversion are not yet automated.
- LAPM continuation curves must be provided per method and duration. Do not reuse a curve across methods without documented approval.
- Sterilisation cohort survival is input-driven; partnership dissolution and male-partner mortality are not separately represented, consistent with the limitation described in §3.1.1.
- Maternal mortality equation must be compared cell-by-cell to the exact August 2023 workbook formulas, including unit conventions for abortion share, unsafe-abortion mortality ratio and miscarriage/stillbirth terms.
- The formula register previously flagged IUS continuation references and IUS DALY aggregation omissions. V4 does not silently correct or reproduce these possible workbook defects; exact method-specific data and an approved decision are needed.
- The 44% comparison pregnancy rate is the methodology paper's documented global default. It is editable.
- Direct cost savings, CYPs, environmental impact, safe abortion/PAC, CPR, market share, goals and national contribution are outside this V4 implementation slice.

## Required next validation gates

1. Export a controlled non-zero scenario from Excel for each supported method and outcome.
2. Compare every annual and service-lifespan matrix cell, not only totals.
3. Confirm method-specific CCR vectors and permanent-method survival curves for the workbook's configured country.
4. Confirm workbook formulas and units for the maternal mortality and DALY paths.
5. Obtain model-owner decisions on the IUS formula/aggregation anomalies before deciding whether compatibility mode should reproduce them.
6. Build and test remaining workflows: country setup, national baseline/CPR, market shares, goals, safe abortion/PAC, national contribution, costs, CYP and environment.
7. Independent review by a reproductive-health epidemiologist and an Excel model owner before production use.

## Example assumptions caution

The included example scenario is a software demonstration only. It is not an approved Uganda profile and must not be cited as a Pathfinder or country result.

## V4.1 extension update

The calculation engine now supports optional method-specific CYP factors. CYP is calculated as wastage-adjusted service units multiplied by the entered CYP factor, matching the workbook's `Total CYPs` structure (`Discounted Service Provision` × `Single Country Set Up!G76:G100`). CYP is not calculated when a factor is missing; it is reported as zero in the aggregate with no implied default. CYP is also reported for the incremental profile using adopters plus continuers.

Three standalone tools are exposed through the API:

- `/api/tools/cpr`: a transparent user-population ratio calculator. This is explicitly not the full workbook national CPR model.
- `/api/tools/goal-check`: baseline-to-target progress and remaining percentage-point gap.
- `/api/tools/market-share`: service-volume composition by method. This is not the workbook's national market-share / user estimation pathway.

These tools are deliberately labelled as simplified utilities. They do not replace the full workbook `National CPR and Users`, `Market Shares Calcs`, `CPR Goal`, `Add User Goal`, `FP Market Share Goal`, or `PAC SA Goals` sheets.

## Modules still requiring full source reconstruction and validation

The source register and workbook review do not yet provide a fully validated, standalone mathematical specification for the full Safe Abortion and PAC model, national contribution attribution, cost savings, environmental impact, full market-share and CPR forecasting, model-life-table family selection, and all goal-setting workflows. These remain explicitly unverified rather than being represented by approximate formulas. Country/method data tables and full formula-level workbook parity are also pending.

## Final V4.1 validation snapshot (13 November 2026)

- Automated unit/integration suite: 15 tests passed.
- Python compile check: passed.
- Browser JavaScript syntax check: passed.
- FastAPI health check: passed, version 4.1.0.
- API calculation smoke test: passed with a non-zero short-term reference case (98,000 units, 98 units/year, 0.82 effectiveness produced 1,000 annual-equivalent users and 260 pregnancies averted).
- CYP smoke test: passed with an explicitly supplied factor.
- Excel export smoke test: passed and includes annual, service-lifespan, inputs/assumptions and method inputs, including CYP fields.
- CPR, goal-progress and method service-mix utility endpoint smoke tests: passed.

These are software and arithmetic checks. No claim of complete workbook parity or clinical validation is made. Full parity requires controlled native-Excel scenarios and model-owner review of the unresolved source formula anomalies.


## V4.2 Secondary Data Management Centre

Implemented in the application interface and API:

- Global, country and method-scoped secondary data profiles.
- Manual data-row editing and Excel/CSV template import.
- Data dictionary for supported model keys and expected units.
- Mandatory value, unit, reference year and source validation.
- Draft, approve and supersede lifecycle; new profile versions retain the prior versions.
- Profile export and audit events for draft creation and approval.
- Automatic application of approved global and matching country profiles, followed by method-specific values matched by method name. Approved mapped values override values entered in the scenario form.
- Exact applied profile IDs and versions are snapshotted with each project and included in Excel export.

Governance limitation: preparer/approver fields are user-entered audit labels. V4.2 does not implement authentication or role-based access control. Approval workflow is not a substitute for Pathfinder identity management and server-side authorisation. Do not expose the application to multi-user production use until access controls, backups, database migrations and deployment security are implemented.

The data dictionary does not provide certified secondary data. Country and method values must be populated from approved sources. The application does not silently infer missing data.


## V4.2 validation snapshot (13 November 2026)

- Automated unit/integration suite: 15 tests passed.
- Python compilation and browser JavaScript syntax checks: passed.
- Data profile create-draft and approve API checks: passed.
- Approved country profile auto-application to a non-zero calculation: passed; applied profile ID/version recorded in saved project.
- New profile version creation and version increment: passed.
- Method-specific profile matching and automatic application: passed.
- Secondary-data Excel template and data dictionary endpoints: passed.
- Profile audit events: passed.

These checks validate software workflow, not the accuracy or authority of uploaded secondary data.
