"""Independent replay oracle. No imports from the product, numpy or pandas."""
import csv,math,statistics as st,datetime as dt,zipfile,re,hashlib
from pathlib import Path
from collections import Counter

def read(p):
    with open(p,encoding='utf-8-sig',newline='') as fp:return list(csv.DictReader(fp))
def write(p,results):
    with open(p,'w',encoding='utf-8-sig',newline='') as fp:
        w=csv.DictWriter(fp,results[0].keys());w.writeheader();w.writerows(results)
def excel_equal(f,original):
    with zipfile.ZipFile(f) as z, z.open('xl/worksheets/sheet1.xml') as sheet,open(original,encoding='gb18030') as ref:
        buf=b''; rows=csv.reader(ref);n=0
        while block:=sheet.read(1024*512):
            *parts,buf=(buf+block).split(b'</row>')
            for p in parts:
                cells=re.findall('<t>(.*?)</t>',p.decode())
                assert cells==next(rows),n
                n+=1
        assert next(rows,None) is None
        print(f,'Excel text cells exact',n)
def verify(f):
    out=root/f.stem
    records=read(out/'cycles.csv')
    src=f
    if f.suffix=='.xlsx':
        src=next(Path('data').glob('*空压.csv'))
        excel_equal(f,src)
    mat={}
    for k in ['v','torque']:
        with open(out/('aligned_'+k+'.csv'),encoding='utf-8-sig') as stream:
            rows=csv.reader(stream);grid=list(map(float,next(rows)[1:]));mat[k]={r[0]:r[1:] for r in rows}
    stats=read(out/'statistics.csv')
    targets=[min(range(len(grid)),key=lambda j:abs(grid[j]-x)) for x in [2,10,20,30,33,34,34.5,34.6,34.65,34.68]]
    points=[];tests=[];states=[];intervals=Counter()
    def check(label,j,expect,actual,sample=''):
        a=float(actual);ok=math.isclose(expect,a,rel_tol=1e-7,abs_tol=1e-9)
        tests.append(dict(id=sample,x=grid[j],metric=label,expected=expect,actual=a,error=abs(a-expect),passed=ok))
    with open(src,encoding='gb18030') as file:
        reader=csv.reader(file);header=next(reader);previous=None;last=None
        i=0;high=None;maxrun=run=0
        for rownum,row in enumerate(reader):
            timestamp=dt.datetime.fromisoformat(row[0])
            if last:intervals[round((timestamp-last).total_seconds()*1000)]+=1
            last=timestamp
            flag=int(row[-1])
            if high is not None and high!=flag:states.append((rownum,flag,float(row[3]),timestamp))
            high=flag
            if i>=len(records):continue
            rec=records[i];idx=rec['id']
            if rownum<int(rec['start']):continue
            if rownum==int(rec['start']):
                previous=None;pending=targets.copy();start=timestamp;maxrun=run=0;old=None
            run=run+1 if old==row[1:6] else 1;old=row[1:6];maxrun=max(maxrun,run)
            if rownum==int(rec['end']):
                rec['longest_identical_5_axis_rows']=maxrun
                assert abs(float(row[3])-.01)<.001
                i+=1
            if idx not in mat['v'] or rownum>int(rec['bottom']):continue
            x,v,q=map(float,row[3:6])
            if previous and x<=previous[1]:continue
            while pending and grid[pending[0]]<=x:
                j=pending.pop(0);l,x0,v0,q0=previous
                w=(grid[j]-x0)/(x-x0)
                a=(1-w)*v0+w*v;b=(1-w)*q0+w*q
                points.append(dict(id=idx,x=grid[j],left=l,right=rownum,x0=x0,x1=x,v0=v0,v1=v,q0=q0,q1=q,weight=w,v=a,torque=b))
                for k,y in [('v',a),('torque',b)]:check(k,j,y,mat[k][idx][j],idx)
            previous=rownum,x,v,q
    assert i==10
    write(out/'independent_cycles.csv',records)
    write(out/'neighbors.csv',points)
    rises=[edge for edge in states if edge[1]]
    assert len(rises)==20
    for rec,bot,end in zip(records,rises[::2],rises[1::2]):
        assert bot[0]==int(rec['bottom']) and bot[2]>34.69 and end[0]==int(rec['end'])
        release=next(e for e in states if e[0]>bot[0])
        assert release[0]==int(rec['release']) and abs((release[3]-bot[3]).total_seconds()*1000-float(rec['hold_ms']))<1e-6
    for j in targets:
        pts=[r for r in points if r['x']==grid[j]]
        assert len(pts)==len(mat['v'])
        for k in mat:
            y=[r[k] for r in pts]
            q=st.quantiles(y,n=100,method='inclusive')
            for label,z in zip(['N','mean','std','p05','p50','p95'],[len(y),st.mean(y),st.stdev(y),q[4],q[49],q[94]]):
                check(k+'_'+label,j,z,stats[j][k+'_'+label])
        check('paired_N',j,len(pts),stats[j]['paired_N'])
        check('r',j,st.correlation([r['v'] for r in pts],[r['torque'] for r in pts]),stats[j]['pearson_r'])
    write(out/'comparison.csv',tests)
    print(f,intervals,len(points),len(tests),max(t['error'] for t in tests),'failed',sum(not t['passed'] for t in tests),flush=True)
    assert all(t['passed'] for t in tests)
if __name__=='__main__':
    import sys
    root=Path(sys.argv[2]) if len(sys.argv)>2 else Path('validation')
    for f in sorted(Path('data').glob(sys.argv[1] if len(sys.argv)>1 else '*')):verify(f)

