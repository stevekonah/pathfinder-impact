"""Integrated service-lifespan research engine. No writes to approved results."""
from contextlib import closing
from fastapi import APIRouter,Depends,HTTPException
from .security import require
from .scientific_preview import Preview,combined_unsafe
from .cost_engine import estimate as costs, archived_row, country_code, scenario_inputs
from .context import archive_connection
from .mortality_preview import project_mmr,risk
from .survival_preview import reconstruct
from .abortion_health import estimate as abortion_health
from impact_v4.engine import Setup,MethodInput,run_model,birth_coefficient
router=APIRouter(prefix='/api/v5/unified-preview')

def calculate(p,year,services,pac_share,context=None,impact_year=None):
    # Optional calendar-year slice of the same provision cohort.
    code=country_code(p); params=(context or {}).get('parameters',{}); setup=Setup(**{**p['setup'],**{k:v for k,v in params.items() if k in Setup.__dataclass_fields__}}); methods=[]
    with closing(archive_connection()) as db:
        v=archived_row(db,'All Country Natl Data_1',p['fy26_source']['reference_country_row'])
    for raw in p['methods']:
        m=MethodInput(**raw); m.services={int(y):n for y,n in m.services.items()}; methods.append(m)
    # Calculate FP using existing method parameters, then replace permanent cohorts with archived survival.
    setup.national_mmr_by_year=None; setup.maternal_death_risk_by_year=None
    r=run_model(setup,methods,year,year); by_year={}; detail=[]
    for m,d in zip(methods,r['methods']):
        n=m.services.get(year,0)*(1-m.wastage_rate)
        if m.category=='permanent' and n:
            rows=reconstruct(code,year,n,1-m.effectiveness)['rows']
            # Survival helper uses default 44%; respect scenario comparison rate.
            from impact_v4.engine import fertility_discount
            for x in rows: x['pregnancies_averted']=x['users']*(setup.comparison_pregnancy_rate*fertility_discount(x['age'])-(1-m.effectiveness))
        else:
            cohort=d['cohorts'][year]; rows=cohort if isinstance(cohort,list) else [dict(year=year,**cohort)]
        if impact_year is not None: rows=[x for x in rows if x['year']==impact_year]
        for x in rows: by_year[x['year']]=by_year.get(x['year'],0)+x['pregnancies_averted']
        detail.append(dict(method=m.method_name,rows=rows))
    trend=project_mmr(params.get("mmr_2015",v[83]),params.get("mmr_2020",v[84])); fp_deaths=sum(n*risk(trend[y],params.get("abortion_ratio",v[259]),setup.abortion_share,setup.unsafe_abortion_share,setup.unsafe_abortion_mmr_ratio,setup.stillbirth_rate_per_1000,setup.miscarriages_per_abortion,setup.miscarriages_per_late_pregnancy) for y,n in by_year.items() if n)
    upa=sum(by_year.values()); births=upa*birth_coefficient(setup); abortions=upa*setup.abortion_share
    if impact_year is not None and impact_year!=year: services=0
    a=combined_unsafe(abortions,services,pac_share,setup.unsafe_abortion_share)
    health=abortion_health(services,pac_share,setup.unsafe_abortion_share,params.get("sac_fatality",v[258]),params.get("sac_yll",v[255]),params.get("sac_yld_ratio",v[253])); cost=costs(code,upa,births,a['fp_unsafe'],a['sac_unsafe'],setup.stillbirth_rate_per_1000)
    maternal_dalys=fp_deaths*setup.maternal_yll_per_death*(1+setup.maternal_yld_to_yll_ratio)+health['total_maternal_dalys_averted']; child=births*setup.pbi_deaths_per_birth; child_dalys=child*setup.pbi_yll_per_death
    return dict(status='experimental_preview',year=year,results=dict(cyp=r['annual'][year]['cyp'] if impact_year is None or impact_year==year else 0,pregnancies_averted=upa,births_averted=births,abortions_averted=abortions,unsafe_abortions_averted=a['total_unsafe'],maternal_deaths_averted=fp_deaths+health['total_maternal_deaths_averted'],child_deaths_averted=child,maternal_dalys_averted=maternal_dalys,child_dalys_averted=child_dalys,total_dalys_averted=maternal_dalys+child_dalys,healthcare_costs_saved=cost['healthcare_costs_saved']),methods=detail,allocation=a,costs=cost,abortion_health=health,reference=dict(country_code=code,setup=vars(setup),context_version=context,country_row=p['fy26_source']['reference_country_row']),notes=('Calendar-year cohort slice. ' if impact_year is not None else 'Service lifespan total. ')+'  Archive, saved assumptions and optional contextual overrides; no approved records changed. Survival interpolation, SDM and cost formula parity pending.')

class UnifiedRequest(Preview):
    context_version_id:str|None=None
    profile_id:str|None=None

@router.post('')
def preview(data:UnifiedRequest,user=Depends(require('org_admin','mel_officer','approver'))):
    p,_=scenario_inputs(data.project_id,user)
    try:
        from .context_versions import resolve
        if data.profile_id: raise HTTPException(422,"Select a contextual version, not a SAC/PAC-only profile")
        context=resolve(data.context_version_id,user,country_code(p)) if data.context_version_id else None
        return calculate(p,data.year,data.services,data.pac_share,context)
    except (KeyError,TypeError,ValueError) as e: raise HTTPException(422,str(e))


def annual_calculate(p,year,services,pac_share,context=None):
    """Sum calendar-year slices of all recorded cohorts; never certify missing history."""
    years=sorted({int(y) for m in p['methods'] for y in m['services'] if int(y)<=year}|{year})
    slices=[calculate(p,y,services if y==year else 0,pac_share,context,impact_year=year) for y in years]
    totals={k:sum(s['results'][k] for s in slices) for k in slices[0]['results']}
    return dict(status='partial_annual_estimate',year=year,results=totals,provision_years=years,cohorts=slices,notes='Recorded cohorts only; historical completeness is not certified. CYP is provision-year protection, not active user-years.')

@router.post('/annual')
def annual_preview(data:UnifiedRequest,user=Depends(require('org_admin','mel_officer','approver'))):
    p,_=scenario_inputs(data.project_id,user)
    try:
        from .context_versions import resolve
        if data.profile_id: raise HTTPException(422,'Select a contextual version')
        context=resolve(data.context_version_id,user,country_code(p)) if data.context_version_id else None
        return annual_calculate(p,data.year,data.services,data.pac_share,context)
    except (KeyError,TypeError,ValueError) as e: raise HTTPException(422,str(e))
