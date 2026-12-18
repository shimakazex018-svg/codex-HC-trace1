from pathlib import Path
import gzip, hashlib, shutil, zipfile, os
os.chdir(Path(__file__).resolve().parent)
def check(fp, expected):
    with fp.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest()!=expected:
            raise ValueError(str(fp))
for line in Path('PUBLIC_SHA256.txt').read_text(encoding='utf8').splitlines():
    digest,name=line.split('  ',1)
    check(Path(name),digest)
for f in Path('data').glob('*.csv.gz'):
    target=f.with_suffix('')
    if not target.exists():
        with gzip.open(f) as src,target.open('xb') as dest:
            shutil.copyfileobj(src,dest)
with zipfile.ZipFile('HaichangWave_Windows.zip') as z:
    for name in z.namelist():
        if name.startswith('release/') and not Path(name).exists():
            z.extract(name)
for line in Path('SHA256SUMS.txt').read_text(encoding='utf8').splitlines():
    digest,name=line.split('  ',1)
    check(Path('使用说明.md') if name=='README.md' else Path(name),digest)
print('Verified all original delivery files')
