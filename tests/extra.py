from pathlib import Path
import numpy as np,pandas as pd,core,demo
def check(label,actual,expected):
    print(label,'actual',actual,'expected',expected)
    np.testing.assert_allclose(actual,expected,atol=1e-9,rtol=1e-7,equal_nan=True)
s=demo.make(3)
for c in s:c.data.attrs['bounds']=c.bounds=(50,420,600,950)
check('manual phases',[len(core.phase_data(s[0].data,k)) for k in ['full','down','hold','return']],[901,371,181,351])
a,b,m,_=core.align(s,mode='manual',start=-1,end=39,step=.01)
check('M manual',len(a),4001)
check('no extrapolation',m['v'][0,[0,-1]],[np.nan,np.nan])
s[-1].data['x']*=1.5
a,b,m,_=core.align(s,mode='union',step=.1)
check('union tail N all',np.isfinite(m['torque'][:,-1]).sum(),1)
check('union tail reference',core.stats(m['torque'][:2])[0][-1],0)
s=demo.make(3)
s[0].data.loc[200:210,'torque']=np.nan
x,b,m,_=core.align(s,step=.01)
check('missing at center',np.isnan(m['torque'][0,np.argmin(abs(x-s[0].data.x.iloc[205]))]),True)
s[1].data.loc[205:,'t']+=50
x,b,m,_=core.align(s,step=.01)
check('time hole',np.isnan(m['v'][1,np.argmin(abs(x-s[1].data.x.iloc[204:206].mean()))]),True)
d=pd.DataFrame({'x':[0,1,1,.995,2],'t':range(5)})
check('micro retreat keeps earliest',core.monotonic(d)[0].t,[0,1,4])
check('paired validity',core.pearson(np.array([[1.],[2],[3],[4]]),np.array([[2.],[np.nan],[6],[8]]))[0],[3])
for f in Path('data').glob('*.csv'):
    frame=core.read_table(f)
    a=core.normalize(frame,core.inspect_trace(frame),time_mode='日期')
    print(f,'constant runs',core.quality(a)['五通道连续不变超过10行'])
    samples=core.trace(a,f)
    for phase in ['down','return']:
        x,ss,m,notes=core.align([v for v in samples if not v.issue],phase,max_gap=.01)
        check(phase+' valid',[len(ss),np.isfinite(m['v']).sum(),np.isfinite(m['torque']).sum()],[9 if '15s' in f.name else 10,len(ss)*len(x),len(ss)*len(x)])
print('PASS')
