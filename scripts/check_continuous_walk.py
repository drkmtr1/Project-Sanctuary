"""Run a continuous 180-second PIE walk on the tested approximate route.

Start a dedicated PIE session in the requested project at its normal spawn first.
The script controls the camera heading and forward input. It records checkpoints;
this is not a geographic or visual acceptance test. Only use on loopback MCP.
"""
import argparse
import json
from pathlib import Path
import threading
import time
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--project', default='unreal/Sanctuary/Sanctuary.uproject')
parser.add_argument('--port', type=int, default=8000)
parser.add_argument('--report', default='reports/local/continuous-walk.json')
args = parser.parse_args()
project = (ROOT / args.project).resolve()
if not project.is_relative_to(ROOT) or not 1 <= args.port <= 65535:
    raise ValueError('Project must be in the workspace and port must be valid')
url = f'http://127.0.0.1:{args.port}/mcp'


def send(payload, session=None):
    headers = {'Content-Type':'application/json', 'Accept':'application/json, text/event-stream'}
    if session: headers['Mcp-Session-Id'] = session
    with urlopen(Request(url,json.dumps(payload).encode(),headers),timeout=240) as response:
        return response.headers, json.load(response)


def initialize():
    headers, result = send({'jsonrpc':'2.0','id':1,'method':'initialize',
                            'params':{'protocolVersion':'2025-11-25','capabilities':{},
                                      'clientInfo':{'name':'Sanctuary-walk-check','version':'1'}}})
    instance = result['result']['_meta']['com.epicgames.unrealengine/instance']
    if Path(instance['projectFile']).resolve() != project:
        raise RuntimeError('Editor project does not match requested project')
    return headers['Mcp-Session-Id']


def call(session, toolset, tool, arguments):
    _, response = send({'jsonrpc':'2.0','id':2,'method':'tools/call',
                        'params':{'name':'call_tool','arguments':{'toolset_name':toolset,
                                  'tool_name':tool,'arguments':arguments}}},session)
    if response.get('error') or response.get('result',{}).get('isError'):
        raise RuntimeError(str(response))
    return response


control_session, input_session = initialize(), initialize()
state_file = ROOT / '.local/walk-state.json'
state_file.parent.mkdir(parents=True, exist_ok=True)
report_file = (ROOT / args.report).resolve()
if not report_file.is_relative_to((ROOT / 'reports/local').resolve()):
    raise ValueError('Report must stay under reports/local')
report_file.parent.mkdir(parents=True, exist_ok=True)


def python(code):
    return call(control_session,'editor_toolset.toolsets.python_scripting.PythonScriptingTools',
                'execute_python',{'script':{'content':code,'language':'Python'}})


def rotate(yaw):
    python('w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); '
           f'unreal.GameplayStatics.get_player_controller(w,0).set_control_rotation(unreal.Rotator(pitch=0,yaw={yaw},roll=0))')


result = {}
def hold():
    try:
        result['response'] = call(input_session,'InputToolset.InputToolset','ApplyInput',
             {'request':{'entries':[{'key':{'keyName':'W'},'value':{'x':1,'y':0,'z':0}}], 'durationSeconds':180}})
    except Exception as exc:
        result['error'] = str(exc)

rotate(-143)
worker=threading.Thread(target=hold,daemon=True)
worker.start();start=time.monotonic();schedule=[(35,-165),(70,-175),(115,-167),(150,-165)];next_sample=10
samples=[]
try:
    while worker.is_alive():
        elapsed=time.monotonic()-start
        if schedule and elapsed>=schedule[0][0]:
            _,yaw=schedule.pop(0);rotate(yaw)
        if elapsed>=next_sample:
            python("import json; w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world(); "
                   "p=unreal.GameplayStatics.get_player_character(w,0); q=p.get_actor_location(); "
                   f"open({str(state_file)!r},'w').write(json.dumps({{'x':q.x,'y':q.y,'z':q.z,"
                   "'grounded':p.character_movement.is_moving_on_ground()}))")
            state=json.loads(state_file.read_text());state['elapsed_s']=round(elapsed,1);samples.append(state)
            print('checkpoint',state,flush=True);next_sample+=10
        time.sleep(.2)
finally:
    report_file.write_text(json.dumps({'project':str(project),'samples':samples,'result':result,
        'limitations':'Automated heading changes; checkpoint grounding does not prove continuous grounding or public route accuracy.'},indent=2)+'\n',encoding='utf-8')
if 'error' in result:
    raise RuntimeError(result['error'])
print('Input completed; report:',report_file)
