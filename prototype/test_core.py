import unittest,tempfile
from pathlib import Path
import numpy as np,pandas as pd
import core,demo
class TestCore(unittest.TestCase):
    def test_counts(self):
        for n in [1,2,10,50,1000]:
            x,s,m,notes=core.align(demo.make(n),step=.2)
            self.assertEqual(len(s),n);self.assertEqual(m['torque'].shape,(n,len(x))); self.assertTrue(np.isfinite(m['torque'][0]).any())
    def test_interpolation(self):
        np.testing.assert_allclose(core.interpolate([1,3],[2,6],np.array([0,1,2,3,4])),[np.nan,2,4,6,np.nan],equal_nan=True)
        self.assertTrue(np.isnan(core.interpolate([0,1,2],[1,np.nan,3],np.array([.5,1.5]))).all())
        self.assertTrue(np.isnan(core.interpolate([0,2],[1,3],np.array([1.]),1.)[0]))
    def test_stats(self):
        a=np.array([[1.,2],[3,4],[5,np.nan]]);n,mu,sd,_=core.stats(a)
        np.testing.assert_equal(n,[3,2]);np.testing.assert_allclose(mu,[3,3]);np.testing.assert_allclose(sd,[2,2**.5]);n,r=core.pearson(a,2*a);self.assertAlmostEqual(r[0],1);self.assertTrue(np.isnan(r[1]))
        self.assertTrue(np.isnan(core.stats(a[:1])[2]).all());self.assertTrue(np.isnan(core.stats(a[:0])[1]).all())
    def test_ref_range(self):
        s=demo.make(3); s[-1].data['x']*=.5
        x,ss,m,_=core.align(s,step=.1); self.assertGreater(x[-1],35);self.assertTrue(np.isnan(m['torque'][-1,-1]))
    def test_cycles(self):
        d=pd.DataFrame({'t':np.arange(100),'x':np.arange(100),'v':np.ones(100),'torque':np.ones(100),'trigger':np.isin(np.arange(100),[20,50,80]).astype(int),'cycle':np.repeat(['a','b'],50)})
        a=core.normalize(d,{'time':'t','x':'x','v':'v','torque':'torque','trigger':'trigger','cycle':'cycle'},1,'ms');s=core.split_cycles(a,'test','trigger',10,10);self.assertEqual(len(s),3);self.assertTrue(all((v.data.t==0).sum()==1 for v in s));self.assertEqual(len(core.split_cycles(a,'test','cycle')),2)
    def test_return_and_reversal(self):
        x,s,m,_=core.align(demo.make(10),'return',step=.1);self.assertEqual(len(s),10)
        with self.assertRaises(ValueError):core.monotonic(pd.DataFrame({'x':[0,1,.5,2]}),1,.1)
    def test_io(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'a.hcwave';s=demo.make(3);core.save_project(p,s,{'step':'0.1'});q,c=core.load_project(p);self.assertEqual(len(q),3);np.testing.assert_equal(q[0].data.x.to_numpy(),s[0].data.x.to_numpy());self.assertEqual(c['step'],'0.1')
            d=pd.DataFrame({'实际位置':[0,1,2],'实际速度':[1,1,1],'转矩':[0,1,2]})
            for ext in ['csv','xlsx']:
                p=Path(td)/('a.'+ext);(d.to_csv(p,index=False,encoding='utf-8-sig') if ext=='csv' else d.to_excel(p,index=False)); a=core.read_table(p);np.testing.assert_equal(a.values,d.values)
if __name__=='__main__':unittest.main(verbosity=2)
