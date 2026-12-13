"""Verify the updated controls panel opens and capture it in main-project PIE."""
from pathlib import Path
import argparse
parser=argparse.ArgumentParser()
parser.add_argument('--project',help='Workspace-relative disposable uproject')
args=parser.parse_args()
header=Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
if args.project:
    project=(Path(__file__).resolve().parents[1]/args.project).resolve()
    if not project.is_relative_to(Path(__file__).resolve().parents[1]/'.local'): raise ValueError('Project override must be in .local')
    replacement='Path('+repr(str(project))+')'
else:
    replacement="ROOT / 'unreal/Sanctuary/Sanctuary.uproject'"
exec(header.replace("ROOT / '.local/RebuildCheck9/RebuildCheck9.uproject'",replacement))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')")
execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()')
time.sleep(5)
try:
    for i in range(2):
        call('InputToolset.InputToolset','ApplyInput',{'request':{'entries':[{'key':{'keyName':'I'},'value':{'x':1,'y':0,'z':0}}],'durationSeconds':.15}})
        result=call('SceneCaptureToolset.SceneCaptureToolset','CaptureGameViewport',{'world':{'refPath':'/Game/GeneratedLocal/Maps/UEDPIE_0_L_BeachPreview.L_BeachPreview'},'maxResolution':1920})
        images=[item for item in result.get('result',{}).get('content',[]) if item.get('type')=='image']
        if len(images)!=1: raise RuntimeError('Expected one image')
        prefix='keyboard-info-'+project.stem.lower() if args.project else 'keyboard-info'
        (ROOT/f'reports/local/{prefix}-toggle-{i}.png').write_bytes(base64.b64decode(images[0]['data']))
        print('Captured toggle',i,flush=True)
finally:
    execute('unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()')
