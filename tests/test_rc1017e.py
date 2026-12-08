from fastapi.testclient import TestClient
from main import app

def test_research_assets():
    c=TestClient(app); html=c.get('/v5').text
    assert 'researchWizard' in html and '/static/research.js' in html
    assert c.get('/static/research.js').status_code==200

def test_preview_requires_auth():
    c=TestClient(app)
    assert c.post('/api/v5/abortion-health',json={'project_id':'x','year':2026,'services':1,'pac_share':0}).status_code in (401,403)
