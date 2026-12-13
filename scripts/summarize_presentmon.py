"""Summarize a locally captured PresentMon CSV without inferring display FPS."""
import argparse
import csv
import json
from pathlib import Path
import statistics

parser=argparse.ArgumentParser()
parser.add_argument('csv_path',type=Path)
parser.add_argument('--activity', choices=('stationary', 'automated-walk'), default='stationary')
args=parser.parse_args()
with args.csv_path.open(newline='',encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
if not rows:raise ValueError('PresentMon CSV contains no frames')
def summary(column):
    vals=sorted(float(row[column]) for row in rows if row.get(column) not in ('','NA',None) and float(row[column])>0)
    if not vals:return None
    return {'n':len(vals),'median_ms':round(statistics.median(vals),3),'p95_ms':round(vals[int(.95*(len(vals)-1))],3),
            'p99_ms':round(vals[int(.99*(len(vals)-1))],3),'mean_ms':round(statistics.mean(vals),3)}
report={'activity':args.activity,'frame_records':len(rows),'process_ids':sorted({r['ProcessID'] for r in rows}),
        'present_modes':sorted({r['PresentMode'] for r in rows}),
        'between_presents':summary('MsBetweenPresents'),'gpu_time':summary('MsGPUTime'),
        'limitations':('Present intervals are not verified screen refresh rates. ' +
                       ('A stationary capture does not characterize walking or other scenes.' if args.activity == 'stationary' else
                        'An instrumented automated walk does not establish human input, a validated public route, other scenes, or continuous grounding.'))}
out=args.csv_path.with_suffix('.summary.json');out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps(report,indent=2))
