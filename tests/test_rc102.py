from test_v5_security import client, setup_org

def test_reference_validation_and_versions(tmp_path,monkeypatch):
    h=setup_org(tmp_path,monkeypatch,'rc102')
    p={'scope':'country','country':'Burkina Faso','profile_name':'Test','data':[{'key':'comparison_pregnancy_rate','value':'NaN','unit':'proportion','source':'Test','reference_year':'2025'}]}
    url='/api/data/profiles'
    assert client.post(url,headers=h,json=p).status_code==422
    p['data'][0]['value']=0.4
    a=client.post(url,headers=h,json=p).json(); assert a['version']==1
    p['parent_id']=a['id']; p['data'][0]['value']=0.5
    b=client.post(url,headers=h,json=p).json(); assert b['version']==2
    assert client.get(url+'/'+a['id'],headers=h).json()['data'][0]['value']==0.4
    assert client.post(url+'/'+b['id']+'/submit',headers=h).status_code==200
    assert client.post(url+'/'+b['id']+'/approve',headers=h,json={}).status_code==409
    assert client.get('/api/data/active?country=Burkina Faso',headers=h).json()==[]

def test_import_preview_validation(tmp_path,monkeypatch):
    h=setup_org(tmp_path,monkeypatch,'rc102-import')
    header='scope,country,profile_name,key,value,unit,reference_year,source\n'
    row='country,Burkina Faso,Test,comparison_pregnancy_rate,0.4,proportion,2025,Source\n'
    def upload(text): return client.post('/api/data/import',headers=h,files={'file':('test.csv',text)})
    r=upload(header+row); assert r.status_code==200,r.text
    assert len(r.json()['sha256'])==64
    assert r.json()['groups'][0]['data'][0]['value']==0.4
    assert upload(header+row+row).status_code==422
    assert upload(header+row.replace('0.4','inf')).status_code==422
    assert client.get('/api/data/profiles',headers=h).json()==[]

def test_independent_review_and_method_duplicates(tmp_path,monkeypatch):
    h=setup_org(tmp_path,monkeypatch,'rc102-review')
    assert client.post('/api/v5/users',headers=h,json={'email':'review@example.org','password':'review-password-123','role':'approver'}).status_code==200
    login=client.post('/api/v5/auth/login',json={'organisation_slug':'rc102-review','email':'review@example.org','password':'review-password-123'})
    reviewer={'Authorization':'Bearer '+login.json()['access_token']}
    row={'key':'cyp_factor','value':3.8,'unit':'CYP per service unit','source':'Test','reference_year':'2025','method_name':'Implant A'}
    p={'scope':'method','country':'','profile_name':'Methods','data':[row,{**row,'method_name':'Implant B'}]}
    url='/api/data/profiles'; r=client.post(url,headers=h,json=p); assert r.status_code==200,r.text
    pid=r.json()['id']; assert client.post(url+'/'+pid+'/submit',headers=h).status_code==200
    assert client.post(url+'/'+pid+'/return',headers=reviewer).status_code==200
    p['parent_id']=pid; r=client.post(url,headers=h,json=p); assert r.status_code==200
    pid2=r.json()['id']; assert client.post(url+'/'+pid2+'/submit',headers=h).status_code==200
    assert client.post(url+'/'+pid2+'/approve',headers=reviewer,json={}).status_code==200
    assert client.get('/api/data/active',headers=h).json()[0]['id']==pid2
    assert client.get(url+'/'+pid,headers=h).json()['status']=='returned'
