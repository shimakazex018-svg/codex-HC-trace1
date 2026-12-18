import core,demo,numpy as np,pandas as pd,tempfile
from pathlib import Path
def test(name,a,b):
    print(name,'actual',a,'expected',b)
    np.testing.assert_allclose(a,b,atol=1e-9,rtol=1e-7,equal_nan=True)
def rejects(fn):
    try:fn()
    except ValueError as e: print('expected rejection, actual',e);return
    raise AssertionError()
z=np.nan
test('linear and outside',core.interpolate([0,2],[2,8],np.arange(-1,4)),[z,2,5,8,z])
test('gap',core.interpolate([0,2],[2,8],np.array([1]),1),[z])
test('NaN',core.interpolate([0,1,2],[2,z,8],np.array([.5,1.5])),[z,z])
a=np.array([[1.,1],[3,2],[5,z]])
n,m,s,q=core.stats(a)
test('N',n,[3,2]);test('mean',m,[3,1.5]);test('sample std',s,[2,2**-.5]);test('q',q[:,0],[1.2,3,4.8])
test('paired',core.pearson(a,-a)[1],[-1,z]);test('singleton',core.stats(a[:1])[2],[z,z])
test('constant',core.pearson(a,a*0+.1)[1],[z,z])
rejects(lambda:core.monotonic(pd.DataFrame({'x':[0,1,.5,3]})))
d=pd.DataFrame(dict(x=range(30),v=range(30),torque=range(30),time=np.arange(30)*500,trigger=np.isin(np.arange(30),[4,15,25]).astype(int)))
mapping={k:k for k in d}
t=core.normalize(d,mapping,None,'us',.5,2)
test('500us, scale',[t.t.iloc[1],t.v.iloc[1],t.torque.iloc[1]],[.5,2,.5])
test('1ms',core.normalize(d,mapping,1).t.iloc[1],1)
rejects(lambda:core.normalize(d,mapping))
rejects(lambda:core.normalize(d.iloc[::-1],mapping,None,'ms'))
test('edges',[len(i.data) for i in core.split_cycles(t,'a','trigger',1,1)],[5]*3)
for n in (1,2,10,50,100,1000):
    samples=demo.make(n);x,ss,mat,_=core.align(samples,step=.2)
    test('N',len(ss),n)
    if n==2:
        ss[-1].data=ss[-1].data.iloc[:700].copy()
        ss[-1].data['x']*=.5
        x1,items,b,_=core.align(ss,step=.2)
        test('reference grid unchanged',np.array_equal(x,x1),True)
        test('reference only mean',np.nanmax(abs(core.stats(b['v'][:1])[1]-mat['v'][0])),0)
        test('limited stroke',b['v'][-1,-1],z)
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'check.hcwave'
            core.save_project(p,ss,{'view_start':1})
            reloaded,params=core.load_project(p)
            test('view and project',np.nanmax(abs(core.align(reloaded,step=.2)[2]['v']-b['v'])),0)
print('PASS')
