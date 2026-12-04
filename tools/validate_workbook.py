"""Read-only cached parameter checks, not Excel recalculation or formula parity."""
import sys,json,hashlib,math
from pathlib import Path
from pyxlsb import open_workbook
from impact_v4.engine import Setup,MethodInput,run_model

def validate(path):
    results=[]
    with open_workbook(str(path)) as w:
        with w.get_sheet('Single Country Set Up') as s:
            for row in s.rows(sparse=True):
                r=row[0].r+1
                if not 86<=r<=100: continue
                v={c.c+1:c.v for c in row}; name=v[2]; eff,units,waste,cyp=[v[i] for i in (4,5,6,7)]
                services=1000; rate=.44
                a=run_model(Setup(comparison_pregnancy_rate=rate),[MethodInput(name,'short_term',{2026:services},waste,units,eff,cyp_factor=cyp)],2026,2026)['annual'][2026]
                expected={'users':services*(1-waste)/units,'pregnancies_averted':services*(1-waste)/units*(rate-1+eff),'cyp':services*(1-waste)*cyp}
                for k,val in expected.items(): results.append(dict(method=name,cells=f'Single Country Set Up!D{r}:G{r}',metric=k,expected=val,actual=a[k],passed=math.isclose(val,a[k],rel_tol=1e-10,abs_tol=1e-10)))
    return dict(source=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),scope='Cached workbook parameters; independently calculated synthetic expectations, not cached workbook output comparison',checks=results)
if __name__=='__main__':
    d=validate(Path(sys.argv[1])); print(json.dumps(d,indent=2)); sys.exit(not all(x['passed'] for x in d['checks']))
