from pathlib import Path
import hashlib,zipfile,csv,json
run=Path('validation/run_20261218_151938')
def sha(f):
    with f.open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
assert (run/'windows.log').read_text(encoding='utf8').strip().endswith('PASS')
assert (run/'independent.log').read_text(encoding='utf8').count('failed 0')==5
total=0
for f in Path('data').glob('*'):
    p=run/f.stem
    assert sha(f)==json.loads((p/'input.json').read_text(encoding='utf8'))['sha256']
    assert len(list(p.glob('*.png')))==12
    with open(p/'comparison.csv',encoding='utf-8-sig') as h:
        rows=list(csv.DictReader(h));total+=len(rows);assert all(t['passed']=='True' for t in rows)
    if '空压' in f.stem:assert sha(p/'statistics.csv')==sha(next(run.glob('1215*空压/statistics.csv')))
assert total==1680
files=[Path(k) for k in 'app.py core.py demo.py replay.py README.md ACCEPTANCE_REPORT.md release-build.log requirements.txt environment.txt build.bat CODEX_HaichangWave_Task.md validation/prototype.log validation/sources.csv validation/unit-release.log validation/extra.log validation/excel_sources.csv stress/validation/windows.log validation/windows.log'.split()]
for d in [Path('tests'),run,Path('prototype'),Path('release'),Path('data')]:
    files.extend(f for f in d.rglob('*') if f.is_file() and '__pycache__' not in f.parts)
manifest=Path('SHA256SUMS.txt')
manifest.write_text(''.join(sha(f)+'  '+f.as_posix()+'\n' for f in files),encoding='utf8')
files.append(manifest)
for name in ['Review','Windows','Full']:
    dest=Path('HaichangWave_'+name+'.zip')
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=2) as z:
        for f in files:
            if name=='Review' and (f.parts[0] in ('data','release','prototype') or f.suffix=='.hcwave' or f.name.startswith('aligned_')):continue
            if name=='Windows' and f.parts[0] not in ('release','README.md','ACCEPTANCE_REPORT.md'):continue
            z.write(f)
    with zipfile.ZipFile(dest) as z:assert z.testzip() is None
    print(dest,dest.stat().st_size,sha(dest),flush=True)
