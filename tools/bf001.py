"""Independent RC8 calculation versus cached Excel outputs; no output-derived coefficients."""
import sys,json,hashlib,math
from pathlib import Path
from pyxlsb import open_workbook
from impact_v4.engine import Setup,MethodInput,run_model

def compare(path):
    with open_workbook(str(path)) as w:
        def cells(name):
            with w.get_sheet(name) as sh:
                return {(c.r+1,c.c+1):c.v for row in sh.rows(sparse=True) for c in row if c.v is not None}
        s=cells('Single Country Set Up'); e=cells('Results_Impacts'); d=cells('Discounted Service Provision')
        risk=cells('LAPM_Maternal Deaths'); users=cells('LAPM Users'); year=2026; col=next(c for (r,c),v in d.items() if r==7 and v==year)
        methods=[]
        for r in list(range(76,85))+list(range(86,101)):
            n=d.get((r-65,col),0) or 0
            if not n: continue
            name=s.get((r,2),s.get((r,3)))
            kw=dict(cyp_factor=s[r,7],effectiveness=s[r,4])
            if r in (76,77):
                if r != 76: raise ValueError("Male sterilisation not reconciled")
                # Workbook intermediate survival probabilities for this provision year.
                cumulative=[users[50,c]/n for c in range(46,60)]
                survival=[v/(cumulative[i-1] if i else 1) for i,v in enumerate(cumulative)]
                methods.append(MethodInput(name,"permanent",{year:n},annual_survival=survival,median_age=36,**kw))
                continue
            curves={78:121,79:122,80:123,81:117,82:118,83:119,84:120,98:124}
            if r in curves:
                curve=[1.]+[s[curves[r],c] for c in range(4,14) if isinstance(s.get((curves[r],c)),(int,float))]
                methods.append(MethodInput(name,'lapm',{year:n},continuation=curve,duration_years=len(curve)-1,median_age=s[112 if r in (78,79,80) else 115 if r==98 else 113,4],**kw))
            else: methods.append(MethodInput(name,'short_term',{year:n},units_per_year=s[r,5],**kw))
        setup=Setup(comparison_pregnancy_rate=s[64,4],abortion_share=s[52,4],unsafe_abortion_share=s[53,4],miscarriages_per_abortion=s[59,4],miscarriages_per_late_pregnancy=s[58,4],stillbirth_rate_per_1000=s[60,4],pbi_deaths_per_birth=s[71,4],pbi_yll_per_death=s[72,4],maternal_death_risk_by_year={int(v):risk[6,c] for (r,c),v in risk.items() if r==3 and isinstance(v,(int,float)) and isinstance(risk.get((6,c)),(int,float))},maternal_yll_per_death=s[69,4],maternal_yld_to_yll_ratio=s[67,4],healthcare_cost_per_pregnancy=s[157,7]*(1+s[164,4])*s[165,4])
        actual=run_model(setup,methods,year,year)['lifetime_by_provision_year'][year]
        mapping={19:'pregnancies_averted',20:'births_averted',21:'abortions_averted',23:'maternal_deaths_averted',24:'child_deaths_averted',25:'unsafe_abortions_averted',27:'maternal_dalys_averted',28:'child_dalys_averted',29:'total_dalys_averted',30:'healthcare_costs_saved',32:'cyp'}
        checks=[]
        for r,k in mapping.items():
            expected=e[r,3]; value=actual.get(k); delta=None if value is None else value-expected
            checks.append(dict(metric=k,excel_cell=f'Results_Impacts!C{r}',expected=expected,actual=value,difference=delta,status='not_calculated' if value is None else 'pass' if math.isclose(value,expected,rel_tol=1e-10 if k=='cyp' else .0001,abs_tol=1e-6) else 'fail'))
        return dict(source=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),limitations=['Female sterilisation uses workbook intermediate cohort survival, not independently reconstructed life tables. Maternal risk uses workbook intermediate year-specific coefficients; not independent end-to-end parity.','SDM uses provisional LAPM pathway.','Cached Excel outputs not recalculated.'],checks=checks)
if __name__=='__main__':
    report=compare(Path(sys.argv[1]));print(json.dumps(report,indent=2));sys.exit(any(c['status']!='pass' for c in report['checks']))
