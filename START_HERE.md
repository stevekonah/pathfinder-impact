# RC10.17 Final UAT — private deployment
This is the consolidated UAT release, not scientific or production certification. Keep the repository private; it contains Pathfinder FY26 data. Back up existing databases first.

1. Extract the ZIP and upload its contents to the root of the existing private GitHub repository, including private_seed/fy26.sqlite3.
2. Render: retain your working database path and password. Build: `pip install -r requirements.txt`. Start: `python start.py`. For a free service use `IMPACT_UAT_DB=/tmp/impact_fy26_uat.sqlite3` (changes may be lost on restart). Use `/var/data/impact_fy26_uat.sqlite3` only with a mounted persistent disk. The included Blueprint requests paid storage. Set `IMPACT_UAT_PASSWORD` (at least 12 characters) for first launch only.
3. Deploy latest commit; `/api/health` should return `5.0.0-rc10.17-final-uat`. Open `/v5`. Sign in with organisation `pathfinder-fy26-uat`, email `uat-admin@example.invalid`, and your configured password. Existing UAT databases and passwords are preserved.
4. Executive impact dashboard: select 2026, confirm PAC percentage, then Calculate scientific portfolio. Use 0 only for MSI benchmark reproduction, not as an assertion about actual service allocation. Results remain provisional and separate from approved reporting.
5. See docs/FINAL_ACCEPTANCE.md for limitations and acceptance evidence. Do not use provisional outputs for official reporting without scientific review.
