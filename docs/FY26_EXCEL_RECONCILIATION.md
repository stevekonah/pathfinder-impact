# FY26 Excel reconciliation

User-supplied Excel totals compared to freshly recalculated 23 saved project inputs. All annual and service-lifespan outputs reproduce the stored database outputs exactly (JSON-normalised comparison).

| Indicator | Excel | Application lifetime | Difference |
|---|---:|---:|---:|
| Unintended pregnancies averted | 2197342 | 2198754.195 | +1412.195 (+0.0643%) |
| Maternal deaths averted | 3975 | unavailable | not comparable |
| Unsafe abortions averted | 653249 | 579730.306 | -73518.694 (-11.254%) |
| Direct healthcare costs (2022 GBP) | 133786997 | unavailable | not comparable |
| CYP | 4559546 | 4559546.015 | matches rounded |

The FY26 loader uses national data columns 277 and 279 for abortion share and unsafe share, and the engine multiplies these by lifetime pregnancies averted. The difference requires country/method-level Excel outputs and assumption comparison; no aggregate fitting was performed. The loader does not supply future-year maternal death risks or healthcare cost per pregnancy; these are optional engine inputs and cannot be inferred from the aggregate benchmark. Annual maternal deaths are not comparable to lifetime totals. Original workbook has not been freshly executed. FY26 results remain provisional.

Tests: python -m pytest -q: 77 passed. Startup test: initial seed copy, login HTTP 200, 23 projects, restart preserves existing database. No live Render or browser test.
