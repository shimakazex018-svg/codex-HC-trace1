"""Compare release exports and independently reconstruct both branches from saved sessions."""
from pathlib import Path
import sys,json,hashlib,csv,importlib.util
import numpy as np
import core
base=Path(sys.argv[1])
new=Path(sys.argv[2])
spec=importlib.util.spec_from_file_location("baseline_core",sys.argv[3])
old=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=old
spec.loader.exec_module(old)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
assert sha(Path(core.__file__))==sha(Path(old.__file__))
print('core.py SHA256',sha(Path(core.__file__)))
log=[]
def match(field,before,after):
    assert before==after,(name,field,before,after)
    log.append([name,field,before,after])
def digest(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
for f in sorted(Path('data').glob('*')):
    name=f.stem
    left,right=base/name,new/name
    for p in [left,right]:
        assert json.loads((p/'input.json').read_text(encoding='utf8'))['sha256']==sha(f)
    for file in ['cycles.csv','statistics.csv','neighbors.csv','comparison.csv']+[p.name for p in left.glob('aligned_*.csv')]:
        match(file,sha(left/file),sha(right/file))
    for i in range(9):assert next(right.glob(str(i)+'_*.png')).stat().st_size>1000
    a,opts=old.load_project(left/'session.hcwave')
    b,settings=core.load_project(right/'session.hcwave')
    for k in ['phase','channel','mode','step','gap','direction','reversal','peak','band']:
        assert opts[k]==settings[k]
    for x,y in zip(a,b,strict=True):
        assert (x.name,x.group,x.bounds)==(y.name,y.group,y.bounds)
        for phase in ['full','hold']:
            match(x.name+' '+phase,digest(old.phase_data(x.data,phase).values),digest(core.phase_data(y.data,phase).values))
    for phase in ['down','return']:
        def compute(engine,ss):
            g,items,m,_=engine.align([i for i in ss if i.group!='排除'],phase,step=float(opts['step']),max_gap=float(opts['gap']))
            out={'grid':g,**m}
            for k,v in m.items():
                for suffix,val in zip(['N','mean','sd','percentiles'],engine.stats(v)):
                    out[k+'_'+suffix]=val
            out['paired'],out['pearson']=engine.pearson(m['v'],m['torque'])
            return out
        m1,m2=compute(old,a),compute(core,b)
        assert m1.keys()==m2.keys()
        for k in m1:
            assert m1[k].shape==m2[k].shape
            match(phase+' '+k,digest(m1[k]),digest(m2[k]))
        print(name,phase,m1['torque'].shape,'exact',len(m1))
with (new/'baseline_hashes.csv').open('w',encoding='utf-8-sig',newline='') as fp:
    w=csv.writer(fp);w.writerow(['input','item','before','after']);w.writerows(log)
print('PASS',len(log),'exact pairs')
