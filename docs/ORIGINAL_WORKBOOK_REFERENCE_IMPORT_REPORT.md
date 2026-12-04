# Original IMPACT 2.6 workbook import report

## Source
- File: `impact-26_external_-august2023(1).xlsb`
- SHA-256: `df2b355ca3760848f30820dd77555c85ce498869108736aabfeeb894672c6640`
- Worksheets: 116
- Extracted worksheets: 48
- Non-empty extracted rows: 12220
- Extracted JSON size: 5,497,088 bytes

## Imported worksheet groups
- Country and regional reference data: `Master List`, `All Country Natl Data_1`, `All Country Natl Data_2`, `Country Info_WHO`, `Country match for missing data`.
- Country profile and demographic series: `National Profile`.
- Method-specific service history: 26 method/service worksheets, including sterilisation, IUD/IUS, implants, condoms, pills, injectables, SDM, LAM and emergency contraception.
- Impact coefficient results: `Coefficents by Method_Results` (the workbook's displayed result year is 2018).
- Client profile, market share, national CPR and goal-related worksheets.

## Important interpretation and quality controls
1. The extraction uses stored XLSB cell values through `pyxlsb`. It does not calculate formulas.
2. Every extracted row retains its original worksheet name and row number. Blank cells are retained in row arrays to preserve column positions.
3. The `National Profile` worksheet is a selected-country view. In the supplied workbook it displays a country-specific series and must not be mistaken for a complete multi-country national profile table.
4. `Coefficents by Method_Results` is a results worksheet, not an editable coefficient source table. It is preserved for reconciliation and should not be silently used as a current coefficient library.
5. Country/method history sheets may contain missing values. Missing values remain missing; they are not converted to zero.
6. Source data is loaded read-only and is not marked approved. A future organisation administrator must review source, reference year, unit, applicability and approval status before activating any assumption for calculations.
7. Original IMPACT formula anomalies identified during earlier formula review remain subject to reconciliation against the workbook. This extraction does not resolve or certify them.

## Refresh
Run from the application root:
```bash
python tools/extract_original_workbook.py /path/to/impact-26_external_-august2023.xlsb
```
The default output replaces `data/original_impact_26_reference_library.json`.
