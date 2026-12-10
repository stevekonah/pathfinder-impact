import pytest
from fastapi.testclient import TestClient
from main import app
from impact_v5.quick_analysis import catalog,Input,run

def test_new_analysis_without_saved_record():
    row=next(c['row'] for c in catalog()['countries'] if c['name']=='Burkina Faso')
    p=Input(name='Test',country_row=row,year=2026,horizon='life',quantities={78:1000},services=0,pac_share=0)
    life=run(p,{})
    annual=run(p.model_copy(update={'horizon':'annual'}),{})
    assert life['results']['cyp']==3800
    assert len(life['results'])==11
    assert annual['status']=='partial_annual_estimate'
    assert annual['results']['pregnancies_averted']<life['results']['pregnancies_averted']

def test_auth():
    c=TestClient(app)
    assert c.get('/api/v5/quick-analysis/catalog').status_code in (401,403)
    assert c.post('/api/v5/quick-analysis',json={}).status_code in (401,403)
