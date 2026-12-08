"""Private FY26 UAT loader. Run only against a new isolated database."""
import json,sqlite3,math,hashlib,os
from pathlib import Path
from openpyxl import load_workbook
from impact_v4.engine import Setup,MethodInput,run_model
from impact_v5 import security as sec
from impact_v5.performance import ensure
from dataclasses import asdict
ROOT=Path(__file__).resolve().parents[1]
ALIASES={'DRC':'Democratic Republic of the Congo','Côte d’Ivoire':"Côte d'Ivoire",'Tanzania':'United Republic of Tanzania'}
COLS={**{i:i+71 for i in range(5,14)},**{i:i+71 for i in range(15,30)}}
CURVES={78:(121,5,271),79:(122,4,271),80:(123,3,271),81:(117,10,270),82:(118,5,270),83:(119,5,270),84:(120,3,270),98:(124,5,272)}
NOTES=['FY26 July 2025–June 2026 represented as one 2026 model period; no monthly split or prior cohorts available.','MMR held at latest workbook 2020 value for annual estimation; no lifetime maternal risk projection.','Permanent methods: illustrative no-mortality survival assumption until age 50, not validated; SDM provisional cohort pathway.','Blank service cells interpreted as zero for UAT only; zero wastage and all adopters assumed; incremental metrics are not verified.','IUS 5-year mapped to workbook 5/6-year IUS; source data fractional pill cycles retained.','No targets, finance, coordinates or historical data invented.']
def cells(c,name):
    return {(r,k):json.loads(v) for r,k,v in c.execute('select row,col,value from cells join sheets on sheet_id=id where name=?',(name,))}
def prepare(path):
    with sqlite3.connect(ROOT/'data/workbook_snapshot.db') as c:
        d=cells(c,'All Country Natl Data_1'); s=cells(c,'Single Country Set Up')
    names={v:r for (r,k),v in d.items() if k==1 and isinstance(v,str)}
    w=load_workbook(path,data_only=True); rows=list(w.active.values); out=[]
    for idx,row in enumerate(rows[1:],2):
        if not row[0]: continue
        org,period,region,country,project=[str(v).strip() for v in row[:5]]
        assert org=='Pathfinder International' and period=='July 2025 - June 2026'
        r=names[ALIASES.get(country,country)]; val=lambda k:d[r,k]
        setup=Setup(comparison_pregnancy_rate=val(273),abortion_share=val(277),unsafe_abortion_share=val(279),unsafe_abortion_mmr_ratio=val(281),miscarriages_per_abortion=s[59,4],miscarriages_per_late_pregnancy=s[58,4],stillbirth_rate_per_1000=val(274),national_mmr_by_year={2026:val(84)},maternal_yll_per_death=val(254),maternal_yld_to_yll_ratio=val(252),pbi_deaths_per_birth=val(267),pbi_yll_per_death=s[72,4])
        methods=[]
        for i,n in enumerate(row[5:],5):
            if n is None or n==0: continue
            if not isinstance(n,(int,float)) or not math.isfinite(n) or n<0 or i not in COLS: raise ValueError(f'Unsupported value at row {idx}, column {i+1}')
            m=COLS[i]; kw=dict(method_name=rows[0][i],services={2026:n},cyp_factor=s[m,7],effectiveness=s[m,4])
            if m in (76,77):
                age=val(268); methods.append(MethodInput(category='permanent',median_age=age,annual_survival=[1.0]*math.ceil(50-age),**kw))
            elif m in CURVES:
                cr,duration,agecol=CURVES[m]; methods.append(MethodInput(category='lapm',median_age=val(agecol),duration_years=duration,continuation=[1.]+[s[cr,k] for k in range(4,4+duration)],**kw))
            else: methods.append(MethodInput(category='short_term',units_per_year=s[m,5],**kw))
        result=run_model(setup,methods,2026,2026); result['notes']+=NOTES
        payload=dict(project_name=project,country=country,start_year=2026,end_year=2026,setup=asdict(setup),methods=[asdict(m) for m in methods],fy26_source=dict(row=idx,period=period,reference_country_row=r,notes=NOTES,raw_values=list(row)))
        out.append(dict(region=region,country=country,project=project,payload=payload,result=result))
    return out

def seed(path,password):
    with sec.connect() as check:
        if check.execute('SELECT COUNT(*) FROM organisations').fetchone()[0]: raise ValueError('Refusing to seed a populated database')
    rows=prepare(path); sec.init_db(); oid='fy26-uat'; uid='fy26-admin'; actor={'org_id':oid,'id':uid}
    with sec.connect() as c:
        ensure(c); c.execute('INSERT INTO organisations(id,name,slug,currency,created_at) VALUES(?,?,?,?,?)',(oid,'Pathfinder International — FY26 UAT','pathfinder-fy26-uat','USD',sec.now()))
        c.execute('INSERT INTO users(id,org_id,email,password_hash,role,created_at) VALUES(?,?,?,?,?,?)',(uid,oid,'uat-admin@example.invalid',sec.pw_hash(password),'org_admin',sec.now()))
        units={}
        def unit(kind,name,parent=None):
            key=(kind,name,parent)
            if key not in units:
                ident=sec.secrets.token_hex(16); units[key]=ident
                c.execute('INSERT INTO org_units(id,org_id,parent_id,name,unit_type,created_at) VALUES(?,?,?,?,?,?)',(ident,oid,parent,name,kind,sec.now()))
            return units[key]
        root=unit('global','Pathfinder International')
        for r in rows:
            region=unit('region',r['region'],root); country=unit('country',r['country'],region); programme=unit('programme',r['project'],country)
            pid=sec.secrets.token_hex(16)
            c.execute('INSERT INTO v5_projects VALUES(?,?,?,?,?,?,?)',(pid,oid,r['project'],r['country'],sec.now(),json.dumps(r['payload']),json.dumps(r['result'])))
            c.execute('INSERT INTO reporting_selection VALUES(?,?,?,?,?,?,?)',(oid,programme,r['project'],2026,pid,uid,sec.now()))
            sec.audit(c,actor,'uat_seed','scenario',pid,{'source_row':r['payload']['fy26_source']['row'],'not_official_approval':True})
    return rows
