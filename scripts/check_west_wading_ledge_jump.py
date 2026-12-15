"""Test a jump over the known stepped land-to-water entry."""
from pathlib import Path
path=Path(__file__).with_name('check_west_wading_portals.py')
source=path.read_text(encoding='utf-8')
source=source.replace("portals=[p for part in audit['parts'] for p in part['portal_crossings']]","portals=[p for part in audit['parts'] for p in part['portal_crossings'] if p['requires_jump_toward_higher_side']]")
source=source.replace('for direction in (0,1):','for direction in (0,):')
source=source.replace('unreal._shore_frames=[]','unreal._shore_frames=[];unreal._jumped=False')
source=source.replace("  unreal._shore_frames.append({'t':t,'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()});p.add_movement_input(unreal.Vector(DX,DY,0),1,False)","  unreal._shore_frames.append({'t':t,'x':q.x,'y':q.y,'z':q.z,'grounded':p.character_movement.is_moving_on_ground()})\n  if t>=.10 and not unreal._jumped:p.jump();unreal._jumped=True\n  p.add_movement_input(unreal.Vector(DX,DY,0),1,False)")
source=source.replace('west-wading-portals.json','west-wading-ledge-jump.json')
exec(compile(source,str(path),'exec'),{'__file__':str(path),'__name__':'__main__'})
