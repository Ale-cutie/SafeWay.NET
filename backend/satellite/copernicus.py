import uuid
import numpy as np
import rasterio
from rasterio.transform import from_bounds
from pyproj import Transformer
from sentinelhub import BBox, CRS, DataCollection, MimeType, SentinelHubRequest, MosaickingOrder, bbox_to_dimensions
from .config import get_config, DATA_DIR
EVALSCRIPT = '''//VERSION=3
function setup(){return {input:[{bands:["B02","B03","B04","B08","B12","SCL","dataMask"]}],output:{bands:7,sampleType:"FLOAT32"}};}
function evaluatePixel(s){return [s.B02,s.B03,s.B04,s.B08,s.B12,s.SCL,s.dataMask];}'''
def create_bbox(latitude, longitude, radius_km=5):
    zone = min(60, int((longitude+180)/6)+1)
    epsg = (32600 if latitude>=0 else 32700)+zone
    x,y = Transformer.from_crs(4326,epsg,always_xy=True).transform(longitude,latitude)
    r=radius_km*1000
    return BBox((x-r,y-r,x+r,y+r),crs=CRS(epsg))
def download_image(latitude,longitude,start_date,end_date,radius_km=5,resolution=10):
    c=get_config(); bbox=create_bbox(latitude,longitude,radius_km)
    collection=DataCollection.SENTINEL2_L2A.define_from('SENTINEL2_L2A_CDSE',service_url=c.sh_base_url)
    req=SentinelHubRequest(evalscript=EVALSCRIPT,input_data=[SentinelHubRequest.input_data(data_collection=collection,time_interval=(start_date,end_date),mosaicking_order=MosaickingOrder.LEAST_CC,maxcc=0.5)],responses=[SentinelHubRequest.output_response('default',MimeType.TIFF)],bbox=bbox,size=bbox_to_dimensions(bbox,resolution=resolution),config=c)
    image=np.asarray(req.get_data()[0],dtype=np.float32)
    h,w,b=image.shape
    if b!=7 or not np.any(image[:,:,6]==1): raise ValueError('No valid satellite data')
    path=DATA_DIR/f'sentinel_{uuid.uuid4().hex}.tif'
    with rasterio.open(path,'w',driver='GTiff',height=h,width=w,count=b,dtype='float32',crs=bbox.crs.pyproj_crs(),transform=from_bounds(*bbox,width=w,height=h)) as dst:
        dst.write(image.transpose(2,0,1))
    return str(path)
def read_satellite_image(filepath):
    with rasterio.open(filepath) as src: return src.read(),src.profile.copy()
def valid_pixels(data):
    return (data[6]==1)&~np.isin(data[5],[0,1,2,3,7,8,9,10,11])&np.isfinite(data).all(axis=0)
def check_alignment(before,after,before_profile,after_profile):
    if before.shape!=after.shape or any(before_profile[k]!=after_profile[k] for k in ('crs','transform')): raise ValueError('Images not aligned')
