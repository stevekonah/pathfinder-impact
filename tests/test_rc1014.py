from test_v5_security import client,setup_org

def test_security_headers_and_password_limit(tmp_path,monkeypatch):
    h=setup_org(tmp_path,monkeypatch,'hardening')
    r=client.get('/api/v5/me',headers=h)
    assert r.headers['cache-control']=='no-store'
    assert r.headers['x-frame-options']=='DENY'
    assert r.headers['x-content-type-options']=='nosniff'
    assert client.post('/api/v5/auth/login',json=dict(organisation_slug='hardening',email='admin@example.org',password='x'*1025)).status_code==422
    assert client.post('/api/v5/auth/logout',headers=h).status_code==200
    assert client.get('/api/v5/me',headers=h).status_code==401
