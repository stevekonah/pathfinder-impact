"""Offline maintenance backup; stop application writes for a consistent multi-file set."""
import hashlib,json,sqlite3,os
from pathlib import Path
from datetime import datetime,timezone

def backup(source, destination):
    source=Path(source).resolve(); destination=Path(destination).resolve()
    if not source.is_file(): raise FileNotFoundError(source)
    destination.mkdir(mode=0o700,parents=True,exist_ok=False)
    records=[]
    for path in [source,*sorted(source.parent.glob(source.name+'.profiles-*.sqlite3'))]:
        target=destination/path.name
        fd=os.open(target,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600); os.close(fd)
        with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as a, sqlite3.connect(target) as b:
            a.backup(b)
            if b.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise ValueError('Integrity check failed')
        records.append({'file':target.name,'sha256':hashlib.sha256(target.read_bytes()).hexdigest()})
    (destination/'manifest.json').write_text(json.dumps({'created':datetime.now(timezone.utc).isoformat(),'files':records},indent=2))
    return records

def restore(source,destination):
    source=Path(source); destination=Path(destination)
    records=json.loads((source/'manifest.json').read_text())['files']
    for r in records:
        name=r['file']
        if Path(name).name!=name or not name.endswith('.sqlite3'): raise ValueError('Invalid filename')
        if hashlib.sha256((source/name).read_bytes()).hexdigest()!=r['sha256']: raise ValueError('Checksum mismatch')
        with sqlite3.connect((source/name).resolve().as_uri()+'?mode=ro',uri=True) as c:
            if c.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise ValueError('Invalid database')
    destination.mkdir(mode=0o700,parents=True,exist_ok=False)
    for r in records:
        target=destination/r['file']; fd=os.open(target,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        with os.fdopen(fd,'wb') as f: f.write((source/r['file']).read_bytes())
    return records

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['backup','restore']); p.add_argument('source'); p.add_argument('destination'); a=p.parse_args()
    print(json.dumps((backup if a.action=='backup' else restore)(a.source,a.destination),indent=2))
