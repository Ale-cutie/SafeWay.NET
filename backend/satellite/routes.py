from datetime import date
from typing import Literal
from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,Field
from pyproj import Geod
from sentinelhub import CRS
from .config import get_config
from .copernicus import download_image,create_bbox
from .flood import detect_flood
from .fire import detect_fire
from .risk_map import mask_to_geojson,save_geojson,load_geojson
from .routing import calculate_route
router=APIRouter(prefix='/satellite',tags=['Satellite'])
class AnalysisRequest(BaseModel):
    latitude:float=Field(ge=-80,le=84)
    longitude:float=Field(ge=-180,le=180)
    radius_km:float=Field(default=5,gt=0,le=10)
    before_start:date
    before_end:date
    after_start:date
    after_end:date
    disaster_type:Literal['flood','fire']='flood'
class NavigationRequest(BaseModel):
    start_lat:float=Field(ge=-80,le=84)
    start_lon:float=Field(ge=-180,le=180)
    end_lat:float=Field(ge=-80,le=84)
    end_lon:float=Field(ge=-180,le=180)
    risk_file:str
    radius_km:float=Field(default=5,gt=0,le=10)
    network_type:Literal['walk','drive','bike']='walk'
@router.get('/status')
def satellite_status():
    try:
        get_config(); return {'status':'configured','provider':'Copernicus','satellite':'Sentinel-2','credentials_verified':False}
    except ValueError as e: return {'status':'not_configured','message':str(e)}
@router.post('/analyze')
def analyze_satellite(request:AnalysisRequest):
    r=request
    if not r.before_start<=r.before_end<r.after_start<=r.after_end<=date.today(): raise HTTPException(400,'Invalid date intervals')
    try:
        b=download_image(r.latitude,r.longitude,str(r.before_start),str(r.before_end),r.radius_km)
        a=download_image(r.latitude,r.longitude,str(r.after_start),str(r.after_end),r.radius_km)
        mask,unknown,profile=(detect_flood if r.disaster_type=='flood' else detect_fire)(b,a)
        geo=mask_to_geojson(mask,profile,r.disaster_type)
        geo['features'].extend(mask_to_geojson(unknown,profile,'unknown',min_area=0)['features'])
        bounds=create_bbox(r.latitude,r.longitude,r.radius_km).transform_bounds(CRS.WGS84)
        geo['metadata']={'bounds':list(bounds),'before_start':str(r.before_start),'before_end':str(r.before_end),'after_start':str(r.after_start),'after_end':str(r.after_end),'unknown_percent':round(float(unknown.mean()*100),2)}
        name=save_geojson(geo); area=float(mask.sum())*abs(profile['transform'].a*profile['transform'].e)
        return {'status':'success','disaster_type':r.disaster_type,'affected_area_m2':round(area,2),'affected_area_km2':round(area/1e6,4),'risk_file':name,'metadata':geo['metadata'],'geojson':geo}
    except Exception as e: raise HTTPException(500,str(e)) from e
@router.get('/risk/{filename}')
def get_risk_map(filename:str):
    try: return load_geojson(filename)
    except (FileNotFoundError,ValueError): raise HTTPException(404,'Risk map not found')
@router.post('/navigate')
def navigate(request:NavigationRequest):
    r=request
    try: geo=load_geojson(r.risk_file)
    except (FileNotFoundError,ValueError): raise HTTPException(404,'Risk map not found')
    _,_,distance=Geod(ellps='WGS84').inv(r.start_lon,r.start_lat,r.end_lon,r.end_lat)
    if distance>r.radius_km*1000: raise HTTPException(400,'Increase routing radius')
    try:
        result=calculate_route(r.start_lat,r.start_lon,r.end_lat,r.end_lon,geo,r.radius_km,r.network_type)
        result['warning']='Experimental route. Follow official emergency instructions.'
        return result
    except Exception as e: raise HTTPException(500,str(e)) from e
