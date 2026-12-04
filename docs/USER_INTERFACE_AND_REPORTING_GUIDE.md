# Pathfinder IMPACT V4.3.1: User Interface and Reporting Guide

## Workspace navigation

The refreshed workspace is organised around four destinations:

1. **Overview**: workspace indicators, recent scenarios and shortcuts to core tasks.
2. **Scenario builder**: project setup, outcome assumptions and method-level service inputs.
3. **Results & reports**: an executive summary, annual impact, method contribution, service-lifespan cohorts, and assumptions/provenance.
4. **Data management**: secondary-data profile creation, import, review, approval, versioning and export.

The top navigation remains visible while scrolling. The active section is highlighted as the user moves through the workspace. On smaller screens, navigation and report tabs can be scrolled horizontally.

## Dashboard

The overview dashboard displays the number of saved scenarios, the number of approved reference profiles, the latest saved calculation and the current input-driven governance status. Recent scenarios can be reopened from the dashboard or the scenario sidebar.

Dashboard values are populated from the application's project and reference-profile endpoints. They are not manually entered demonstration metrics.

## Results and reports

After a successful calculation, the results panel opens and presents five report views:

- **Executive summary**: project identity, period, headline users, pregnancies averted, births averted when calculated, CYPs, leading method by service-lifespan impact, reference-profile count and interpretation caveats.
- **Annual impact**: annual KPIs, a year-by-year pregnancies-averted chart and an annual results table.
- **Method contribution**: method-level service-lifespan contribution and percentage share of the total.
- **Service lifespan**: service-year cohort outputs across protected years. This must not be added to annual calendar-year results.
- **Assumptions & provenance**: project, country, outcome calculation status and the reference profile versions recorded for the calculation.

The Excel export remains available from the results heading. The Print report action opens the browser print dialog. Users can select Save as PDF in the print destination to create a PDF report. Print styling suppresses navigation and input forms and expands report views for printing.

## Interpretation safeguards

The report labels distinguish calculated from incomplete downstream outcomes. Missing births, maternal deaths or DALYs are not displayed as zero. Annual and service-lifespan results are explicitly distinguished. Users should review assumptions, source years and profile versions before external reporting.

## Current limitations

- The report interface does not yet provide a dedicated donor-specific template or configurable branding/export layouts.
- The service provision editor currently repeats the entered annual volume across the selected years; year-specific volume entry should be added in a subsequent iteration.
- Print-to-PDF depends on the user's browser print functionality.
- User authentication and role-based permissions are not yet implemented.
- The application remains a developing implementation and is not yet certified as a cell-for-cell replacement of every IMPACT 2.6 workbook module.
