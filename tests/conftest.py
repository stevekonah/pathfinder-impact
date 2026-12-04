import pytest
@pytest.fixture(autouse=True)
def legacy_compatibility(request, monkeypatch, tmp_path):
    import main
    monkeypatch.setattr(main, 'DB', str(tmp_path / 'legacy.sqlite3'))
    main.ensure_data_tables()
    if request.module.__name__.split('.')[-1] in {'test_data_management','test_portfolio','test_scaleup'}:
        monkeypatch.setenv('IMPACT_LEGACY_LOCAL','1')
    else:
        monkeypatch.delenv('IMPACT_LEGACY_LOCAL', raising=False)
