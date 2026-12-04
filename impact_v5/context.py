"""Read-only country context from the retained workbook snapshot."""
import json
from functools import lru_cache
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query
from .security import current_user

router = APIRouter(prefix='/api/v5/context', dependencies=[Depends(current_user)])
SOURCE = Path(__file__).resolve().parents[1] / 'data/original_impact_26_reference_library.json'

@lru_cache(maxsize=1)
def library():
    return json.loads(SOURCE.read_text(encoding='utf-8'))

def rows(sheet):
    return library()['sheets'][sheet]['rows']

def cell(values, index):
    return values[index] if index < len(values) else None

def column(index):
    out = ''
    index += 1
    while index:
        index, rem = divmod(index-1, 26)
        out = chr(65+rem)+out
    return out

def countries():
    return sorted([{'code':int(v[1]), 'name':v[0], 'region':cell(v,5), 'subregion':cell(v,6)}
        for r in rows('Master List') if (v:=r['values']) and str(cell(v,3)).strip()=='Country' and isinstance(cell(v,1),(int,float))], key=lambda x:x['name'])

@router.get('/countries')
def list_countries(q: str = Query('', max_length=100)):
    return {'countries':[c for c in countries() if q.casefold() in c['name'].casefold() or q==str(c['code'])], 'metadata':library()['metadata'], 'status':'original_snapshot_unapproved'}

@router.get('/countries/{code}')
def country_context(code:int):
    country=next((c for c in countries() if c['code']==code),None)
    if country is None: raise HTTPException(404,'Unknown country code')
    sections=[]
    for sheet, code_col, header_rows, first in [('All Country Natl Data_1',1,[2,3,4],3),('All Country Natl Data_2',1,[2,3,4],2),('Country Info_WHO',3,[2],0),('Country match for missing data',3,[1],0)]:
        data=rows(sheet)
        headers={r['row_number']:r['values'] for r in data if r['row_number'] in header_rows}
        matches=[r for r in data if r['row_number']>max(header_rows) and cell(r['values'],code_col)==code]
        records=[]
        for r in matches:
            for i,v in enumerate(r['values']):
                if i<first or i==code_col: continue
                labels=[cell(headers.get(h,[]),i) for h in header_rows]
                if v is None and not any(x is not None for x in labels): continue
                records.append({'cell':column(i)+str(r['row_number']), 'headers':labels,'value':v,'missing':v is None or v==''})
        sections.append({'sheet':sheet,'matched_rows':len(matches),'header_rows':header_rows,'records':records})
    return {'country':country,'metadata':library()['metadata'],'status':'original_snapshot_unapproved','sections':sections}

# Separate immutable archive: never used automatically as calculation inputs.
import sqlite3
from contextlib import closing
ARCHIVE = SOURCE.parent / 'workbook_snapshot.db'

def archive_connection():
    return sqlite3.connect(ARCHIVE.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)

@router.get('/archive')
def archive_inventory():
    with closing(archive_connection()) as db:
        metadata=dict(db.execute('SELECT key,value FROM metadata'))
        return {'metadata':metadata,'sheets':[dict(zip(('id','name','category','cell_count'),r)) for r in db.execute('SELECT id,name,category,cell_count FROM sheets ORDER BY id')], 'matches_inherited_source':metadata['source_sha256']==library()['metadata']['source_sha256']}

@router.get('/archive/{sheet_id}')
def archive_cells(sheet_id:int, offset:int=Query(0,ge=0), limit:int=Query(100,ge=1,le=500)):
    with closing(archive_connection()) as db:
        sheet=db.execute('SELECT name,cell_count FROM sheets WHERE id=?',(sheet_id,)).fetchone()
        if sheet is None: raise HTTPException(404,'Unknown worksheet')
        records=[{'cell':column(c-1)+str(r),'value':json.loads(v)} for r,c,v in db.execute('SELECT row,col,value FROM cells WHERE sheet_id=? ORDER BY row,col LIMIT ? OFFSET ?',(sheet_id,limit,offset))]
        return {'sheet':sheet[0],'cell_count':sheet[1],'offset':offset,'records':records,'status':'cached_unapproved'}
