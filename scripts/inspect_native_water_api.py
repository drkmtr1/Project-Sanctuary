"""Inspect installed Water plugin Python API in the disposable editor."""
from pathlib import Path
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9','RebuildCheck29'))
out=ROOT/'reports/local/native-water-python-api.json'
code="""import json, unreal
classes=['WaterZone','WaterBodyOcean','WaterTerrainComponent','WaterSplineComponent','WaterBodyOceanComponent','SubobjectDataSubsystem','AddNewSubobjectParams']
result={name: [x for x in dir(getattr(unreal,name)) if any(s in x.lower() for s in ('spline','water','ocean','zone','subobject','terrain','point','collision'))] if hasattr(unreal,name) else None for name in classes}
open(OUT,'w').write(json.dumps(result,indent=2))
""".replace('OUT',repr(str(out)))
execute(code)
print(out.read_text(encoding='utf-8'))
