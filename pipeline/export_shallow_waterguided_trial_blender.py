"""Import the derived OBJ as Z-up metres and export a UE FBX with mesh collision source."""
import bpy
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
islands = '--islands' in sys.argv
gap_fallback = '--gap-fallback' in sys.argv
west_seam = '--west-seam' in sys.argv
south_seam = '--south-seam' in sys.argv
lanikai = '--lanikai-experiment' in sys.argv
lanikai_inset = '--lanikai-inset-experiment' in sys.argv
lanikai_stitch = '--lanikai-stitch-experiment' in sys.argv
lanikai_cutout = '--lanikai-cutout-experiment' in sys.argv
seabed = '--seabed' in sys.argv
submerged = '--submerged-experiment' in sys.argv
full_aoi = '--full-aoi' in sys.argv
shore = '--shore-detail' in sys.argv
shore_triangles = '--shore-triangles-experiment' in sys.argv
shore_native = '--shore-native-experiment' in sys.argv
east_seam = '--east-seam-experiment' in sys.argv
lanikai_corner = '--lanikai-corner-experiment' in sys.argv
if sum((islands, gap_fallback, west_seam, south_seam, lanikai, lanikai_inset, lanikai_stitch, lanikai_cutout, seabed, submerged, full_aoi, shore, shore_triangles, shore_native, east_seam, lanikai_corner)) > 1:
    raise ValueError('Select at most one mesh')
folder = root / ('data/derived/noaa_10335_shore_native_experiment' if shore_native else 'data/derived/noaa_10335_east_seam_experiment' if east_seam else 'data/derived/noaa_10335_shore_triangle_experiment' if shore_triangles else 'data/derived/noaa_cudem_9428' if islands or gap_fallback or seabed or submerged else 'data/derived/noaa_10335_lanikai_cutout_experiment' if lanikai_cutout else 'data/derived/noaa_10335_lanikai_experiment' if lanikai or lanikai_inset or lanikai_stitch else 'data/derived/noaa_10335_aoi' if full_aoi else 'data/derived/noaa_10335_shore' if shore or west_seam or south_seam else 'data/derived/noaa_10335_preview')
stem = 'shore_0_5m' if shore_native else 'east_seam' if east_seam else 'shore_corner_triangles' if shore_triangles else 'shore_gap_submerged_experiment' if submerged else 'bay_seabed_10m' if seabed else 'lanikai_1m_inset' if lanikai_inset else 'lanikai_stitch' if lanikai_stitch else 'lanikai_1m' if lanikai else 'south_seam' if south_seam else 'west_seam' if west_seam else 'shore_gap_fallback' if gap_fallback else 'mokulua_land' if islands else 'aoi_10m' if full_aoi or lanikai_cutout else 'shore_1m' if shore else 'beach_5m'
if lanikai_corner:
    folder = root / 'data/derived/noaa_10335_lanikai_corner_experiment'
    stem = 'shore_corner_triangles'
folder = root / 'data/derived/noaa_cudem_9428'
stem = 'shore_gap_waterguided_trial'
if (folder / (stem + '.fbx')).exists(): raise RuntimeError('Refusing to overwrite trial FBX')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.ops.wm.obj_import(filepath=str(folder / (stem + '.obj')), forward_axis='Y', up_axis='Z')
mesh = bpy.context.selected_objects[0]
mesh.name = 'NOAA_East_Seam_Experiment' if east_seam else 'NOAA_Shore_Triangles_Experiment' if shore_triangles else 'NOAA_Lanikai_Experiment' if lanikai or lanikai_inset or lanikai_stitch or lanikai_cutout else 'NOAA_Shore_Submerged_Experiment' if submerged else 'NOAA_Bay_Seabed_Provisional' if seabed else 'NOAA_South_Seam_Provisional' if south_seam else 'NOAA_West_Seam_Provisional' if west_seam else 'NOAA_Shore_Gap_Fallback_Provisional' if gap_fallback else 'NOAA_Mokulua_Provisional' if islands else 'NOAA_Beach_5m_Provisional'
for polygon in mesh.data.polygons:
    polygon.use_smooth = True
bpy.ops.export_scene.fbx(filepath=str(folder / (stem + '.fbx')), use_selection=True,
                         object_types={'MESH'}, axis_forward='-Y', axis_up='Z',
                         apply_unit_scale=True, add_leaf_bones=False)
print('EXPORTED', mesh.name, len(mesh.data.vertices), len(mesh.data.polygons), tuple(mesh.dimensions))
