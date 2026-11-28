import numpy as np
from .copernicus import read_satellite_image,valid_pixels,check_alignment
def calculate_ndwi(green,nir): return (green-nir)/(green+nir+1e-10)
def detect_flood(before_path,after_path,threshold=0.2,min_change=0.15):
    b,bp=read_satellite_image(before_path); a,ap=read_satellite_image(after_path)
    check_alignment(b,a,bp,ap)
    x=calculate_ndwi(b[1],b[3]); y=calculate_ndwi(a[1],a[3]); valid=valid_pixels(b)&valid_pixels(a)
    return ((y>threshold)&(x<=threshold)&(y-x>min_change)&valid).astype(np.uint8),(~valid).astype(np.uint8),ap
