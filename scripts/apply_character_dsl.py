"""Apply the tracked movement graph to the running local UE 5.9 editor.

This modifies the template character and saves it; it refuses another project.
"""
import json
import argparse
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--project', default='unreal/Sanctuary/Sanctuary.uproject')
parser.add_argument('--port', type=int, default=8000)
parser.add_argument('--dsl', default='unreal/blueprints/first-person-eventgraph.dsl')
args = parser.parse_args()
project = (ROOT / args.project).resolve()
dsl_path = (ROOT / args.dsl).resolve()
if not project.is_relative_to(ROOT) or not dsl_path.is_relative_to(ROOT) or not 1 <= args.port <= 65535:
    raise ValueError('Project must be inside this workspace and port must be valid')
URL = f'http://127.0.0.1:{args.port}/mcp'
BLUEPRINT = '/Game/FirstPerson/Blueprints/BP_FirstPersonCharacter.BP_FirstPersonCharacter'


def send(payload, session=None):
    headers = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream'}
    if session:
        headers['Mcp-Session-Id'] = session
    with urlopen(Request(URL, json.dumps(payload).encode(), headers), timeout=60) as response:
        return response.headers, json.load(response)


headers, init = send({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                      'params': {'protocolVersion': '2025-11-25', 'capabilities': {},
                                 'clientInfo': {'name': 'Sanctuary-rebuild', 'version': '1'}}})
instance = init['result']['_meta']['com.epicgames.unrealengine/instance']
if Path(instance['projectFile']).resolve() != project:
    raise RuntimeError('Running editor does not match the requested project')
session = headers['Mcp-Session-Id']


def call(number, toolset, tool, arguments):
    _, response = send({'jsonrpc': '2.0', 'id': number, 'method': 'tools/call',
                        'params': {'name': 'call_tool', 'arguments': {'toolset_name': toolset,
                                   'tool_name': tool, 'arguments': arguments}}}, session)
    result = response['result']
    if result.get('isError'):
        raise RuntimeError(str(result['content']))
    return result.get('structuredContent', result)


dsl = dsl_path.read_text(encoding='utf-8')
print('write:', call(2, 'BlueprintToolsets.BlueprintDslToolset', 'Write',
                     {'assetPath': BLUEPRINT, 'scope': 'EventGraph', 'dsl': dsl}))
diagnostics = call(3, 'BlueprintToolsets.BlueprintToolset', 'CompileBlueprint',
                   {'blueprint': {'refPath': BLUEPRINT}})
print('compile:', diagnostics)
script = "unreal.get_editor_subsystem(unreal.EditorAssetSubsystem).save_asset('/Game/FirstPerson/Blueprints/BP_FirstPersonCharacter',False)"
print('save:', call(4, 'editor_toolset.toolsets.python_scripting.PythonScriptingTools', 'execute_python',
                    {'script': {'content': script, 'language': 'Python'}}))
