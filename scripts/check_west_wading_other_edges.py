"""Sample fast jumps toward other depth, distance and source-limit edges."""
from pathlib import Path
path=Path(__file__).with_name('check_west_wading_jump.py');source=path.read_text(encoding='utf-8')
source=source.replace("for name,dx,dy in [('straight',0,-1),('diagonal',-.3,-1)]:","for name,x,y,dx,dy in [('depth',-97994.4,-62853.6,.398,-.917),('distance',-98770.8,-63754.4,1,0),('source-edge',-96018.9,-60972.4,0,1),('second-component',-101179,-67362,.989,-.147)]:")
old='execute("w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector(-97000,-61000,500),False,True);p.character_movement.set_editor_property(\'max_walk_speed\',900.0)")'
new='execute(f"w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world();p=unreal.GameplayStatics.get_player_character(w,0);p.set_actor_location(unreal.Vector({x},{y},500),False,True);p.character_movement.set_editor_property(\'max_walk_speed\',900.0)")'
assert old in source
source=source.replace(old,new).replace("abs(frames[0]['x']+97000)<200 and abs(frames[0]['y']+61000)<300","abs(frames[0]['x']-x)<200 and abs(frames[0]['y']-y)<300").replace('west-wading-jump-frames.json','west-wading-other-edges.json')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
