"""Tessellate one artistic water cell while preserving neighboring triangles.

Exports a single continuous visual mesh. No terrain, collision, tide or datum
changes are implied. Run in Blender background with a fresh output path.
"""
from collections import Counter
from pathlib import Path
import json
import bpy

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'data/derived/water_transition_experiment/moving_water_trial'
if OUT.exists() or not bpy.app.background or bpy.data.filepath: raise RuntimeError('Use fresh background Blender and unused output')
xs=[-10000,100,120,200,220,1100,1150,1280,1330,10000]
ys=[-10000,-100,-80,-20,0,295,345,465,515,10000]
vertices=[]; lookup={}
def vertex(x,y,z):
    key=(round(x,6),round(y,6),round(z,6))
    if key not in lookup:
        lookup[key]=len(vertices); vertices.append((x,-y,z))
    return lookup[key]
def height(x,y):
    if 1150<=x<=1280 and 345<=y<=465:return -.06
    if 120<=x<=200 and -80<=y<=-20:return .065
    return 0.
grid={(x,y):vertex(x,y,height(x,y)) for y in ys for x in xs}
faces=[]
for j,(y0,y1) in enumerate(zip(ys,ys[1:])):
    for i,(x0,x1) in enumerate(zip(xs,xs[1:])):
        if (x0,x1,y0,y1)==(120,200,-80,-20):
            for jj in range(120):
                for ii in range(160):
                    x=x0+ii*.5; y=y0+jj*.5
                    a=vertex(x,y,.065); b=vertex(x+.5,y,.065); c=vertex(x,y+.5,.065); d=vertex(x+.5,y+.5,.065)
                    faces.extend(((a,c,b),(b,c,d)))
            continue
        a=grid[x0,y0]; b=grid[x1,y0]; c=grid[x0,y1]; d=grid[x1,y1]
        for triangle in ((a,c,b),(b,c,d)):
            split=None
            for k in range(3):
                p,q=triangle[k],triangle[(k+1)%3]
                px,py,pz=vertices[p]; qx,qy,qz=vertices[q]
                on_x=(abs(px-qx)<1e-7 and px in (120,200) and set((round(-py,5),round(-qy,5)))=={-80,-20})
                on_y=(abs(py-qy)<1e-7 and -py in (-80,-20) and set((round(px,5),round(qx,5)))=={120,200})
                if on_x or on_y:
                    if split: raise RuntimeError('Unexpected multiple split edges')
                    steps=120 if on_x else 160
                    edge=[vertex(px+(qx-px)*t/steps,-(py+(qy-py)*t/steps),pz+(qz-pz)*t/steps) for t in range(steps+1)]
                    split=(edge,triangle[(k+2)%3])
            if split:
                edge,r=split
                faces.extend((edge[k],edge[k+1],r) for k in range(len(edge)-1))
            else: faces.append(triangle)
edges=Counter(tuple(sorted((a,b))) for face in faces for a,b in zip(face,(face[1],face[2],face[0])))
if any(n>2 for n in edges.values()): raise RuntimeError('Nonmanifold edges in generated water mesh')
boundary=sum(n==1 for n in edges.values())
if boundary!=36: raise RuntimeError('Unexpected open edges: '+str(boundary))
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
mesh=bpy.data.meshes.new('MovingWaterTrial'); mesh.from_pydata(vertices,[],faces); mesh.update()
obj=bpy.data.objects.new('MovingWaterTrial',mesh); bpy.context.collection.objects.link(obj); bpy.context.view_layer.objects.active=obj; obj.select_set(True)
uv=mesh.uv_layers.new(name='UVMap')
for poly in mesh.polygons:
    for li in poly.loop_indices:
        x,by,_=vertices[mesh.loops[li].vertex_index]; uv.data[li].uv=((x+10000)/20000,(-by+10000)/20000)
OUT.mkdir(parents=True)
bpy.ops.export_scene.fbx(filepath=str(OUT/'moving_water.fbx'),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',apply_unit_scale=True,add_leaf_bones=False)
report={'vertices':len(vertices),'faces':len(faces),'boundary_edges':boundary,'nonmanifold_edges':0,'tessellated_cell_m':[120,-80,200,-20],'grid_step_m':.5,'note':'Visual local tessellation only; water height and any future motion are artistic.'}
(OUT/'manifest.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8'); print(json.dumps(report,indent=2))
