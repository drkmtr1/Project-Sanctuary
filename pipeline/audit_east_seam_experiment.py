"""Audit exact OBJ boundary incidence for the supported east seam."""
from collections import Counter
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
files={'coarse':ROOT/'data/derived/noaa_10335_preview/beach_5m.obj',
       'fine':ROOT/'data/derived/noaa_10335_shore/shore_1m.obj',
       'seam':ROOT/'data/derived/noaa_10335_east_seam_experiment/east_seam.obj'}
def edges(path):
    vertices=[None];counts=Counter()
    with path.open(encoding='ascii') as stream:
        for line in stream:
            if line.startswith('v '):
                vertices.append(tuple(round(float(x)*1000) for x in line.split()[1:4]))
            elif line.startswith('f '):
                face=[vertices[int(x.split('/')[0])] for x in line.split()[1:]]
                if len(face)!=3: raise ValueError('Expected triangles')
                for a,b in zip(face,face[1:]+face[:1]):
                    if a==b: raise ValueError('Degenerate edge')
                    counts[tuple(sorted((a,b)))]+=1
    return counts
counts={name:edges(path) for name,path in files.items()}
boundaries={name:{edge for edge,n in values.items() if n==1} for name,values in counts.items()}
coarse=boundaries['seam'] & boundaries['coarse']
fine=boundaries['seam'] & boundaries['fine']
unmatched=boundaries['seam']-coarse-fine
combined=counts['coarse']+counts['fine']+counts['seam']
bad=sum(n>2 for n in combined.values())
report={'coarse_attachment_edges':len(coarse),'fine_attachment_edges':len(fine),
        'unmatched_seam_boundary_edges':len(unmatched),'combined_nonmanifold_edges':bad,
        'unmatched_edges_xyz_mm':sorted(unmatched),
        'limitations':'Exact rounded OBJ XYZ edge incidence only; this does not establish collision or walkability.'}
out=ROOT/'reports/local/east-seam-edge-audit.json';out.parent.mkdir(parents=True,exist_ok=True)
out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='unmatched_edges_xyz_mm'},indent=2))
if len(coarse)!=29 or len(fine)!=145 or bad:
    raise RuntimeError('Unexpected attachment topology; inspect source changes')
