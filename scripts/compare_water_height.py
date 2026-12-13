"""Capture unsaved artistic water-level alternatives in the disposable project.

The heights are visual choices, not measured tides or datum transformations.
Start the source editor with RebuildCheck9 and its loopback MCP first.
"""
import base64
import json
from pathlib import Path
import time
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = (ROOT / '.local/RebuildCheck9/RebuildCheck9.uproject').resolve()
URL = 'http://127.0.0.1:8000/mcp'


def send(message, session=None):
    headers = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream'}
    if session:
        headers['Mcp-Session-Id'] = session
    with urlopen(Request(URL, json.dumps(message).encode(), headers), timeout=180) as response:
        return response.headers, json.load(response)


headers, result = send({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {
    'protocolVersion': '2025-11-25', 'capabilities': {},
    'clientInfo': {'name': 'Sanctuary-water-compare', 'version': '1'}}})
instance = result['result']['_meta']['com.epicgames.unrealengine/instance']
if Path(instance['projectFile']).resolve() != EXPECTED:
    raise RuntimeError('Refusing to modify a non-disposable editor project')
session = headers['Mcp-Session-Id']


def call(toolset, name, args):
    _, response = send({'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call', 'params': {
        'name': 'call_tool', 'arguments': {'toolset_name': toolset, 'tool_name': name, 'arguments': args}}}, session)
    if response.get('error') or response.get('result', {}).get('isError'):
        raise RuntimeError(str(response)[:1500])
    return response


def execute(code):
    return call('editor_toolset.toolsets.python_scripting.PythonScriptingTools', 'execute_python',
                {'script': {'content': code, 'language': 'Python'}})


execute("assert unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level('/Game/GeneratedLocal/Maps/L_BeachPreview')")
time.sleep(5)
views = [('spawn', (19000, 0, 280), 0, -5, 90),
         ('shore', (3000, -10500, 260), -65, -5, 90),
         ('lanikai', (117323, 39530, 375), 4.79, 0, 55)]
for height in (0, 70, 76):
    execute("a=[x for x in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() "
            "if x.get_actor_label()=='Ocean plane - datum and material approximation']; assert len(a)==1; "
            f"p=a[0].get_actor_location(); p.z={height}; a[0].set_actor_location(p,False,True)")
    time.sleep(3)
    for label, pos, yaw, pitch, fov in views:
        result = call('SceneCaptureToolset.SceneCaptureToolset', 'Capture', {
            'world': {'refPath': '/Game/GeneratedLocal/Maps/L_BeachPreview.L_BeachPreview'},
            'camera': {'location': dict(zip(('x', 'y', 'z'), pos)),
                       'rotation': {'pitch': pitch, 'yaw': yaw, 'roll': 0},
                       'projectionMode': 'Perspective', 'fOV': fov},
            'mode': 'Lit', 'options': {'width': 1600, 'height': 900, 'screenPercentage': 1, 'visualizationSubMode': ''}})
        images = [item for item in result.get('result', {}).get('content', []) if item.get('type') == 'image']
        if len(images) != 1:
            raise RuntimeError('Expected one captured image')
        (ROOT / f'reports/local/water-art-{height}-{label}.png').write_bytes(base64.b64decode(images[0]['data']))
        print(height, label, flush=True)
print('Unsaved visual comparison complete; no collision or datum changes.')
