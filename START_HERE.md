# RC10.16b private FY26 UAT deployment
Use only a private repository and restricted UAT service. Back up existing databases. This package does not merge or overwrite production records.

1. Extract and upload the contents to the root of your private GitHub repository, including private_seed/fy26.sqlite3.
2. In existing Render UAT service settings, set build command `pip install -r requirements.txt` and start command `python start.py`. Set IMPACT_UAT_PASSWORD to a unique password of at least 12 characters. If a persistent disk is mounted at /var/data, set IMPACT_UAT_DB=/var/data/impact_fy26_uat.sqlite3. For a new Blueprint these settings are in render.yaml. A paid disk is required for durable data.
3. Deploy latest commit. Check /api/health returns 5.0.0-rc10.16b. Open /v5, sign out of any previous organisation, and sign in with prefilled slug pathfinder-fy26-uat and email uat-admin@example.invalid, using the configured password. Select 2026.

Existing IMPACT_V5_DB is used only to locate the default sibling UAT path. Existing UAT databases are preserved and passwords are not reset. If an existing UAT path contains another database, startup fails rather than overwriting it; choose a fresh UAT path. The legacy startup command uvicorn main:app does not seed data; use python start.py. Local launch scripts now use start.py too.

Scientific estimates are unchanged; see docs/FY26_EXCEL_RECONCILIATION.md. Live Render and browser acceptance remain unverified.
