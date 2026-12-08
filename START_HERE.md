# Private FY26 UAT deployment — RC10.16a

This archive contains confidential Pathfinder project data. Use a PRIVATE GitHub repository and restricted test deployment only. Never upload to a public repository. Do not replace a production database with this seed.

1. Extract the archive and upload its contents (including private_seed and render.yaml) to the root of a private GitHub repository.
2. In Render, create a Blueprint from that repository. The included render.yaml requests a paid Starter web service and 1 GB persistent disk. Review pricing before applying. Set IMPACT_UAT_PASSWORD to a new unique password of at least 12 characters when prompted.
3. Open the deployed URL followed by /v5. Organisation: pathfinder-fy26-uat; email: uat-admin@example.invalid; password: the one you set. Select 2026.

For an existing isolated Render test service: build command `pip install -r requirements.txt`, start command `python start.py`, mount a persistent disk at /var/data, set IMPACT_V5_DB=/var/data/impact_v5.sqlite3 and IMPACT_UAT_PASSWORD. Back up any existing database first. If the target already exists, it is preserved and FY26 is NOT imported automatically. Use a new test disk/path for FY26.

Local: install requirements, set IMPACT_UAT_PASSWORD in your shell, run `python start.py`, open http://localhost:8000/v5. The initial password is never embedded in the seed; previous sessions and password hashes were removed. Subsequent launches do not reset passwords or overwrite data. Keep the service private/restrict access through your hosting controls. This is UAT, not production certification. Render deployment itself has not been exercised.

Scientific reconciliation: see docs/FY26_EXCEL_RECONCILIATION.md. No scientific coefficients were changed to fit the benchmark.
