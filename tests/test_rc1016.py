from tools.fy26_seed import prepare
from openpyxl import Workbook

def test_fy26_mapping(tmp_path):
    w=Workbook(); s=w.active; s.append(['Organization','Period','Region','Country','Project','Female Sterilisation','Male Sterilisation','Implants- 5 year']);s.append(['Pathfinder International','July 2025 - June 2026','Africa','Burkina Faso','Test',0,0,100]); p=tmp_path/'test.xlsx';w.save(p)
    rows=prepare(p); assert len(rows)==1; assert rows[0]['result']['annual'][2026]['cyp']==380
    assert rows[0]['payload']['setup']['national_mmr_by_year']=={2026:264}
