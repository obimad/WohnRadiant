"""Detail raster spacing, bounds and encoded values without the production network."""
import sys,base64,io
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'.vendor-python'));sys.path.insert(0,str(ROOT))
import numpy as np
import pytest
from PIL import Image
from pyproj import Transformer
from scripts.detail_grid import layout,DetailGrid

def test_origins_are_aligned_100m_centres():
    project=Transformer.from_crs(4326,25832,always_xy=True)
    xx,yy,minx,maxy=layout((13.35,52.48,13.4,52.53),project)
    assert np.all(np.diff(xx,axis=1)==100)
    assert np.all(np.diff(yy,axis=0)==-100)
    assert xx[0,0]==minx+50 and yy[0,0]==maxy-50
    assert np.all(xx%100==50) and np.all(yy%100==50)

@pytest.mark.parametrize('bounds',[(13,52,13,53),(float('nan'),52,14,53),(3,45,18,57),(13,52,14),(6,47,15,55)])
def test_invalid_or_oversized_windows_are_bounded(bounds):
    with pytest.raises(ValueError):layout(bounds,Transformer.from_crs(4326,25832,always_xy=True))

def test_numeric_detail_keeps_metres_unknown_and_outside_separate():
    grid=object.__new__(DetailGrid)
    grid.routes=type('Routes',(),{'fields':lambda self,category:(np.array([15.,0.,np.inf]),None)})()
    grid.sample=lambda region,bounds:{'nodes':np.array([[[0,0],[1,1],[2,2]]]),'connectors':np.array([[[0.,np.inf],[np.inf,np.inf],[0.,np.inf]]]),'ix':np.array([[0,1,2]]),'iy':np.array([[0,0,0]]),'inside':np.array([[True,True,False]]),'coordinates':[[13,53],[14,53],[14,52],[13,52]],'width':3,'height':1,'cells':3}
    result=grid.query('DE-BB',(13,52,14,53),['gp'],'values')
    rgba=np.array(Image.open(io.BytesIO(base64.b64decode(result['images']['gp'].split(',')[1]))))
    assert result['step_m']==100
    assert int(rgba[0,0,0])*65536+int(rgba[0,0,1])*256+int(rgba[0,0,2])==1000
    assert list(rgba[0,:,3])==[255,128,0]
    with pytest.raises(ValueError):grid.query('DE-BB',(13,52,14,53),['unknown'])
