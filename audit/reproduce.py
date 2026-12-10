import sqlite3,json,copy
from pathlib import Path
from impact_v4.engine import Setup,MethodInput,run_model
from impact_v5.unified_engine import calculate
root=Path(__file__).resolve().parents[1]
m=MethodInput('Implant','lapm',{2024:1000,2025:2000,2026:3000},continuation=[1,.8,.6,.4],duration_years=3,median_age=30)
a=run_model(Setup(),[m],2024,2026); b=run_model(Setup(),[m],2026,2026)
with sqlite3.connect(root/'private_seed/fy26.sqlite3') as db: rows=db.execute('select payload,results from v5_projects').fetchall()
source=json.loads((root/'private_seed/fy26_combined_services.json').read_text()); totals={}; first=0; legacy=0
for p,r in rows:
 p,r=json.loads(p),json.loads(r); z=calculate(p,2026,source[str(p['fy26_source']['row'])]['services'],0)
 for k,v in z['results'].items(): totals[k]=totals.get(k,0)+v
 first+=sum(x['pregnancies_averted'] for m in z['methods'] for x in m['rows'] if x['year']==2026)
 legacy+=r['annual']['2026']['pregnancies_averted']
print(json.dumps(dict(projects=len(rows),synthetic=dict(expected_annual_users=4600,full_window_users=a['annual'][2026]['users'],narrow_window_users=b['annual'][2026]['users'],expected_lifespan_users=6300,actual_lifespan_users=sum(x['users'] for x in a['methods'][0]['cohorts'][2026])),legacy_current_period_upa=legacy,unified_current_cohort_first_year_upa=first,unified_lifespan=totals),indent=2))
