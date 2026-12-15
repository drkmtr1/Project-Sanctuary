"""Trace the sampled Lanikai contact into retained geometry and NOAA source cells."""

import argparse
import json
import re

import numpy as np
from pyproj import Transformer
import shapely

from audit_m01_e410_offshore_source import ROOT, RAW_BED, read_image, source_values, triangle_hits
from audit_m01_northwest_black_shore import local_noaa
from build_lanikai_shore_smooth_experiment import read_mesh

from analyze_m01_waterline_motion import polygon_mask, score


DERIVED = ROOT / 'data/derived'
REPLACEMENT = 'noaa_lanikai_route_bed_replacement_trial_coast_gaps'
EXPERIMENT = 'noaa_10335_lanikai_experiment'
MESHES = {
    'retained_bed': f'{REPLACEMENT}/lanikai_retained_bed.obj',
    'replacement': f'{REPLACEMENT}/lanikai_route_replacement.obj',
    'land': f'{EXPERIMENT}/lanikai_1m_inset.obj',
    'stitch': f'{EXPERIMENT}/lanikai_stitch.obj',
    'corner': 'noaa_10335_lanikai_corner_experiment/shore_corner_triangles.obj',
    'background': 'noaa_10335_lanikai_cutout_experiment/aoi_10m.obj',
}
CONTACT = ((0,.77),(.39,.61),(.77,.48),(1,.46),(1,.68),(.53,.81),(0,.95))
FOCUS = {
    'marked_reflection': ((.432,.639),(.568,.639),(.568,.674),(.432,.674)),
    'brown_right_wash': ((.632,.612),(.758,.594),(.771,.622),(.645,.644)),
}
OWNER = ((0,.70),(.46,.42),(.68,.305),(.81,.43),(.69,.63),(.50,.91),(.19,1),(0,1))


def local_meshes():
    for name, relative in MESHES.items():
        xyz, faces = read_mesh(DERIVED / relative)
        tri = xyz[faces]
        lo = tri[:,:,:2].min(axis=1)
        hi = tri[:,:,:2].max(axis=1)
        selection = (lo[:,0] <= 1380.) & (hi[:,0] >= 1160.) & (lo[:,1] <= -320.) & (hi[:,1] >= -510.)
        active = tri[selection]
        yield name, (active, shapely.STRtree(shapely.polygons(active[:,:,:2])))


def mesh_hits(meshes, origin, direction, distance):
    extent = shapely.linestrings([origin[:2], (origin + direction*distance)[:2]]) if np.linalg.norm(direction[:2]) else shapely.Point(*origin[:2])
    hits = {}
    for name, (triangles,index) in meshes.items():
        selected = triangles[index.query(extent, predicate='intersects')]
        intersection = triangle_hits(selected, origin, direction, distance) if len(selected) else None
        if intersection:
            hits[name] = intersection
    return hits


def source_audit(path, meshes):
    data = json.loads(path.read_text(encoding='utf-8'))
    rows = [row for row in data['rays'] if row['still_water_point']]
    centroid = np.array([row['still_water_point'][:2] for row in rows])
    origin_lon_lat = json.loads((ROOT / 'config/aoi.json').read_text())['origin_lon_lat']
    origin = np.asarray(Transformer.from_crs(4326,6634,always_xy=True).transform(*origin_lon_lat))
    cudem = source_values(RAW_BED, centroid, origin)
    noaa = local_noaa(centroid, origin)
    for row, bed, dem in zip(rows,cudem,noaa):
        point = np.asarray(row['still_water_point'])
        start = np.asarray(row['ray_origin'])
        direction = np.asarray(row['ray_direction'])
        row.update(cudem_local_msl_at_water_xy=bed, noaa_navd88_at_water_xy=dem,
                   local_fixture_ray_mesh_hits=mesh_hits(meshes,start,direction,180.),
                   local_fixture_vertical_mesh_hits=mesh_hits(meshes,point + (0.,0.,18.),np.array([0.,0.,-1.]),60.))
    return rows


def summarize_images(output, scene, modes):
    frames = {}
    reference = read_image(output / f'{scene}-baseline-20.png')
    h,w = reference.shape[:2]
    region = polygon_mask(w,h,CONTACT)
    for mode in modes:
        image = read_image(output / f'{scene}-{mode}.png')
        luma = np.rint(image @ np.array([.2126,.7152,.0722])).astype(np.uint8)
        counts,_ = score(luma,region,None)
        frames[mode] = {**counts, 'region_luma_mean':float(luma[region].mean()),
            'mean_abs_rgb_change':float(np.abs(image[region].astype(float)-reference[region]).mean())}
    return frames


def focused_images(output, view, modes):
    images = {mode:read_image(output / f'{view}-{mode}.png').astype(np.float32) for mode in modes}
    height,width = images['baseline'].shape[:2]
    regions = FOCUS if view.endswith('lanikai') else {'shoreline':OWNER}
    rows = {}
    for name,points in regions.items():
        mask = polygon_mask(width,height,points)
        base = images['baseline'][mask]
        rows[name] = {}
        for mode,image in images.items():
            light = image[mask] @ np.array([.2126,.7152,.0722],dtype=np.float32)
            rows[name][mode] = {'p05_luma':float(np.percentile(light,5)), 'mean_luma':float(light.mean()),
                'mean_abs_rgb_delta':float(np.abs(image[mask]-base).mean())}
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',default='matched-radeon')
    parser.add_argument('--focus',action='store_true')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+',args.run):
        parser.error('Use an existing simple diagnostic label')
    output = ROOT / 'reports/local/m01-lanikai-contact' / args.run
    capture = json.loads((output / 'complete.json').read_text(encoding='utf-8'))
    meshes = dict(local_meshes())
    if args.focus:
        data = {view:{'images':focused_images(output,view,modes)} for view,modes in capture['renders'].items()}
        for view in data:
            if view.endswith('lanikai'):
                data[view]['source_rays'] = [row for row in source_audit(output / f'{view}-rays.json',meshes)
                                             if row['region'] in ('center-reflection','brown-wash','adjacent-water')]
    else:
        data = {scene:{'images':summarize_images(output,scene,modes),
                       'source_rays':source_audit(output / f'{scene}-rays.json',meshes)}
                for scene,modes in capture['results'].items()}
    limits = ('The raw DEM and CUDEM use unaligned vertical datums. Ray intersections omit refraction and wave displacement; '
              'local fixture geometry is checked only in the Lanikai region. Dark-pixel counts include shadows and reflections.')
    with (output / 'source-and-image-audit.json').open('x',encoding='utf-8') as stream:
        json.dump({'limits':limits,'region':CONTACT,'local_meshes':MESHES,'results':data},stream,indent=2)


if __name__ == '__main__':
    main()
