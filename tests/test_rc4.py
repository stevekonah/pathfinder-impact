from test_v5_security import client,setup_org

def test_comparison_and_trends(tmp_path,monkeypatch):
    h=setup_org(tmp_path,monkeypatch,'rc-four')
    def post(path,data):
        r=client.post('/api/v5/'+path,headers=h,json=data); assert r.status_code==200,r.text; return r.json()
    unit=post('units',{'name':'Programme','unit_type':'programme','parent_id':post('units',{'name':'Kenya','unit_type':'country'})['id']})['id']
    payload={'project_name':'A','country':'Kenya','start_year':2025,'end_year':2026,'setup':{'comparison_pregnancy_rate':0.44},'methods':[{'method_name':'Condoms','category':'short_term','services':{'2025':10000,'2026':20000},'units_per_year':100,'effectiveness':0.82}]}
    a=post('calculate',payload)['project']['id']; b=post('calculate',{**payload,'project_name':'B'})['project']['id']
    d=post('comparison',{'scenario_ids':[a,b],'year':2026}); assert len(d['scenarios'])==2; assert d['scenarios'][0]['metrics']['births_averted'] is None
    assert client.post('/api/v5/comparison',headers=h,json={'scenario_ids':[a,'missing'],'year':2026}).status_code==404
    assert client.post('/api/v5/comparison',headers=h,json={'scenario_ids':[a,a],'year':2026}).status_code==422
    for y in (2025,2026): post('reporting-selection',dict(unit_id=unit,programme='FP',year=y,scenario_id=a))
    d=client.get('/api/v5/trends?start=2024&end=2026',headers=h).json()['years']; assert d[0]['totals']['pregnancies_averted'] is None; assert abs(d[2]['change_pct']['pregnancies_averted']-100)<1e-8
    assert client.get('/api/v5/trends?start=2026&end=2025',headers=h).status_code==422
    assert client.get('/api/v5/trends?start=2025&end=2026').status_code==401

def test_currency_dashboard(tmp_path,monkeypatch):
    h=setup_org(tmp_path,monkeypatch,'currency-four')
    for currency in ('USD','KES'):
        r=client.post('/api/v5/finance',headers=h,json=dict(programme='FP',year=2026,budget=100,actual=50,commitments=0,currency=currency)); assert r.status_code==200
    d=client.get('/api/v5/dashboard',headers=h).json()['finance']; assert d['budget'] is None; assert d['utilisation_rate'] is None; assert len(d['by_currency'])==2
