"""Archive every stored nonblank cell, without evaluating formulas or approving assumptions."""
import argparse, hashlib, json, math, sqlite3
from pathlib import Path
from pyxlsb import open_workbook

def extract(source, destination):
    source, destination = Path(source), Path(destination)
    temp = destination.with_suffix('.tmp')
    temp.unlink(missing_ok=True)
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    with sqlite3.connect(temp) as db, open_workbook(str(source)) as book:
        db.executescript('CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT); CREATE TABLE sheets(id INTEGER PRIMARY KEY,name TEXT UNIQUE,category TEXT,cell_count INTEGER); CREATE TABLE cells(sheet_id INTEGER,row INTEGER,col INTEGER,value TEXT,PRIMARY KEY(sheet_id,row,col)) WITHOUT ROWID;')
        db.executemany('INSERT INTO metadata VALUES (?,?)', [('source_file',source.name),('source_sha256',digest),('status','cached_unapproved')])
        for i,name in enumerate(book.sheets,1):
            category = 'national_reference' if name in {'Master List','All Country Natl Data_1','All Country Natl Data_2','Country Info_WHO','Country match for missing data'} else 'unreviewed_workbook_content'
            count=0
            with book.get_sheet(name) as sheet:
                for row in sheet.rows(sparse=True):
                    batch=[]
                    for c in row:
                        if c.v is None or c.v=='': continue
                        value=c.v if not isinstance(c.v,float) or math.isfinite(c.v) else str(c.v)
                        batch.append((i,c.r+1,c.c+1,json.dumps(value,ensure_ascii=False,allow_nan=False)))
                    db.executemany('INSERT INTO cells VALUES (?,?,?,?)',batch); count+=len(batch)
            db.execute('INSERT INTO sheets VALUES (?,?,?,?)',(i,name,category,count))
        db.commit()
    temp.replace(destination)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('source'); p.add_argument('destination'); a=p.parse_args(); extract(a.source,a.destination)
