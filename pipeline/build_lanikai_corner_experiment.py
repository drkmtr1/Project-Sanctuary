"""Test supported half-cell triangles at the Lanikai DEM coverage edge.

This reuses only three existing NOAA vertices per partial cell. Missing samples
remain missing; the resulting surface is an interpolation, not a shoreline survey.
"""
import json
from pathlib import Path
from pyproj import Transformer
import build_shore_triangle_experiment as base

root=Path(__file__).resolve().parents[1]
origin=json.loads((root/'config/aoi.json').read_text())['origin_lon_lat']
east,north=Transformer.from_crs(4326,6634,always_xy=True).transform(*origin)
base.INPUTS={'noaa_10335':root/'data/derived/noaa_10335_lanikai_experiment/lanikai_1m_inset.obj'}
base.OUTPUT=root/'data/derived/noaa_10335_lanikai_corner_experiment'
base.BOUNDS=tuple(round(v*1000) for v in (633130-east,2366160-north,633230-east,2366250-north))
base.main()
report_path=base.OUTPUT/'shore-corner-triangles.json'
report=json.loads(report_path.read_text(encoding='utf-8'))
report['vertical_datums']={'noaa_10335':'NAVD88 GEOID12B'}
report_path.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
