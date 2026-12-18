"""Generate clearly labeled synthetic traces for functional tests only."""
import numpy as np
import pandas as pd
from pathlib import Path
import core

def make(n=10):
    rng=np.random.default_rng(160); samples=[]
    for i in range(n):
        t=np.arange(0,1001,dtype=float); end=37.5+rng.normal(0,.012); duration=380+rng.integers(-8,9)
        p=np.clip((t-50)/duration,0,1); r=np.clip((t-600)/350,0,1); x=end*(p*p*(3-2*p)-r*r*(3-2*r)); v=np.gradient(x)*1000
        torque=.3+.002*v+np.maximum(x-34,0)**1.2*(1+rng.normal(0,.05))+.03*np.sin(t/8+i)
        if i==n-1:torque+=.8*np.exp(-((x-36.5)/.3)**2)
        d=pd.DataFrame({'t':t,'row':np.arange(len(t)),'x':x,'v':v,'torque':torque,'torque_raw':torque,'x_set':x+.001*np.sin(t/10),'v_set':v+.05,'cfm':np.maximum(x-34,0)*100,'trigger':(t>=50+duration).astype(int)})
        d['x_err']=d.x_set-d.x;d['v_err']=d.v_set-d.v
        samples.append(core.Sample(f'模拟端子{i+1:04d}',d,'待测' if i==n-1 and n>1 else '参考','模拟数据，非现场数据'))
    return samples

if __name__=='__main__':
    here=Path(__file__).parent
    s=make();core.save_project(here/'DEMO_10_模拟数据.hcwave',s,{'torque_unit':'N·m','velocity_unit':'mm/s','step':'0.05','chart':'波形叠加','phase':'down'})
    df=[]
    for i,a in enumerate(s):
        d=a.data.copy();d['cycle']=i+1;d['t']+=i*1100;df.append(d)
    pd.concat(df,ignore_index=True).to_csv(here/'DEMO_10_模拟数据.csv',index=False,encoding='utf-8-sig')
