# Pathfinder IMPACT V4.2: Secondary Data Management Guide

## Purpose

The Data Management Centre maintains reference data used by IMPACT calculations. It supports global, country and method-specific profiles. The application does not supply or certify missing country values. Administrators must enter values from approved source documents.

## Recommended update process

1. Open the Data Management Centre in the application.
2. Select the profile scope: Global, Country or Method.
3. For a country profile, enter the country name consistently with the project country field.
4. Download the Excel template, or add data items directly in the interface.
5. Enter the data key, value, unit, reference year and source for every item. Effective date, method name and notes should also be completed where relevant.
6. Import the completed Excel/CSV file or enter the rows manually.
7. Save the profile as a draft and review all values, units, years and sources.
8. An authorised Pathfinder administrator should approve the profile after review.
9. Confirm that the new version is shown as Approved and the previous version is Superseded.
10. New calculations will automatically use approved global, matching country and method profiles. Check the applied profile versions in the project export.

## Supported data keys

| Key | Expected unit / format | Scope |
|---|---|---|
| `comparison_pregnancy_rate` | Proportion, 0 to 1 | Global or country |
| `abortion_share` | Proportion, 0 to 1 | Country |
| `miscarriages_per_abortion` | Ratio | Country |
| `miscarriages_per_late_pregnancy` | Ratio | Country |
| `stillbirth_rate_per_1000` | Per 1,000 births | Country |
| `unsafe_abortion_share` | Proportion, 0 to 1 | Country |
| `unsafe_abortion_mmr_ratio` | Ratio | Country |
| `national_mmr_by_year` | Year:value pairs, e.g. `2024:189,2025:180` | Country |
| `maternal_yll_per_death` | Years | Country |
| `maternal_yld_to_yll_ratio` | Ratio | Country |
| `pbi_deaths_per_birth` | Deaths per birth | Country |
| `pbi_yll_per_death` | Years | Country |
| `units_per_year` | Service units per user-year | Method |
| `effectiveness` | Proportion, 0 to 1 | Method |
| `duration_years` | Years | Method |
| `median_age` | Years | Method |
| `cyp_factor` | CYP per service unit | Method |
| `wastage_rate` | Proportion, 0 to 1 | Method |
| `continuation` | Comma-separated cumulative proportions | Method |
| `annual_survival` | Comma-separated annual probabilities | Method |

For method profiles, enter the exact method name used in the scenario builder in the `method_name` column. Method names are matched without regard to case, but spelling and wording must otherwise match.

## Versioning and calculation behaviour

- Saving creates a Draft. Draft data do not affect calculations.
- Approval activates the new version and supersedes the previously approved profile for the same scope and country.
- Superseded profiles remain available for historical review and export.
- Approved global data are applied first, matching country data second, and method-specific values third.
- Approved values for mapped keys override the corresponding values entered in the scenario form.
- Each saved project stores the IDs and versions of the approved profiles actually applied. The Excel export includes a Secondary Data Versions sheet.
- Updating a profile does not alter previously saved project inputs or their recorded profile version.

## Governance and limitations

The current build records preparer and approver names as audit labels. It does not authenticate users or enforce role-based permissions. This is not a production-grade approval control. Before multi-user production deployment, Pathfinder IT must integrate authentication, role-based access control, backups, database migration and deployment security.

The dictionary documents supported keys and expected formats; it does not establish the scientific validity of any uploaded value. The model owner and relevant technical specialists remain responsible for validating sources, definitions, reference years and methodology compatibility. Do not enter zero to represent missing data. Zero is treated as a real numeric value.
