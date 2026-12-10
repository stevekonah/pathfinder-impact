# Pathfinder IMPACT V5.1 RC1 — scientific audit
Read-only audit of RC10.17 Final UAT. No application code or seed records changed.

## Sources
MSI Impact 2.6 methodology (September 2023), section 2.5.1, figures 5–6, pp. 16–17; RC10.17 Final source, impact_v4/engine.py (run_model), impact_v5/unified_engine.py (calculate), impact_v5/executive.py (executive), private_seed/fy26.sqlite3 and fy26_combined_services.json.

## Confirmed defects
- run_model loops over reporting years when constructing provision cohorts. A narrow reporting window drops earlier cohorts even when inputs contain them. Reproducer: 1,000, 2,000, 3,000 implants in 2024–26, cumulative continuation 1,.8,.6,.4. Annual 2026 users should be 500+1,400+2,700=4,600; narrow window returns 2,700. Lifespan 2026 user-years = 6,300.
- Unified calculate only returns provision-year lifespan totals; executive legacy annual results are loaded from stored results. They do not share a calculation pathway.
- All 23 seed projects contain only 2026 service years. Complete annual estimates cannot be certified. Current-cohort first-year pregnancies averted: 876486.6811 unified versus 876503.5498 legacy. These are not complete annual impact.
- Legacy permanent methods omit explicit failure subtraction; unified path subtracts failure and reconstructs survival. Exact workbook parity remains unresolved.
- CYP is a provision-year measure, not annual active user-years. Short-term methods and PAC/SAC have no carryover per MSI section 2.5.1.

## RC2 acceptance requirements
Construct cohorts from all eligible provision years independently of display window; aggregate rows for lifespan and columns for annual; preserve missing versus explicit zero history; apply calendar-year mortality and cohort-age fertility; count SAC/PAC only in provision year; preserve CYP as separate measure. Require historical coverage metadata and suppress complete annual results if history is unknown. Use one engine for both views, retain approved snapshots, test unequal volumes and narrow/wide window invariance. Reconcile method-level and project-level Excel outputs, not just global totals.

## Limitations
No fresh Excel macro execution, no independent full formula reconstruction, no browser testing. FY26 uses MSI default 0% PAC solely for benchmark comparison. The audit does not certify scientific equivalence or modify the live deployment. Run from package root with PYTHONPATH=. python audit/reproduce.py. results.json contains executed output.
