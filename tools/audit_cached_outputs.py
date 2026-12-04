"""Inventory cached method-level outputs; zero-only data cannot establish parity."""
import sys,json,hashlib
from pathlib import Path
from pyxlsb import open_workbook
SHEETS=['Total CYPs','Total User Numbers','Total Preg Averted','Total Births Averted','Total Maternal Deaths Aver_FP','Total DALYs Averted_FP']
p=Path(sys.argv[1]); report={'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'scope':'Rows 5-30, columns B:AF, cached values only; no recalculation or equivalence claim','sheets':[]}
with open_workbook(str(p)) as w:
 for name in SHEETS:
  count=nonzero=0
  with w.get_sheet(name) as s:
   for row in s.rows(sparse=True):
    for c in row:
     if 4<=c.r<=29 and 1<=c.c<=31 and type(c.v) in (int,float):
      count+=1;nonzero+=c.v!=0
  report['sheets'].append({'sheet':name,'numeric_cells':count,'nonzero_cells':nonzero})
print(json.dumps(report,indent=2))
