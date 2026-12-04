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
