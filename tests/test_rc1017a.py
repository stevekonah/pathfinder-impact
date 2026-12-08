import pytest
from impact_v5.scientific_preview import combined_unsafe

def test_combined_default():
    assert combined_unsafe(100,50,0,.8)['total_unsafe']==120

def test_all_pac():
    assert combined_unsafe(100,50,1,.8)['total_unsafe']==80

def test_mixed():
    r=combined_unsafe(100,50,.4,.8)
    assert r['total_unsafe']==104 and r['pac_services']==20

@pytest.mark.parametrize('args',[(100,-1,0,.8),(100,50,1.1,.8),(100,50,0,float('nan'))])
def test_invalid(args):
    with pytest.raises(ValueError): combined_unsafe(*args)
