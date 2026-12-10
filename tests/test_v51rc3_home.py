from pathlib import Path
from html.parser import HTMLParser
class Page(HTMLParser):
    def __init__(self):
        super().__init__(); self.ids=[]; self.actions=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'id' in a:self.ids.append(a['id'])
        if tag=='button':self.actions.append(a.get('onclick',''))
def test_home_task_routes():
    p=Page();p.feed(Path('static/v5_console.html').read_text())
    for target in ('guided','performance','planner'):
        assert p.ids.count(target)==1
        assert f"homeOpen('{target}')" in p.actions
        assert any(f"tab('{target}'," in a for a in p.actions)
    assert p.ids.count('home')==1
    assert p.ids.count('homeNav')==1
    assert 'tab("home",document.getElementById("homeNav"))' in Path('static/v5_console.js').read_text()
