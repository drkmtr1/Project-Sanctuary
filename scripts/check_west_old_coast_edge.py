"""Check the explicitly unresolved older coastal edge beside the trial."""
from pathlib import Path
path=Path(__file__).with_name('check_west_source_edge_guard.py');source=path.read_text(encoding='utf-8')
source=source.replace("for index,part in enumerate(audit['parts']):","for index,part in enumerate([{'approach_start_east_north_m':[-1053.0,713.3],'approach_edge_east_north_m':[-1053.0,714.39]}]):")
source=source.replace("p.character_movement.set_editor_property('max_walk_speed',900.0)","p.character_movement.set_editor_property('max_walk_speed',450.0)")
source=source.replace('  if t>=.4 and not unreal._jumped:p.jump();unreal._jumped=True\n','')
source=source.replace('Trial_WestSourceEdgeGuard','Trial_WestSourceEdgeGuardOldTest').replace('west-source-edge-guard-walk.json','west-old-coast-edge-walk.json')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
