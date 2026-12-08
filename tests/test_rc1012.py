from test_v5_security import client,setup_org

def test_geography(tmp_path,monkeypatch):
    h=setup_org(tmp_path,monkeypatch,'geo')
    def post(path,data):
        r=client.post('/api/v5/'+path,headers=h,json=data); assert r.status_code==200,r.text; return r.json()
    c=post('units',dict(name='Kenya',unit_type='country'))['id']; u=post('units',dict(name='FP',unit_type='programme',parent_id=c))['id']
    sid=post('calculate',dict(project_name='FP',country='Kenya',start_year=2026,end_year=2026,setup={'comparison_pregnancy_rate':.44},methods=[dict(method_name='Pills',category='short_term',services={'2026':1300},units_per_year=13,effectiveness=.91)]))['project']['id']
    post('reporting-selection',dict(unit_id=u,programme='FP',year=2026,scenario_id=sid))
    url='/api/v5/spatial-portfolio?year=2026'
    assert client.get(url).status_code==401
    r=client.get(url,headers=h); assert r.status_code==200,r.text; assert r.json()['unmapped']==1
    loc='/api/v5/spatial-portfolio/locations/'+u
    assert client.put(loc,headers=h,json=dict(latitude=91,longitude=36,source='Survey')).status_code==422
    assert client.put(loc,headers=h,json=dict(latitude=-1,longitude=36,source='Survey')).status_code==200
    d=client.get(url,headers=h).json(); assert d['mapped']==1 and d['rows'][0]['location']['latitude']==-1
    assert client.get(url+'&country=Uganda',headers=h).json()['rows']==[]
    assert 'Survey' in client.get('/api/v5/spatial-portfolio/export?year=2026',headers=h).text
    assert client.put('/api/v5/spatial-portfolio/locations/unknown',headers=h,json=dict(latitude=0,longitude=0,source='Survey')).status_code==404
