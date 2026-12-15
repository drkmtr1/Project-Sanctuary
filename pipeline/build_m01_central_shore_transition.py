"""Rebuild the existing shoreline distance guide from the current central terrain."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import shapely

import audit_m01_beach_traverse as audit
import build_v44_shoreline_gate as bake


ROOT = audit.ROOT
INVENTORY = ROOT/'reports/local/m01-central-shore-inventory'
OUTPUT = ROOT/'data/derived/m01_finesand_central_shore_transition'
BOUNDS = (-128., -256., 384., 256.)  # East, north bounds in metres.
STEP = .5
LEVEL_M = .825
SAND = {'M_ParkLawn', 'M_Sand03_Approx'}
ADDITIONAL = {
    'SM_E462_JoinedConnector': audit.DERIVED/'noaa_10335_e462_joined_shore_trial/coast_1m_5m_connector.obj',
    'Trial_E1045PairedBed': audit.DERIVED/'noaa_e1045_inland_coverage_trial_paired_closure/retained_bed.obj',
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory_receivers(directory, scene):
    doc = json.loads((directory/f'{scene}.json').read_text(encoding='utf-8'))
    west, south, east, north = BOUNDS
    if not np.isclose(float(doc['basin_position'][2])/100., LEVEL_M):
        raise RuntimeError('The ocean plane no longer matches the approximate guide level')
    result = {}
    for row in doc['actors']:
        if row['hidden'] or not row['visible'] or not SAND.intersection(path.rsplit('.',1)[-1] for path in row['materials']):
            continue
        e0, n0, e1, n1 = row['bounds']
        if e1 <= west or n1 <= south or e0 >= east or n0 >= north:
            continue
        if not (np.allclose(row['position'],0.) and np.allclose(row['rotation'],0.) and np.allclose(row['scale'],1.)):
            raise RuntimeError(f'Visible shore mesh is transformed, export an aligned source: {row["label"]}')
        asset = row['mesh'].rsplit('.',1)[-1]
        path = ADDITIONAL.get(asset, audit.RECEIVERS.get(asset))
        if path is None or not path.is_file():
            raise RuntimeError(f'No inspected source geometry for visible receiver {row["label"]}: {asset}')
        result[row['label']] = dict(asset=row['mesh'], source=path.relative_to(ROOT).as_posix(), sha256=digest(path))
    required = {'SM_Shore_1m_Provisional', 'SM_Beach_5m_Cutout', 'CUDEM seabed - provisional',
                'Shallow waterguided trial'}
    if not required <= result.keys():
        raise RuntimeError('Expected the full central terrain receiver inventory')
    return result


def dampness(height, dry, wet):
    # Only a dry/wet boundary between two known surfaces seeds the damp edge.
    horizontal = np.argwhere((dry[:,:-1] & wet[:,1:]) | (wet[:,:-1] & dry[:,1:])) + [0.,.5]
    vertical = np.argwhere((dry[:-1,:] & wet[1:,:]) | (wet[:-1,:] & dry[1:,:])) + [.5,0.]
    edges = np.concatenate((horizontal,vertical))
    eligible = np.argwhere(dry & (height < LEVEL_M+.30))
    tree = shapely.STRtree(shapely.points(edges[:,::-1]*STEP))
    indices, metres = tree.query_nearest(shapely.points(eligible[:,::-1]*STEP), max_distance=2.6,
                                        all_matches=False, return_distance=True)
    mask = np.zeros(dry.shape)
    y, x = eligible[indices[0]].T
    above = height[y,x]-LEVEL_M
    border = np.minimum.reduce([(y+.5)*STEP,(x+.5)*STEP,(dry.shape[0]-y-.5)*STEP,(dry.shape[1]-x-.5)*STEP])
    mask[y,x] = ((1.-bake.smoothstep(.05,2.6,metres)) * (1.-bake.smoothstep(.065,.30,above))
                 * bake.smoothstep(.5,10.,border))
    if mask[~dry].any():
        raise RuntimeError('Damp attenuation reached an unsupported or submerged cell')
    return np.rint(mask*255).astype(np.uint8)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory',type=Path,default=INVENTORY)
    parser.add_argument('--output',type=Path,default=OUTPUT)
    args = parser.parse_args()
    sources = inventory_receivers(args.inventory,'day')
    if sources != inventory_receivers(args.inventory,'morning'):
        raise RuntimeError('Day and morning must use the same visible shore receiver meshes')
    bake.BOUNDS = BOUNDS
    bake.CELL_M = STEP
    bake.WATER_Z_M = LEVEL_M
    west, south, east, north = BOUNDS
    height = np.full((round((north-south)/STEP),round((east-west)/STEP)),-np.inf)
    for actor,row in sources.items():
        vertices,faces = bake.read_mesh(ROOT/row['source'])
        row['faces_in_bounds'] = bake.rasterize_top(height,vertices,faces)
        print(actor,row['faces_in_bounds'],flush=True)
    texture,dry,wet,edges = bake.build_channels(height)
    texture[:,:,2] = dampness(height,dry,wet)
    foam, sand = texture[:,:,0], texture[:,:,2]
    if (foam[~wet].any() or sand[~dry].any() or not foam.any() or not sand.any()
            or foam[0].any() or foam[-1].any() or sand[0].any() or sand[-1].any()
            or foam[:,0].any() or foam[:,-1].any() or sand[:,0].any() or sand[:,-1].any()):
        raise RuntimeError('An active tint or foam mask reached the wrong surface or its outer limits')
    args.output.mkdir()
    png = args.output/'central_shore.png'
    png.write_bytes(bake.png_bytes(texture))
    report = dict(bounds_east_north_m=BOUNDS, texel_size_m=STEP, size_px=texture.shape[:2][::-1],
        art_water_level_m=LEVEL_M, world_xy_cm_offset=[-west*100.,north*100.],
        world_xy_cm_span=[(east-west)*100.,(north-south)*100.], sha256=digest(png), sources=sources,
        channels={'red':'supported wet foam envelope','green':'offshore distance in 10 m units',
                  'blue':'dry damp attenuation within 2.6 m and 0.30 m above the approximate plane'},
        foam_texels=int(np.count_nonzero(foam)), damp_texels=int(np.count_nonzero(sand)),
        approximately_known_water_land_transitions=edges, unsupported_texels=int((~(dry|wet)).sum()),
        limits='Static art level and center-sampled visible mesh coverage, without a new datum tie or terrain edits.')
    (args.output/'manifest.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('guide',report['size_px'],'wet',report['foam_texels'],'dry',report['damp_texels'],flush=True)


if __name__=='__main__':
    main()
