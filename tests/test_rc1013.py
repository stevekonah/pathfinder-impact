from pathlib import Path
from html.parser import HTMLParser
from test_v5_security import client
class IDs(HTMLParser):
    def __init__(self): super().__init__(); self.ids=[]
    def handle_starttag(self,tag,attrs):
        self.ids.extend(v for k,v in attrs if k=='id')
def test_enterprise_controls_and_assets():
    root=Path(__file__).resolve().parents[1]/'static'; p=IDs(); p.feed((root/'v5_console.html').read_text()); assert len(p.ids)==len(set(p.ids))
    assert {'mainContent','sensitivitySource','sensitivityRun','sensitivityTable','geoPlot','scopeGeoPlot'}<=set(p.ids)
    for name in ('enterprise.css','sensitivity.js','spatial.js'):
        assert client.get('/static/'+name).status_code==200
