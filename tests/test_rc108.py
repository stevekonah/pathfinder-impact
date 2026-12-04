import json
from pathlib import Path
from impact_v4.engine import Setup,MethodInput,run_model

def test_healthcare_cost_coefficient():
    r=run_model(Setup(comparison_pregnancy_rate=.44,healthcare_cost_per_pregnancy=48.25914639718899),[MethodInput('Pills','short_term',{2026:1300},units_per_year=13,effectiveness=.91)],2026,2026)['lifetime_by_provision_year'][2026]
    assert abs(r['healthcare_costs_saved']-35*48.25914639718899)<1e-8

def test_benchmark_report():
    report=json.loads((Path(__file__).parents[1]/'docs/RC10.8_BF001.json').read_text())
    assert len(report['checks'])==11 and all(x['status']=='pass' for x in report['checks'])
