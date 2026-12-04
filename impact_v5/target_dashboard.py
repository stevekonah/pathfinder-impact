"""Annual target monitoring; do not combine overlapping or unlike targets."""
from fastapi import APIRouter, Depends, Query
from .security import current_user, connect
from .executive import executive, KEYS
from .scope import SCOPED, allowed
router=APIRouter(prefix='/api/v5',tags=['Target dashboard'])
@router.get('/executive-targets')
def target_dashboard(year:int=Query(ge=1900,le=2200),unit_id:str='',country:str='',programme:str='',user=Depends(current_user)):
    base=executive(year=year,unit_id=unit_id,country=country,programme=programme,user=user)
    with connect() as c:
        ids=allowed(c,user); parents={r['id']:r['parent_id'] for r in c.execute('SELECT id,parent_id FROM org_units WHERE org_id=? AND active=1',(user['org_id'],)) if r['id'] in ids}
        rows=[dict(r) for r in c.execute('SELECT id,unit_id,programme,indicator,year,target,unit FROM targets WHERE org_id=? AND year=? ORDER BY programme,indicator,id',(user['org_id'],year))]
    def under(child,root):
        seen=set()
        while child in parents and child not in seen:
            if child==root:return True
            seen.add(child);child=parents[child]
        return False
    out=[]; cache={}
    for r in rows:
        uid=r['unit_id']; p=r['programme']; k=r['indicator']
        if uid not in ids or (unit_id and not under(uid,unit_id)) or (programme and p!=programme):continue
        # Country metadata filters may represent only part of a target; do not compare partial actuals.
        key=(uid,p)
        if key not in cache:cache[key]=executive(year=year,unit_id=uid,programme=p,user=user)
        d=cache[key]
        if country and not any(x['country']==country for x in d['portfolio']):continue
        partial=bool(country and any(x['country']!=country for x in d['portfolio']))
        a=d['annual'].get(k) if k in KEYS and not partial else None
        t=r['target']; pct=100*a/t if a is not None and t>0 else None
        out.append(dict(r,achievement=a,achievement_pct=pct,variance=a-t if a is not None else None,gap=max(0,t-a) if a is not None else None,status='unavailable' if a is None else 'met' if a>=t else 'below_target',selected_count=d['selected_count']))
    return dict(year=year,targets=out,counts={s:sum(r['status']==s for r in out) for s in ('met','below_target','unavailable')},note='Annual targets only; higher-is-better impact indicators. Targets are individual records, not additive. Unassigned targets excluded; no reporting selection means unavailable. Target units and reporting coverage require verification.')
