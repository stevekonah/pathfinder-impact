"""Pathfinder IMPACT V4 calculation engine.

Implements transparent, input-driven pathways derived from the IMPACT 2.6
methodology paper. Missing country/method assumptions are required inputs; the
engine never substitutes invented country defaults.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
import math
from typing import Dict, List, Optional

AGE_DISCOUNTS = {15:1.0,20:1.4526,25:1.2908,30:1.1471,35:0.9592,40:0.5571,45:0.1120}

@dataclass
class MethodInput:
    method_name: str
    category: str                 # short_term | lapm | permanent
    services: Dict[int, float]
    wastage_rate: float = 0.0
    units_per_year: Optional[float] = None
    effectiveness: Optional[float] = None
    continuation: Optional[List[float]] = None  # cumulative CCR: year 0 ... duration
    duration_years: Optional[int] = None
    median_age: Optional[float] = None
    annual_survival: Optional[List[float]] = None # for permanent cohorts, by cohort age
    adopter_share: float = 1.0
    continuer_share: float = 0.0
    provider_changer_share: float = 0.0
    cyp_factor: Optional[float] = None  # CYP per adjusted service unit; workbook Single Country Set Up G76:G100

@dataclass
class Setup:
    comparison_pregnancy_rate: float = 0.44
    abortion_share: Optional[float] = None
    miscarriages_per_abortion: Optional[float] = None
    miscarriages_per_late_pregnancy: Optional[float] = None
    stillbirth_rate_per_1000: Optional[float] = None
    national_mmr_by_year: Optional[Dict[int,float]] = None
    unsafe_abortion_share: Optional[float] = None
    unsafe_abortion_mmr_ratio: Optional[float] = None
    safe_abortion_mortality_per_100000: float = 2.0
    maternal_yll_per_death: Optional[float] = None
    maternal_yld_to_yll_ratio: Optional[float] = None
    pbi_deaths_per_birth: Optional[float] = None
    pbi_yll_per_death: Optional[float] = None
    healthcare_cost_per_pregnancy: Optional[float] = None
    maternal_death_risk_by_year: Optional[Dict[int,float]] = None


def _check_share(name, x):
    if x is None or not 0 <= float(x) <= 1: raise ValueError(f"{name} must be provided in [0,1]")

def _check_nonnegative(name, x):
    if x is None or not math.isfinite(float(x)) or float(x) < 0: raise ValueError(f"{name} must be provided and non-negative")

def apply_wastage(services, wastage):
    _check_share('wastage_rate', wastage)
    _check_nonnegative('services', services)
    return float(services)*(1-float(wastage))

def short_term_users(services, wastage, units_per_year):
    _check_nonnegative('units_per_year', units_per_year)
    if units_per_year <= 0: raise ValueError('units_per_year must be greater than zero')
    return apply_wastage(services,wastage)/units_per_year

def short_term_pregnancies_averted(users, comparison_rate, effectiveness):
    _check_share('comparison_pregnancy_rate',comparison_rate); _check_share('effectiveness',effectiveness)
    return float(users)*(float(comparison_rate)-(1-float(effectiveness)))

def lapm_cohort_users(services, wastage, continuation, duration_years):
    """Average within-year users = services * mean(CCR at start/end), per methodology 3.1.2."""
    if duration_years < 1 or not continuation or len(continuation) < duration_years+1:
        raise ValueError('Continuation curve must include year 0 through method duration')
    c=[float(v) for v in continuation[:duration_years+1]]
    if any(not math.isfinite(v) or v<0 or v>1 for v in c) or any(c[i+1]>c[i] for i in range(len(c)-1)):
        raise ValueError('Continuation values must be non-increasing and within [0,1]')
    base=apply_wastage(services,wastage)
    return [base*(c[i]+c[i+1])/2 for i in range(duration_years)]

def permanent_cohort_users(services, wastage, annual_survival, median_age):
    """Female-equivalent cohort users: first-year survival applied, then annual survival;
    cohort exits when median age reaches 50. Male partner interpretation follows paper.
    """
    _check_nonnegative('median_age',median_age)
    if not 15 <= median_age < 50: raise ValueError('median_age must be in [15,50) for permanent methods')
    if not annual_survival: raise ValueError('annual_survival curve is required for permanent methods')
    if len(annual_survival) < math.ceil(50-median_age): raise ValueError('Survival curve must cover all years until age 50')
    for survival in annual_survival: _check_share('annual_survival', survival)
    base=apply_wastage(services,wastage); out=[]; users=base
    for age_idx, survival in enumerate(annual_survival):
        age=median_age+age_idx
        if age>=50: break
        _check_share('annual_survival',survival)
        users=users*float(survival)
        out.append(users)
    return out

def fertility_discount(age):
    if not math.isfinite(age) or age < 15: raise ValueError('fertility age must be finite and at least 15')
    band=max((a for a in AGE_DISCOUNTS if a<=age),default=15)
    return AGE_DISCOUNTS[band] if age < 50 else 0.0

def birth_coefficient(setup: Setup):
    a=setup.abortion_share; mpa=setup.miscarriages_per_abortion; late=setup.miscarriages_per_late_pregnancy; sb=setup.stillbirth_rate_per_1000
    for n,v in [('abortion_share',a),('miscarriages_per_abortion',mpa),('miscarriages_per_late_pregnancy',late)]: _check_nonnegative(n,v)
    _check_share('abortion_share',a)
    if sb is None or not 0<=sb<1000: raise ValueError('stillbirth_rate_per_1000 must be in [0,1000)')
    s=sb/(1000-sb)
    result=(1-a-a*mpa)/(1+late+s*late+s)
    if not 0 <= result <= 1: raise ValueError("Pregnancy outcome assumptions imply an invalid live birth share")
    return result

def maternal_death_coefficient(mmr, setup: Setup, q1):
    """Directly parameterised MMR live-birth adjustment from methodology 3.3.4.
    Requires country-year inputs. Formula structure is retained, not clinically validated here.
    """
    a=setup.abortion_share; u=setup.unsafe_abortion_share; ratio=setup.unsafe_abortion_mmr_ratio
    mpa=setup.miscarriages_per_abortion; late=setup.miscarriages_per_late_pregnancy; sb=setup.stillbirth_rate_per_1000
    for n,v in [('abortion_share',a),('unsafe_abortion_share',u),('unsafe_abortion_mmr_ratio',ratio),('miscarriages_per_abortion',mpa),('miscarriages_per_late_pregnancy',late)]: _check_nonnegative(n,v)
    _check_share('abortion_share',a); _check_share('unsafe_abortion_share',u)
    s=sb/(1000-sb); p=float(mmr)/100000
    safe=setup.safe_abortion_mortality_per_100000/100000
    # isolate live-birth component of overall MMR, then map to an unintended pregnancy
    other=(a*(1-u)*safe)+(a*u*p*ratio)+((a*mpa)+(late*(1+s))+(s))*p
    mmr_live=max(0.0,p-other)
    return mmr_live*q1 + a*u*p*ratio + a*(1-u)*safe + a*mpa*p + (q1*(1+s)*late*p)+(s*q1*p)

def run_model(setup: Setup, methods: List[MethodInput], start_year: int, end_year: int):
    if len({m.method_name for m in methods}) != len(methods): raise ValueError('Method names must be unique')
    if start_year>end_year: raise ValueError('start_year must be <= end_year')
    if end_year-start_year>50: raise ValueError("Reporting span exceeds 51 years")
    years=list(range(start_year,end_year+1)); annual={y:{'users':0.0,'pregnancies_averted':0.0,'incremental_pregnancies_averted':0.0,'cyp':0.0,'incremental_cyp':0.0} for y in years}
    lifespan={}; method_detail=[]
    for m in methods:
        if m.category not in ('short_term','lapm','permanent'): raise ValueError(f'Unsupported method category: {m.category}')
        for share_name in ('adopter_share','continuer_share','provider_changer_share'):_check_share(share_name,getattr(m,share_name))
        if sum([m.adopter_share,m.continuer_share,m.provider_changer_share])>1.000001: raise ValueError(f'Client profile shares exceed 100% for {m.method_name}')
        cohorts={}; lifetime_preg=0.0
        for y in sorted(set(years) | {int(k) for k in m.services if int(k)<start_year}):
            services=float(m.services.get(y,0) or 0)
            if m.cyp_factor is not None and y in annual:
                _check_nonnegative(f'{m.method_name}.cyp_factor',m.cyp_factor)
                annual[y]['cyp'] += apply_wastage(services,m.wastage_rate)*m.cyp_factor
                annual[y]['incremental_cyp'] += apply_wastage(services,m.wastage_rate)*m.cyp_factor*(m.adopter_share+m.continuer_share)
            if m.category=='short_term':
                if m.units_per_year is None or m.effectiveness is None: raise ValueError(f'{m.method_name}: units_per_year and effectiveness required')
                users=short_term_users(services,m.wastage_rate,m.units_per_year)
                preg=short_term_pregnancies_averted(users,setup.comparison_pregnancy_rate,m.effectiveness)
                if y in annual:
                    annual[y]['users']+=users; annual[y]['pregnancies_averted']+=preg
                    annual[y]['incremental_pregnancies_averted']+=preg*(m.adopter_share+m.continuer_share)
                cohorts[y]={'users':users,'pregnancies_averted':preg,'service_lifespan_pregnancies_averted':preg}
                lifetime_preg+=preg
            elif m.category=='lapm':
                if m.duration_years is None or m.continuation is None or m.median_age is None: raise ValueError(f'{m.method_name}: duration, continuation curve and median_age required')
                cohort_users=lapm_cohort_users(services,m.wastage_rate,m.continuation,m.duration_years)
                vals=[]
                for age_idx,users in enumerate(cohort_users):
                    yr=y+age_idx; age=m.median_age+age_idx
                    p=users*setup.comparison_pregnancy_rate*fertility_discount(age)
                    vals.append({'year':yr,'users':users,'pregnancies_averted':p})
                    if yr in annual:
                        annual[yr]['users']+=users; annual[yr]['pregnancies_averted']+=p
                        annual[yr]['incremental_pregnancies_averted']+=p*(m.adopter_share+m.continuer_share)
                    lifetime_preg+=p
                cohorts[y]=vals
            else:
                if m.median_age is None or m.annual_survival is None: raise ValueError(f'{m.method_name}: median_age and annual_survival required')
                cohort_users=permanent_cohort_users(services,m.wastage_rate,m.annual_survival,m.median_age)
                vals=[]
                for age_idx,users in enumerate(cohort_users):
                    yr=y+age_idx; age=m.median_age+age_idx
                    p=users*setup.comparison_pregnancy_rate*fertility_discount(age)
                    vals.append({'year':yr,'users':users,'pregnancies_averted':p})
                    if yr in annual:
                        annual[yr]['users']+=users; annual[yr]['pregnancies_averted']+=p
                        annual[yr]['incremental_pregnancies_averted']+=p*(m.adopter_share+m.continuer_share)
                    lifetime_preg+=p
                cohorts[y]=vals
        lifespan[m.method_name]=cohorts
        method_detail.append({'method_name':m.method_name,'category':m.category,'cohorts':cohorts,'service_lifespan_pregnancies_averted':lifetime_preg})
    # Downstream outcomes require full, explicit assumption set. Never fabricate blanks.
    for key in ('maternal_yll_per_death','maternal_yld_to_yll_ratio','pbi_deaths_per_birth','pbi_yll_per_death','safe_abortion_mortality_per_100000'):
        value=getattr(setup,key)
        if value is not None: _check_nonnegative(key,value)
    outcomes_status='not_calculated'
    if all(getattr(setup,k) is not None for k in ['abortion_share','miscarriages_per_abortion','miscarriages_per_late_pregnancy','stillbirth_rate_per_1000','national_mmr_by_year']):
        q1=birth_coefficient(setup); outcomes_status='calculated'
        for y,row in annual.items():
            row['births_averted']=row['pregnancies_averted']*q1
            row['incremental_births_averted']=row['incremental_pregnancies_averted']*q1
            mmr=setup.national_mmr_by_year.get(y)
            if mmr is not None:
                coeff=maternal_death_coefficient(mmr,setup,q1)
                row['maternal_deaths_averted']=row['pregnancies_averted']*coeff
                row['incremental_maternal_deaths_averted']=row['incremental_pregnancies_averted']*coeff
                if setup.maternal_yll_per_death is not None and setup.maternal_yld_to_yll_ratio is not None:
                    yll=row['maternal_deaths_averted']*setup.maternal_yll_per_death; yld=yll*setup.maternal_yld_to_yll_ratio
                    row['maternal_yll']=yll; row['maternal_yld']=yld
                if setup.pbi_deaths_per_birth is not None and setup.pbi_yll_per_death is not None:
                    pbi=row['births_averted']*setup.pbi_deaths_per_birth
                    row['pbi_deaths_averted']=pbi; row['pbi_dalys_averted']=pbi*setup.pbi_yll_per_death
                if 'maternal_yll' in row and 'maternal_yld' in row and 'pbi_dalys_averted' in row:
                    row['total_dalys_averted']=row['maternal_yll']+row['maternal_yld']+row['pbi_dalys_averted']
    # Aggregate by provision year, not calendar year; never mix the two horizons.
    lifetime={y:{'pregnancies_averted':0.0,'cyp':annual[y]['cyp']} for y in years}
    for method in method_detail:
        for y,cohort in method['cohorts'].items():
            if y not in lifetime: continue
            lifetime[y]['pregnancies_averted'] += (sum(v['pregnancies_averted'] for v in cohort) if isinstance(cohort,list) else cohort['pregnancies_averted'])
    for y,row in lifetime.items():
        if setup.maternal_death_risk_by_year is not None:
            contributions = []
            for method in method_detail:
                cohort = method["cohorts"][y]
                contributions.extend(cohort if isinstance(cohort,list) else [dict(year=y,pregnancies_averted=cohort["pregnancies_averted"])])
            if all(v["year"] in setup.maternal_death_risk_by_year for v in contributions):
                for v in contributions: _check_share("maternal death risk",setup.maternal_death_risk_by_year[v["year"]])
                row["maternal_deaths_averted"] = sum(v["pregnancies_averted"]*setup.maternal_death_risk_by_year[v["year"]] for v in contributions)
                if setup.maternal_yll_per_death is not None and setup.maternal_yld_to_yll_ratio is not None:
                    row["maternal_dalys_averted"] = row["maternal_deaths_averted"]*setup.maternal_yll_per_death*(1+setup.maternal_yld_to_yll_ratio)
        p=row['pregnancies_averted']
        if setup.abortion_share is not None:
            _check_share('abortion_share',setup.abortion_share)
            row['abortions_averted']=p*setup.abortion_share
            if setup.unsafe_abortion_share is not None:
                _check_share('unsafe_abortion_share',setup.unsafe_abortion_share)
                row['unsafe_abortions_averted']=row['abortions_averted']*setup.unsafe_abortion_share
                row['safe_abortions_averted']=row['abortions_averted']-row['unsafe_abortions_averted']
        if all(getattr(setup,k) is not None for k in ('abortion_share','miscarriages_per_abortion','miscarriages_per_late_pregnancy','stillbirth_rate_per_1000')):
            row['births_averted']=p*birth_coefficient(setup)
            if setup.pbi_deaths_per_birth is not None:
                row['child_deaths_averted']=row['births_averted']*setup.pbi_deaths_per_birth
                if setup.pbi_yll_per_death is not None:
                    row['child_dalys_averted']=row['child_deaths_averted']*setup.pbi_yll_per_death
        if 'maternal_dalys_averted' in row and 'child_dalys_averted' in row:
            row['total_dalys_averted']=row['maternal_dalys_averted']+row['child_dalys_averted']
        if setup.healthcare_cost_per_pregnancy is not None:
            _check_nonnegative('healthcare_cost_per_pregnancy',setup.healthcare_cost_per_pregnancy)
            row['healthcare_costs_saved']=p*setup.healthcare_cost_per_pregnancy
    return {'lifetime_by_provision_year':lifetime,'years':years,'annual':annual,'service_lifespan':lifespan,'methods':method_detail,'outcomes_status':outcomes_status,
            'notes':['Annual results sum cohort activity occurring in each calendar year.','Service-lifespan results sum impacts generated by a service-provision cohort across its protected duration.','Do not add annual and service-lifespan totals together.','Incremental profile currently applies adopters + continuers; provider changers are excluded in line with the documented IMPACT organisation-mode convention.','Maternal deaths and DALYs are returned only when their full required country-year assumptions are supplied.']}
