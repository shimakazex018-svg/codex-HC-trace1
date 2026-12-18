"""Position-domain waveform analysis. All coordinates use the supplied PLC units."""
from dataclasses import dataclass
from pathlib import Path
import json, warnings
import numpy as np
import pandas as pd

@dataclass
class Sample:
    name: str
    data: pd.DataFrame  # t (ms), x (PLC mm), v, torque; optional channels
    group: str = '参考'
    source: str = ''

CHANNELS = ['time','x','v','torque','x_set','v_set','cfm','encoder','trigger','cycle']
REQUIRED = ['x','v','torque']

def read_table(path, header=0, sheet=0, preview=False):
    path=Path(path)
    if path.suffix.lower() in ('.xlsx','.xls'):
        return pd.read_excel(path,header=header,sheet_name=sheet,nrows=30 if preview else None)
    if path.suffix.lower() not in ('.csv','.txt','.tsv'):
        raise ValueError('仅支持 CSV/TXT/TSV/XLSX/XLS')
    for enc in ('utf-8-sig','gb18030','utf-16'):
        try:
            # Detect delimiter on preview, then use fast C engine for large traces.
            import csv
            with open(path,encoding=enc,newline='') as f:
                for _ in range(header): next(f)
                line=f.readline(); line+=f.readline()
            try: sep=csv.Sniffer().sniff(line,delimiters=',;\t').delimiter
            except csv.Error: sep=','
            return pd.read_csv(path,header=header,sep=sep,encoding=enc,nrows=30 if preview else None,low_memory=False)
        except (UnicodeError, UnicodeDecodeError): continue
    raise ValueError('无法识别文件编码')

def numeric(series):
    if pd.api.types.is_numeric_dtype(series): return pd.to_numeric(series,errors='coerce')
    s=series.astype(str).str.strip().replace({'TRUE':'1','True':'1','true':'1','FALSE':'0','False':'0','false':'0'})
    return pd.to_numeric(s,errors='coerce')

def normalize(df, mapping, dt=1., time_mode='index', torque_scale=1., velocity_scale=1.):
    if dt<=0 or not np.isfinite(dt): raise ValueError('采样周期必须为正数')
    if not np.isfinite(torque_scale) or torque_scale==0 or not np.isfinite(velocity_scale) or velocity_scale==0: raise ValueError('倍率必须有限且非零')
    for k in REQUIRED:
        if not mapping.get(k): raise ValueError(f'必须映射 {k}')
    for k,c in mapping.items():
        if c and c not in df.columns: raise ValueError(f'未找到列 {c}')
    a=pd.DataFrame({'row':np.arange(len(df),dtype=int),'t':np.arange(len(df))*dt})
    if mapping.get('time'):
        a['time_raw']=numeric(df[mapping['time']]).to_numpy()
    if time_mode!='index':
        if 'time_raw' not in a: raise ValueError('时间戳模式需要映射时间列')
        t=a.time_raw.to_numpy(float)*({'ms':1.,'s':1000.,'us':.001}[time_mode])
        if not np.isfinite(t).all() or np.any(np.diff(t)<0): raise ValueError('时间戳缺失/回退，请核对或显式选行号×周期模式')
        a['t']=t-t[0]
    for k,c in mapping.items():
        if c and k not in ('time','cycle'):
            a[k]=numeric(df[c]).to_numpy()
    if mapping.get('cycle'): a['cycle']=df[mapping['cycle']].astype('string')
    if not len(a) or any(a[k].notna().sum()<2 for k in REQUIRED): raise ValueError('有效位置/速度/转矩少于2点')
    a['torque_raw']=a.torque.copy(); a['torque']*=torque_scale
    a['v']*=velocity_scale
    if 'v_set' in a: a['v_set']*=velocity_scale
    if 'x_set' in a: a['x_err']=a.x_set-a.x
    if 'v_set' in a: a['v_err']=a.v_set-a.v
    return a

def split_cycles(a,name,mode='single',pre=2000.,post=20000.,source='',group='参考'):
    if mode=='single': bounds=[(0,len(a),None)]
    elif mode=='cycle':
        if 'cycle' not in a: raise ValueError('周期编号列未映射')
        v=a.cycle.fillna('').astype(str).to_numpy()
        edges=np.r_[0,np.flatnonzero(v[1:]!=v[:-1])+1,len(a)]
        bounds=[(l,r,None) for l,r in zip(edges[:-1],edges[1:]) if v[l] not in ('','<NA>')]
    elif mode=='trigger':
        if 'trigger' not in a: raise ValueError('触发列未映射')
        if pre<=0 or post<=0: raise ValueError('触发前后窗口必须>0')
        t=a.t.to_numpy(); raw=a.trigger.to_numpy(float)
        active=raw>0.5
        edges=np.flatnonzero(active[1:] & ~active[:-1] & np.isfinite(raw[:-1]))+1
        if not len(edges): raise ValueError('未找到有效触发上升沿（首行高电平不视为上升沿）')
        bounds=[]
        for i,e in enumerate(edges):
            l=int(np.searchsorted(t,t[e]-pre,'left')); r=int(np.searchsorted(t,t[e]+post,'right'))
            if i: l=max(l,(edges[i-1]+e)//2+1)
            if i+1<len(edges): r=min(r,(e+edges[i+1])//2+1)
            bounds.append((l,r,e))
    else: raise ValueError('未知切分模式')
    out=[]
    for i,(l,r,e) in enumerate(bounds,1):
        d=a.iloc[l:r].copy().reset_index(drop=True)
        if len(d)<2: continue
        anchor=a.t.iloc[e] if e is not None else d.t.iloc[0]
        d['t']=d.t-anchor
        out.append(Sample(f'{name}#{i:03d}',d,group,source))
    if not out: raise ValueError('未切分出有效周期')
    return out

def phase_data(d, phase='down', direction=1, peak_tol=.01):
    if phase=='full': return d.copy()
    x=d.x.to_numpy(float)*direction
    if not np.isfinite(x).any(): raise ValueError('位置全为空')
    peak=np.nanmax(x)
    if peak-np.nanmin(x)<=peak_tol: raise ValueError('无足够位置行程')
    near=np.flatnonzero(x>=peak-peak_tol)
    first,last=int(near[0]),int(near[-1]); maxidx=int(np.nanargmax(x))
    if phase=='hold':
        if last<=first: raise ValueError('无可识别的近峰值停留段')
        return d.iloc[first:last+1].copy()
    if phase=='down':
        start=int(np.nanargmin(x[:maxidx+1])); out=d.iloc[start:maxidx+1].copy()
    elif phase=='return':
        # use last occurrence of maximum to avoid including an exact plateau
        p=int(np.flatnonzero(x==peak)[-1]); end=p+int(np.nanargmin(x[p:])); out=d.iloc[p:end+1].copy()
    else: raise ValueError('未知运动阶段')
    if len(out)<2: raise ValueError('该阶段不足2点')
    return out

def monotonic(d, sign=1, reversal_tol=.01):
    x=d.x.to_numpy(float)*sign
    if not np.isfinite(x).all(): raise ValueError('位置缺失；不跨缺失位置插值')
    env=np.maximum.accumulate(x)
    retreat=float(np.max(env-x))
    if retreat>reversal_tol+1e-12: raise ValueError(f'位置回退 {retreat:.6g} 超限 {reversal_tol:g}；请看原始时间域')
    keep=np.r_[True,np.diff(env)>0]
    if keep.sum()<2: raise ValueError('无单调有效行程')
    out=d.iloc[np.flatnonzero(keep)].copy()
    if sign<0: out=out.iloc[::-1].copy()
    return out, f'重复/微回退点 {len(d)-len(out)}，最大回退 {retreat:.6g}'

def interpolate(x,y,grid,max_gap=0.):
    x=np.asarray(x,float); y=np.asarray(y,float)
    # Interpolate only between adjacent finite source observations; no extrapolation.
    j=np.searchsorted(x,grid,side='left'); result=np.full(len(grid),np.nan)
    valid=(j<len(x)); exact=np.zeros(len(grid),bool)
    exact[valid]=np.isclose(x[j[valid]],grid[valid],rtol=0,atol=1e-10)
    result[exact]=y[j[exact]]
    use=(j>0)&(j<len(x))&~exact
    k=np.flatnonzero(use); l=j[k]-1; r=j[k]; gap=x[r]-x[l]
    ok=np.isfinite(y[l])&np.isfinite(y[r])&(gap>0)
    if max_gap>0: ok &= gap<=max_gap+1e-12
    k,l,r,gap=k[ok],l[ok],r[ok],gap[ok]
    result[k]=y[l]+(y[r]-y[l])*(grid[k]-x[l])/gap
    return result

def align(samples,phase='down',direction=1,mode='common',start=None,end=None,step=.01,reversal_tol=.01,peak_tol=.01,max_gap=0.):
    if step<=0 or reversal_tol<0 or peak_tol<0 or max_gap<0 or not np.isfinite([step,reversal_tol,peak_tol,max_gap]).all(): raise ValueError('步长/容差不合法')
    if phase not in ('down','return'): raise ValueError('位置域仅支持下压/回程')
    valid=[]; notes=[]
    for s in samples:
        try:
            d=phase_data(s.data,phase,direction,peak_tol)
            p,note=monotonic(d,direction if phase=='down' else -direction,reversal_tol)
            valid.append((s,p)); notes.append(f'{s.name}: {note}')
        except ValueError as e: notes.append(f'{s.name}: 排除位置域 — {e}')
    if not valid: raise ValueError('没有可对齐的波形。\n'+'\n'.join(notes[:15]))
    baseline=[p for s,p in valid if s.group=='参考']
    basis=baseline or [p for s,p in valid]
    lows=[p.x.iloc[0] for p in basis]; highs=[p.x.iloc[-1] for p in basis]
    lo=max(lows) if mode=='common' else min(lows); hi=min(highs) if mode=='common' else max(highs)
    if mode=='manual':
        if start is None or end is None: raise ValueError('手动范围需要起止位置')
        lo,hi=float(start),float(end)
    if not np.isfinite([lo,hi]).all() or hi<lo: raise ValueError('位置范围无交集或无效')
    m=int(np.floor((hi-lo)/step+1e-9))+1
    if m<2 or m>100000 or m*len(valid)>20000000: raise ValueError('位置网格过小/过大，调整范围或步长（最多2000万点/通道）')
    grid=lo+np.arange(m)*step
    keys=[k for k in ['v','torque','x_set','v_set','x_err','v_err','cfm','encoder'] if any(k in p for _,p in valid)]
    mats={k:np.array([interpolate(p.x,p[k],grid,max_gap) if k in p else np.full(m,np.nan) for s,p in valid]) for k in keys}
    return grid,[s for s,p in valid],mats,notes

def stats(a):
    a=np.asarray(a,float); n=np.isfinite(a).sum(axis=0)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',RuntimeWarning)
        mean=np.nanmean(a,axis=0); std=np.nanstd(a,axis=0,ddof=1)
        q=np.nanpercentile(a,[5,50,95],axis=0) if len(a) else np.full((3,a.shape[1]),np.nan)
    return n,mean,std,q

def pearson(a,b):
    a,b=np.asarray(a,float),np.asarray(b,float); mask=np.isfinite(a)&np.isfinite(b)
    n=mask.sum(0); x=np.where(mask,a,0); y=np.where(mask,b,0)
    mx=x.sum(0)/np.maximum(n,1); my=y.sum(0)/np.maximum(n,1)
    dx=np.where(mask,a-mx,0); dy=np.where(mask,b-my,0)
    den=np.sqrt((dx*dx).sum(0)*(dy*dy).sum(0)); r=np.full(len(n),np.nan)
    np.divide((dx*dy).sum(0),den,out=r,where=(n>=3)&(den>0)); return n,np.clip(r,-1,1)

def save_project(path,samples,settings):
    meta=[]; arrays={}
    for i,s in enumerate(samples):
        cols=[c for c in s.data if pd.api.types.is_numeric_dtype(s.data[c])]
        arrays[f'd{i}']=s.data[cols].to_numpy(float)
        meta.append({'name':s.name,'group':s.group,'source':s.source,'cols':cols})
    arrays['meta']=np.array(json.dumps({'version':1,'samples':meta,'settings':settings},ensure_ascii=False))
    with open(path,'wb') as f: np.savez_compressed(f,**arrays)

def load_project(path):
    with np.load(path,allow_pickle=False) as z:
        m=json.loads(str(z['meta'])); out=[]
        if m['version']!=1: raise ValueError('不支持的项目版本')
        for i,s in enumerate(m['samples']):
            out.append(Sample(s['name'],pd.DataFrame(z[f'd{i}'],columns=s['cols']),s['group'],s['source']))
        return out,m['settings']
