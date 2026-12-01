import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.vendor-python'));sys.path.insert(0,str(ROOT))
import pytest
from scripts.build_population import population_count,aggregate_counts,colorize_population
import numpy as np

def test_population_aggregation_preserves_published_counts_and_equal_area_density():
    result=aggregate_counts([500,1500,4500],[500,500,500],[10,22,8])
    assert result=={(0,0):32,(1,0):8}
    assert sum(result.values())==40
    assert result[(0,0)]/16==2

def test_population_zero_and_unknown_are_not_confused():
    assert population_count('–')==0
    assert population_count('0')==0
    assert population_count('123')==123
    with pytest.raises(ValueError):population_count('-1')
    with pytest.raises(ValueError):population_count('unknown')


def test_high_population_is_dark_and_low_population_is_light():
    values=np.array([[0,25,100,300,700,2000,5000,0]])
    image=colorize_population(values,np.array([[True]*7+[False]]))
    rgb=image[0,:7,:3]/255
    linear=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
    luminance=linear@np.array([.2126,.7152,.0722])
    assert np.all(np.diff(luminance)<0),'Höhere Bevölkerungsdichte muss durchgehend dunkler sein.'
    assert image[0,7,3]==0
    assert np.all(image[0,:7,3]==255)
