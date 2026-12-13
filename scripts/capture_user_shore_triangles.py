"""Capture an approximate owner-reported Lanikai view in a disposable project."""
from pathlib import Path

header = Path(__file__).with_name('compare_water_height.py').read_text(encoding='utf-8').split('execute("assert unreal.get_editor_subsystem')[0]
exec(header.replace('RebuildCheck9', 'RebuildCheck35'))
execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')")
time.sleep(8)
for x,y in ((117323,39530),(119500,39100),(121800,40600)):
    result=call('SceneCaptureToolset.SceneCaptureToolset','Capture',{
        'world':{'refPath':'/Game/GeneratedLocal/Maps/L_BeachPreview.L_BeachPreview'},
        'camera':{'location':{'x':x,'y':y,'z':245},'rotation':{'pitch':-24,'yaw':8,'roll':0},'projectionMode':'Perspective','fOV':90},
        'mode':'Lit','options':{'width':1920,'height':1080,'screenPercentage':1,'visualizationSubMode':''}})
    images=[v for v in result.get('result',{}).get('content',[]) if v.get('type')=='image']
    if len(images)!=1: raise RuntimeError('Expected one image')
    (ROOT/f'reports/local/user-shore-triangle-{x}-{y}.png').write_bytes(base64.b64decode(images[0]['data']))
    print(x,y,flush=True)
