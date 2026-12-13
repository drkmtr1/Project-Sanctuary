"""Bake an artistic water contact mask from existing terrain triangles.

Only a bounded, source-covered experimental cell is affected. Heights and the
artistic water plane do not establish a measured tide or vertical datum match.
"""
import json
import argparse
from pathlib import Path
import numpy as np
import rasterio
from rasterio.transform import from_bounds
from build_swash_contour_trial import source_faces

ROOT=Path(__file__).resolve().parents[1]
W=H=1024
X0,Y0,X1,Y1=120.,20.,200.,80.
WATER=.825

def smooth(x):
    x=np.clip(x,0,1)
    return x*x*(3-2*x)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--contour-guard',action='store_true',help='Limit fade to the previously checked local contour')
    args=parser.parse_args()
    OUT=ROOT/'data/derived/water_transition_experiment'/('contact_mask_contour_trial' if args.contour_guard else 'contact_mask_trial')
    if OUT.exists(): raise RuntimeError('Refusing to overwrite trial output')
    z=np.full((H,W),-np.inf,dtype=np.float32)
    face_count=0
    for tri in source_faces():
        p=np.asarray(tri,dtype=np.float64)
        ix0=max(0,int(np.floor((p[:,0].min()-X0)/(X1-X0)*W-.5)))
        ix1=min(W-1,int(np.ceil((p[:,0].max()-X0)/(X1-X0)*W-.5)))
        iy0=max(0,int(np.floor((Y1-p[:,1].max())/(Y1-Y0)*H-.5)))
        iy1=min(H-1,int(np.ceil((Y1-p[:,1].min())/(Y1-Y0)*H-.5)))
        if ix0>ix1 or iy0>iy1: continue
        xx=X0+(np.arange(ix0,ix1+1)+.5)*(X1-X0)/W
        yy=Y1-(np.arange(iy0,iy1+1)+.5)*(Y1-Y0)/H
        x,y=np.meshgrid(xx,yy)
        a,b,c=p; ux,uy=b[:2]-a[:2]; vx,vy=c[:2]-a[:2]; det=ux*vy-uy*vx
        if abs(det)<1e-10: continue
        dx=x-a[0]; dy=y-a[1]; u=(dx*vy-dy*vx)/det; v=(ux*dy-uy*dx)/det
        valid=(u>=-1e-8)&(v>=-1e-8)&(u+v<=1+1e-8)
        heights=a[2]+u*(b[2]-a[2])+v*(c[2]-a[2]); view=z[iy0:iy1+1,ix0:ix1+1]
        np.maximum(view,np.where(valid,heights,-np.inf),out=view)
        face_count+=1
    supported=np.isfinite(z)
    # Erode two texels to keep texture filtering clear of unsupported terrain.
    interior=supported.copy()
    for axis in (0,1):
        for shift in (-2,-1,1,2): interior &= np.roll(supported,shift,axis=axis)
    interior[:2,:]=False; interior[-2:,:]=False; interior[:,:2]=False; interior[:,-2:]=False
    xs=X0+(np.arange(W)+.5)*(X1-X0)/W
    ys=Y1-(np.arange(H)+.5)*(Y1-Y0)/H
    fx=smooth((xs-123.)/5.)*smooth((166.5-xs)/5.)
    fy=smooth((ys-Y0)/3.)*smooth((Y1-ys)/3.)
    confidence=interior*fy[:,None]*fx[None,:]
    if args.contour_guard:
        contour=json.loads((ROOT/'data/derived/water_transition_experiment/swash_contour_trial/manifest.json').read_text(encoding='utf-8'))['smoothed_knots']
        knots=np.asarray(contour)
        center=np.interp(xs,knots[:,0],knots[:,1])
        distance=ys[:,None]-center[None,:]
        confidence*=smooth((distance+2.5)/1.)*smooth((3.5-distance)/1.)
    separation=np.where(supported,WATER-z,1.)
    opacity=1-confidence*(1-smooth(separation/.08))
    pixels=np.round(np.clip(opacity,0,1)*255).astype('uint8')
    assert np.all(pixels[~interior]==255) and np.all(pixels[:,0]==255) and np.all(pixels[:,-1]==255)
    OUT.mkdir(parents=True)
    with rasterio.open(OUT/'contact_mask.png','w',driver='PNG',width=W,height=H,count=1,dtype='uint8',transform=from_bounds(X0,Y0,X1,Y1,W,H)) as ds: ds.write(pixels,1)
    report={'bounds_east_north_m':[X0,Y0,X1,Y1],'pixels':[W,H],'texel_m':[(X1-X0)/W,(Y1-Y0)/H], 'artistic_water_z_m':WATER,'fade_depth_m':.08,'contour_guard':args.contour_guard,'face_count':face_count,'supported_pixels':int(supported.sum()),'altered_pixels':int((pixels<255).sum()),'unsupported_white':bool(np.all(pixels[~interior]==255)),'note':'Visual experiment from existing terrain and an artistic water plane; not a measured shoreline, water depth or datum conversion.'}
    (OUT/'manifest.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2))

if __name__=='__main__': main()
