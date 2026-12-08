"""Initialise private FY26 UAT once, then launch the application."""
import os, sqlite3, tempfile, shutil, hashlib, secrets
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def initialise():
    legacy=Path(os.environ.get('IMPACT_V5_DB', str(ROOT/'data/impact_v5.sqlite3'))).resolve()
    target=Path(os.environ.get('IMPACT_UAT_DB', str(legacy.parent/'impact_fy26_uat.sqlite3'))).resolve()
    os.environ['IMPACT_V5_DB']=str(target)
    os.environ['IMPACT_UAT_DB']=str(target)
    if target.exists():
        with sqlite3.connect(f'file:{target}?mode=ro', uri=True) as c:
            if not c.execute("select 1 from organisations where slug='pathfinder-fy26-uat'").fetchone():
                raise RuntimeError('Existing UAT database has no FY26 organisation; choose a new IMPACT_UAT_DB path.')
        return target
    password=os.environ.get('IMPACT_UAT_PASSWORD','')
    if not 12 <= len(password) <= 1024: raise RuntimeError('Set IMPACT_UAT_PASSWORD (12 or more characters) before first launch.')
    target.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=target.parent); os.close(fd)
    try:
        shutil.copyfile(ROOT/'private_seed/fy26.sqlite3',tmp)
        salt=secrets.token_bytes(16); digest=hashlib.pbkdf2_hmac('sha256',password.encode(),salt,310000)
        with sqlite3.connect(tmp) as c:
            c.execute('update users set password_hash=? where id=?',('pbkdf2_sha256$310000$'+salt.hex()+'$'+digest.hex(),'fy26-admin'))
            if c.execute('pragma integrity_check').fetchone()[0]!='ok': raise RuntimeError('Seed integrity failure')
        try: os.link(tmp,target)
        except FileExistsError: pass
    finally: os.unlink(tmp)
    return target

if __name__=='__main__':
    initialise()
    import uvicorn
    uvicorn.run('main:app',host='0.0.0.0',port=int(os.environ.get('PORT','8000')))
