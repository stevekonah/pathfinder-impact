"""Read-only SAC/PAC impact preview, MSI methodology sections 7.3 and 8.3."""
import math,json
from contextlib import closing
from fastapi import APIRouter,Depends,HTTPException
from .security import require,connect
from .context import archive_connection
from .scientific_preview import Preview,combined_unsafe
router=APIRouter(prefix='/api/v5/abortion-health')
def estimate(services,pac_share,unsafe_share,fatality,yll,yld_ratio):
    a=combined_unsafe(0,services,pac_share,unsafe_share)
    if not all(math.isfinite(v) and v>=0 for v in (fatality,yll,yld_ratio)) or fatality>100000: raise ValueError('Invalid mortality or DALY assumptions')
    out={}
    for key,count in [('sac',a['sac_unsafe']),('pac',a['pac_services'])]:
        deaths=count*fatality/100000
        out[key]={'maternal_deaths_averted':deaths,'maternal_yll':deaths*yll,'maternal_yld':deaths*yll*yld_ratio,'maternal_dalys_averted':deaths*yll*(1+yld_ratio)}
    return {'allocation':a,'pathways':out,'total_maternal_deaths_averted':sum(v['maternal_deaths_averted'] for v in out.values()),'total_maternal_dalys_averted':sum(v['maternal_dalys_averted'] for v in out.values())}
class HealthPreview(Preview):
    profile_id:str|None=None

@router.post('')
def preview(data:HealthPreview,user=Depends(require('org_admin','mel_officer','approver'))):
    with closing(connect()) as c:
        row=c.execute('select payload from v5_projects where id=? and org_id=?',(data.project_id,user['org_id'])).fetchone()
    if not row: raise HTTPException(404,'Scenario not found')
    try:
        p=json.loads(row[0]); ref=p['fy26_source']['reference_country_row']
        with closing(archive_connection()) as c:
            v={k:json.loads(x) for k,x in c.execute("select col,value from cells join sheets on sheet_id=id where name='All Country Natl Data_1' and row=? and col in (253,255,258,279)",(ref,))}
        reference={'sheet':'All Country Natl Data_1','row':ref,'columns':v}
        if data.profile_id:
            from .research_profiles import ensure
            with closing(connect()) as c, c:
                ensure(c); profile=c.execute('SELECT parameters,version,source FROM research_profiles WHERE id=? AND org_id=?',(data.profile_id,user['org_id'])).fetchone()
            if not profile: raise HTTPException(404,'Research profile not found')
            q=json.loads(profile[0]); v={279:q['unsafe_share'],258:q['fatality'],255:q['yll'],253:q['yld_ratio']}
            reference={'profile_id':data.profile_id,'version':profile[1],'source':profile[2],'parameters':q}
        result=estimate(data.services,data.pac_share,v[279],v[258],v[255],v[253])
    except (KeyError,TypeError,ValueError) as e: raise HTTPException(422,'Missing or invalid archived parameters: '+str(e))
    return {'status':'experimental_preview','results':result,'reference':reference,'notes':'SAC/PAC only; fixed archived case fatality, not FP mortality. Costs not included. No saved results changed.'}
