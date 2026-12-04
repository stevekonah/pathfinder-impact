from fastapi.testclient import TestClient
import main


def _scenario(name, country, volume):
    return {
        'project_name': name, 'country': country, 'start_year': 2025, 'end_year': 2025,
        'setup': {'comparison_pregnancy_rate': 0.44},
        'methods': [{
            'method_name': 'Condoms', 'category': 'short_term',
            'services': {'2025': volume}, 'units_per_year': 100,
            'effectiveness': 0.82
        }]
    }


def test_portfolio_aggregates_filters_and_exports(tmp_path, monkeypatch):
    monkeypatch.setattr(main, 'DB', str(tmp_path / 'portfolio.sqlite3'))
    main.ensure_data_tables()
    client = TestClient(main.app)
    for payload in [_scenario('Uganda FP', 'Uganda', 10000), _scenario('Nigeria FP', 'Nigeria', 20000)]:
        response = client.post('/api/calculate', json=payload)
        assert response.status_code == 200
    data = client.get('/api/portfolio').json()
    assert data['scenario_count'] == 2
    assert data['country_count'] == 2
    assert len(data['regions']) == 2
    assert data['totals']['pregnancies_averted'] > 0
    assert data['methods'][0]['method'] == 'Condoms'
    filtered = client.get('/api/portfolio?country=Uganda').json()
    assert filtered['scenario_count'] == 1
    assert filtered['records'][0]['country'] == 'Uganda'
    exported = client.get('/api/portfolio/export')
    assert exported.status_code == 200
    assert 'spreadsheetml' in exported.headers['content-type']
