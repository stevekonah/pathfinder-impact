import csv
from fastapi.testclient import TestClient
import main


def test_service_template_and_bulk_import():
    client = TestClient(main.app)
    template = client.get('/api/templates/service-data.csv')
    assert template.status_code == 200
    assert 'method_name' in template.text.splitlines()[0]
    payload = ('project_name,country,start_year,end_year,method_name,category,year,volume\n'
               'Test,Uganda,2024,2025,Condoms,short_term,2024,1000\n'
               'Test,Uganda,2024,2025,Condoms,short_term,2025,1200\n')
    response = client.post('/api/import-services', files={'file': ('services.csv', payload, 'text/csv')})
    assert response.status_code == 200
    assert response.json()['status'] == 'validated'
    assert response.json()['valid_count'] == 2


def test_bulk_import_rejects_duplicate_method_year():
    client = TestClient(main.app)
    payload = ('method_name,category,year,volume\n'
               'Condoms,short_term,2024,1000\n'
               'Condoms,short_term,2024,1200\n')
    response = client.post('/api/import-services', files={'file': ('services.csv', payload, 'text/csv')})
    assert response.status_code == 200
    assert response.json()['status'] == 'validation_errors'
    assert any('Duplicate' in item['error'] for item in response.json()['errors'])
