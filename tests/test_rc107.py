from test_v5_security import client,setup_org

def test_financial_dashboard(tmp_path,monkeypatch):
    h=setup_org(tmp_path,monkeypatch,'finance-dashboard')
    def post(path,data):
        r=client.post('/api/v5/'+path,headers=h,json=data);assert r.status_code==200,r.text;return r.json()
    c=post('units',dict(name='Kenya',unit_type='country'))['id']; u=post('units',dict(name='FP',unit_type='programme',parent_id=c))['id']
    for currency in ('USD','EUR'):
        post('finance',dict(unit_id=u,programme='FP',year=2026,budget=100,actual=60,commitments=50,currency=currency))
    r=client.get('/api/v5/executive-finance?year=2026',headers=h);assert r.status_code==200,r.text
    d=r.json();assert len(d['currency_totals'])==2;assert all(x['utilisation_pct']==60 and x['over_budget'] and x['cost_per_cyp'] is None for x in d['rows'])
    assert client.get('/api/v5/executive-finance?year=2026').status_code==401
    assert client.get('/api/v5/executive-finance?year=2026&unit_id=invalid',headers=h).status_code==404
