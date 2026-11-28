import json,uuid,re
import numpy as np
from rasterio.features import shapes
from rasterio.warp import transform_geom
from shapely.geometry import shape
from .config import DATA_DIR
def mask_to_geojson(mask,profile,disaster_type,min_area=400):
    features=[]
    for geom,value in shapes(mask.astype(np.uint8),mask=mask==1,transform=profile['transform']):
        area=shape(geom).area
        if value!=1 or area<min_area: continue
        features.append({'type':'Feature','geometry':transform_geom(profile['crs'],'EPSG:4326',geom),'properties':{'disaster':disaster_type,'area_m2':round(area,2),'risk':0.5 if disaster_type=='unknown' else 1.0,'status':'unknown' if disaster_type=='unknown' else 'suspected'}})
    return {'type':'FeatureCollection','features':features}
def save_geojson(geojson):
    name=f'risk_{uuid.uuid4().hex}.geojson'
    (DATA_DIR/name).write_text(json.dumps(geojson),encoding='utf-8'); return name
def load_geojson(filename):
    if not re.fullmatch(r'risk_[a-f0-9]{32}\.geojson',filename): raise ValueError('Invalid filename')
    return json.loads((DATA_DIR/filename).read_text(encoding='utf-8'))
