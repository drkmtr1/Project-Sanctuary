"""Check the adjacent coarse-to-restored land passage in both directions."""
from pathlib import Path
path=Path(__file__).with_name('check_west_source_edge_portals.py');source=path.read_text(encoding='utf-8')
marker="source=source.replace(play,'execute('+repr(install)+');time.sleep(5)\\n'+play).replace('west-wading-portals.json','west-source-edge-portals.json')"
assert marker in source
extra="source=source.replace(\"portals=[p for part in audit['parts'] for p in part['portal_crossings']]\",\"portals=[{'crossing_endpoints_east_north_m':[[-1052.15,711.14],[-1050.65,711.14]],'requires_jump_toward_higher_side':False}]\").replace('west-source-edge-portals.json','west-source-edge-land-passage.json')"
source=source.replace(marker,marker+'\n'+extra)
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
