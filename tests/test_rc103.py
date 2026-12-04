from test_v5_security import client,setup_org

def test_executive(tmp_path,monkeypatch):
    h=setup_org(tmp_path,monkeypatch,'executive-test')
    def post(path,data):
        r=client.post('/api/v5/'+path,headers=h,json=data); assert r.status_code==200,r.text; return r.json()
    def get(q=''):
        r=client.get('/api/v5/executive?year=2026'+q,headers=h); assert r.status_code==200,r.text; return r.json()
    assert get()['annual']['pregnancies_averted'] is None
    country=post('units',{'name':'Kenya','unit_type':'country'})['id']
    unit=post('units',{'name':'FP','unit_type':'programme','parent_id':country})['id']
    payload={'project_name':'A','country':'Kenya','start_year':2026,'end_year':2026,'setup':{'comparison_pregnancy_rate':.44},'methods':[{'method_name':'Condoms','category':'short_term','services':{'2026':10000},'units_per_year':100,'effectiveness':.82}]}
    sid=post('calculate',payload)['project']['id']; assert get()['selected_count']==0
    post('reporting-selection',dict(unit_id=unit,programme='FP',year=2026,scenario_id=sid))
    d=get(); assert d['selected_count']==1; assert abs(d['annual']['pregnancies_averted']-26)<1e-8; assert d['annual']['cyp'] is None; assert d['annual']['maternal_deaths_averted'] is None; assert abs(d['method_contribution'][0][1]-26)<1e-8
    assert get('&country=Uganda')['selected_count']==0; assert get('&programme=Other')['selected_count']==0
    assert client.get('/api/v5/executive?year=2026').status_code==401
    assert client.get('/api/v5/executive?year=9999',headers=h).status_code==422
