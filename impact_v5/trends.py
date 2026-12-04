"""Historical reporting with explicit matched coverage and missing values."""
from fastapi import APIRouter, Depends, Query
from .security import current_user
from .executive import executive, KEYS
router=APIRouter(prefix='/api/v5',tags=['Trends'])
@router.get('/executive-trends')
def trends(year:int=Query(ge=1904,le=2200),unit_id:str='',country:str='',programme:str='',user=Depends(current_user)):
    history=[executive(year=y,unit_id=unit_id,country=country,programme=programme,user=user) for y in range(year-4,year+1)]
    points=[]
    for d in history:
        mix=d['method_contribution']; denominator=sum(v for _,v in mix)
        points.append(dict(year=d['year'],annual=d['annual'],lifetime=d['lifetime'],selected_count=d['selected_count'],method_mix=[dict(method=k,value=v,share_pct=100*v/denominator if denominator>0 and all(x>=0 for _,x in mix) else None) for k,v in mix]))
    a,b=history[-2:]; coverage=lambda d:{(r['unit_id'],r['programme'],r['country']) for r in d['portfolio']}
    matched=bool(coverage(a)) and coverage(a)==coverage(b)
    changes={}
    for k in KEYS:
        x,y=a['annual'][k],b['annual'][k]
        changes[k]=dict(delta=y-x if matched and x is not None and y is not None else None,pct=100*(y-x)/x if matched and x not in (None,0) and y is not None else None)
    return dict(points=points,matched_coverage=matched,annual_change=changes,note='Five reporting years; changes suppressed when reporting units differ. Matching coverage does not establish identical assumptions. Method shares describe provision-year lifetime pregnancies averted, not contraceptive prevalence.')
