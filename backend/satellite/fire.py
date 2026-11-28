import numpy as np
from .copernicus import read_satellite_image,valid_pixels,check_alignment
def calculate_nbr(nir,swir): return (nir-swir)/(nir+swir+1e-10)
def detect_fire(before_path,after_path,threshold=0.27):
    b,bp=read_satellite_image(before_path); a,ap=read_satellite_image(after_path)
    check_alignment(b,a,bp,ap)
    valid=valid_pixels(b)&valid_pixels(a)
    return ((calculate_nbr(b[3],b[4])-calculate_nbr(a[3],a[4])>threshold)&valid).astype(np.uint8),(~valid).astype(np.uint8),ap
