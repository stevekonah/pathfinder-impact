from fastapi.testclient import TestClient
from main import app
from html.parser import HTMLParser

class IDs(HTMLParser):
    def __init__(self): super().__init__(); self.ids=[]
    def handle_starttag(self,tag,attrs):
        self.ids.extend(v for k,v in attrs if k=='id')

def test_guided_assets():
    c=TestClient(app); html=c.get('/v5').text; parser=IDs(); parser.feed(html)
    assert len(parser.ids)==len(set(parser.ids))
    assert all(x in parser.ids for x in ['guided','guidedProject','guidedOutput','guidedExport'])
    assert c.get('/static/guided.js').status_code==200
    assert html.count('data-guided-step=')==4
