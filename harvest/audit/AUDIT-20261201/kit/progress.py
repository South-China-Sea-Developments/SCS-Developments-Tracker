"""Rewrite the bullet list of PROGRESS.md from the files, after a sitting."""
import json, os, collections, re
A = 'harvest/audit/AUDIT-20261201'
ch = json.load(open(f'{A}/kit/chunks.json')); F = json.load(open(f'{A}/findings.json')); B = json.load(open(f'{A}/batches.json'))
done = [c for c in ch if os.path.exists(f"{A}/parts/{c['chunk']}.tally.json")]; todo = [c for c in ch if c not in done]
conf = collections.Counter(f['confidence'] for f in F); fld = collections.Counter(f['field'] for f in F)
recs = 238 + sum(c['records'] for c in done)
s = open(f'{A}/PROGRESS.md').read()
a = s.index('- Reviewed so far:'); b = s.index('- Whole packets done'); c = s.index('- Jobs done under the lean brief:'); d = s.index('\n\n', s.index('- Jobs left:')) + 2   # only the status bullets; later sections are kept
mid = s[c:d]; note = mid[mid.index(' The `-r` jobs done before'):mid.index('- Jobs left:')]
nsrc = sum(1 for f in F if f["field"] == "source")
new = (f"- Reviewed so far: {recs} records; {len(F)} findings: {len(F) - nsrc} on the coding and {nsrc} proposed sources\n"
       f"  ({dict(conf)}; by field {dict(fld.most_common())}),\n"
       f"  every one accepted by `python -m pipeline.rereview rows`. Raw findings and tallies per job: `parts/`.\n"
       f"- Rows in the Re-review table: {len(F)} (batches 0–{len(B)-1}), compared field by field with `batches.json`\n"
       f"  after sending (`kit/verify_rows.py`).\n")
jobs = (f"- Jobs done under the lean brief: VN-2025-a, {', '.join(x['chunk'] for x in done)}.{note}"
        f"- Jobs left: {len(todo)} ({sum(x['records'] for x in todo)} records), in the order of `kit/chunks.json`;\n"
        f"  next: {', '.join(x['chunk'] for x in todo[:6])}.\n\n")
open(f'{A}/PROGRESS.md', 'w').write(s[:a] + new + s[b:c] + jobs + s[d:])
print(recs, len(F), dict(conf), len(todo), sum(x['records'] for x in todo), [x['chunk'] for x in todo[:5]])
