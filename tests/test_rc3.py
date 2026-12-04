from test_v5_security import client,setup_org
from io import BytesIO
from openpyxl import load_workbook

def test_approved_reporting(tmp_path,monkeypatch):
    h=setup_org(tmp_path,monkeypatch,'rc-three')
    def post(path,data):
        r=client.post('/api/v5/'+path,headers=h,json=data); assert r.status_code==200,r.text; return r.json()
    country=post('units',{'name':'Uganda','unit_type':'country'})['id']
    unit=post('units',{'name':'Programme','unit_type':'programme','parent_id':country})['id']
    child=post('units',{'name':'Project','unit_type':'project','parent_id':unit})['id']
    payload={'project_name':'test','country':'Uganda','start_year':2026,'end_year':2027,'setup':{'comparison_pregnancy_rate':0.44},'methods':[{'method_name':'Condoms','category':'short_term','services':{'2026':10000,'2027':20000},'units_per_year':100,'effectiveness':0.82}]}
    result=post('calculate',payload); sid=result['project']['id']; actual=result['annual']['2026']['pregnancies_averted']
    post('targets',dict(unit_id=unit,programme='FP',indicator='pregnancies_averted',year=2026,target=actual*2,unit='count'))
    for currency in ('USD','KES'): post('finance',dict(unit_id=unit,programme='FP',year=2026,budget=100,actual=50,commitments=0,currency=currency))
    def report(): return client.get('/api/v5/performance?year=2026',headers=h).json()
    assert report()['targets'][0]['achievement'] is None
    selection=dict(unit_id=unit,programme='FP',year=2026,scenario_id=sid)
    post('reporting-selection',selection)
    d=report(); assert d['targets'][0]['achievement_pct']==50; assert d['annual_totals']['pregnancies_averted']==actual; assert d['annual_totals']['births_averted'] is None
    assert len(d['finance'])==2; assert all(x['cost_per_pregnancies_averted']==50/actual for x in d['finance'])
    assert client.post('/api/v5/reporting-selection',headers=h,json={**selection,'unit_id':child}).status_code==409
    assert client.post('/api/v5/reporting-selection',headers=h,json={**selection,'year':2025}).status_code==400
    r=client.get('/api/v5/scenario-export/'+sid,headers=h); assert r.status_code==200; assert load_workbook(BytesIO(r.content)).active.max_row==3
    assert client.get('/api/v5/performance?year=2026').status_code==401
