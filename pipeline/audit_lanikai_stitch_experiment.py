"""Audit shared edges among experimental coarse, fine and seam OBJ meshes."""
from collections import Counter
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
files = {
    'coarse': ROOT / 'data/derived/noaa_10335_lanikai_cutout_experiment/aoi_10m.obj',
    'fine': ROOT / 'data/derived/noaa_10335_lanikai_experiment/lanikai_1m_inset.obj',
    'seam': ROOT / 'data/derived/noaa_10335_lanikai_experiment/lanikai_stitch.obj',
}

def edges(path):
    vertices = [None]
    counter = Counter()
    with path.open(encoding='ascii') as f:
        for line in f:
            if line.startswith('v '):
                values = line.split()
                vertices.append(tuple(float(v) for v in values[1:4]))
            elif line.startswith('f '):
                parts = line.split()[1:]
                if len(parts) != 3:
                    raise ValueError('Expected triangles only')
                points = [vertices[int(item.split('/')[0])] for item in parts]
                for a, b in ((points[0], points[1]), (points[1], points[2]), (points[2], points[0])):
                    if a == b:
                        raise ValueError('Degenerate edge')
                    counter[tuple(sorted((a, b)))] += 1
    return counter

counts = {name: edges(path) for name, path in files.items()}
if any(count > 2 for name in counts for count in counts[name].values()):
    raise RuntimeError('Non-manifold edge inside a component')
boundary = {name: {edge for edge, count in counter.items() if count == 1}
            for name, counter in counts.items()}
shared_coarse = boundary['seam'] & boundary['coarse']
shared_fine = boundary['seam'] & boundary['fine']
if not shared_coarse or not shared_fine:
    raise RuntimeError('Connector does not meet both coarse and fine boundaries')
if shared_coarse & shared_fine:
    raise RuntimeError('One seam edge meets both meshes unexpectedly')
unmatched = boundary['seam'] - shared_coarse - shared_fine
combined = counts['coarse'] + counts['fine'] + counts['seam']
if any(count > 2 for count in combined.values()):
    raise RuntimeError('Combined mesh has an edge with more than two incident triangles')
report = {'coarse_attachment_edges': len(shared_coarse),
          'fine_attachment_edges': len(shared_fine),
          'unmatched_seam_boundary_edges': len(unmatched),
          'unmatched_edges_local_m': sorted(unmatched),
          'combined_nonmanifold_edges': 0,
          'limitations': 'Exact rounded OBJ XYZ edge incidence only. Unmatched edges include no-data boundaries and require individual review; this does not prove geometric coverage, no T-junctions, collision, or walkability.'}
out = ROOT / 'reports/local/lanikai-stitch-edge-audit.json'
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
print(json.dumps(report, indent=2))
