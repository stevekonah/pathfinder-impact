import json, uuid
from fastapi.testclient import TestClient
from openpyxl import Workbook
from main import app

client = TestClient(app)

def profile(country, value=0.4):
    return {
        'scope':'country','country':country,'profile_name':f'{country} reference profile',
        'actor':'Automated test','change_note':'Test profile',
        'data':[{'key':'comparison_pregnancy_rate','value':value,'unit':'proportion',
                 'reference_year':'2025','source':'Automated test source'}]
    }

def test_profile_draft_approval_and_active_retrieval():
    country='QA-'+uuid.uuid4().hex[:8]
    r=client.post('/api/data/profiles',json=profile(country)); assert r.status_code==200
    pid=r.json()['id']; assert r.json()['status']=='draft'
    assert not any(x['scope']=='country' for x in client.get('/api/data/active',params={'country':country}).json())
    r=client.post(f'/api/data/profiles/{pid}/approve',json={'actor':'QA approver'}); assert r.status_code==200
    active=client.get('/api/data/active',params={'country':country}).json()
    assert any(x['id']==pid and x['scope']=='country' for x in active)

def test_approved_profile_is_applied_and_version_snapshotted():
    country='QA-'+uuid.uuid4().hex[:8]
    r=client.post('/api/data/profiles',json=profile(country,0.41)); assert r.status_code==200
    pid=r.json()['id']; assert client.post(f'/api/data/profiles/{pid}/approve',json={'actor':'QA'}).status_code==200
    scenario=json.load(open('examples/example_scenario.json')); scenario['country']=country
    scenario['start_year']=2024; scenario['end_year']=2024
    for m in scenario['methods']: m['services']={'2024':m['services']['2024']}
    result=client.post('/api/calculate',json=scenario); assert result.status_code==200, result.text
    data=result.json(); assert data['secondary_data_profiles'][0]['profile_id']==pid
    saved=client.get('/api/projects/'+data['project']['id']).json()
    assert saved['input']['setup']['comparison_pregnancy_rate']==0.41

def test_profile_export_and_dictionary():
    country='QA-'+uuid.uuid4().hex[:8]
    r=client.post('/api/data/profiles',json=profile(country)); assert r.status_code==200
    pid=r.json()['id']
    assert client.get(f'/api/data/profiles/{pid}/export').status_code==200
    assert len(client.get('/api/data/dictionary').json()['keys'])>=15

def test_excel_import_skips_blank_template_rows():
    wb=Workbook(); ws=wb.active; ws.title='Secondary Data'
    ws.append(['scope','country','profile_name','key','value','unit','reference_year','source','effective_date','notes','method_name'])
    ws.append(['country','ImportTest','Imported','comparison_pregnancy_rate',0.42,'proportion',2025,'Test source','','',''])
    ws.append(['country','ImportTest','Imported','abortion_share','','proportion','','','','',''])
    import io
    stream=io.BytesIO(); wb.save(stream); stream.seek(0)
    r=client.post('/api/data/import',files={'file':('test.xlsx',stream.getvalue(),'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')})
    assert r.status_code==200, r.text
    assert r.json()['groups'][0]['row_count']==1

def test_method_profile_auto_applies_by_method_name():
    r=client.post('/api/data/profiles',json={
        'scope':'method','country':'','profile_name':'QA method factors','actor':'QA',
        'data':[{'key':'cyp_factor','value':0.0769231,'unit':'CYP per service unit',
                 'reference_year':'2023','source':'QA method source','method_name':'Condoms, free'}]
    }); assert r.status_code==200, r.text
    pid=r.json()['id']; assert client.post(f'/api/data/profiles/{pid}/approve',json={'actor':'QA'}).status_code==200
    scenario=json.load(open('examples/example_scenario.json')); scenario['country']='MethodQA'
    scenario['start_year']=2024; scenario['end_year']=2024
    for m in scenario['methods']: m['services']={'2024':m['services']['2024']}
    r=client.post('/api/calculate',json=scenario); assert r.status_code==200, r.text
    saved=client.get('/api/projects/'+r.json()['project']['id']).json()['input']
    condoms=next(m for m in saved['methods'] if m['method_name']=='Condoms, free')
    assert condoms['cyp_factor']==0.0769231

def test_new_profile_version_increments_and_preserves_history():
    country='QA-'+uuid.uuid4().hex[:8]
    p=profile(country,0.40)
    first=client.post('/api/data/profiles',json=p); assert first.status_code==200
    revised={**p,'parent_id':first.json()['id'],'data':[{'key':'comparison_pregnancy_rate','value':0.43,'unit':'proportion','reference_year':'2026','source':'Updated QA source'}]}
    second=client.post('/api/data/profiles',json=revised); assert second.status_code==200
    assert second.json()['version']==2
    assert client.get('/api/data/profiles/'+first.json()['id']).json()['status']=='draft'
