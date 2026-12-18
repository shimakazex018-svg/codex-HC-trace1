"""Windows integrated replay, using the production Tk callbacks."""
import tkinter as tk
from tkinter import filedialog,messagebox,simpledialog,ttk
from pathlib import Path
import numpy as np,pandas as pd,core,demo,psutil,sys,hashlib,platform,json,time,traceback,gc
from types import SimpleNamespace
from time import perf_counter as clock

def run(App,names):
    out=Path('validation')
    if (out/'windows.log').exists():out=out/time.strftime('run_%Y%m%d_%H%M%S')
    out.mkdir(exist_ok=True)
    with open(out/'windows.log','w',encoding='utf8',buffering=1) as log:
        def emit(*args):print(*args,file=log,flush=True)
        try:
            proc=psutil.Process()
            emit(time.ctime(),sys.executable,platform.platform(),platform.processor(),psutil.cpu_count(),psutil.virtual_memory().total)
            root=tk.Tk()
            app=App(root)
            def fail(*args,**kw):raise RuntimeError(args)
            messagebox.showerror=messagebox.showwarning=fail
            simpledialog.askinteger=lambda *args,**kw:1
            simpledialog.askstring=lambda *args,**kw:kw['initialvalue']
            def setval(**kw):
                for k,v in kw.items():app.settings[k].set(v)
            def paint():
                app.draw()
                app.canvas.draw()
                root.update()
                if '失败' in app.status.get():raise AssertionError(app.status.get())
            if '--stress' not in sys.argv and not (len(list(Path('data').glob('*.csv')))==3 and len(list(Path('data').glob('*.xlsx')))==2):
                raise RuntimeError('需要在项目根目录放置三份 CSV 和两份 Excel')
            for f in [] if '--stress' in sys.argv else sorted(Path('data').glob('*.csv'))+sorted(Path('data').glob('*.xlsx')):
                emit('start',f)
                dest=out/f.stem
                dest.mkdir(exist_ok=True)
                app.samples=[];app.current=None;app.result=None;app.import_notes=[];app.last_map={}
                setval(chart=names[1],view_start='',view_end='',phase='down',cursor='',step='.01',gap='.01')
                # Capture input at the real UI reader boundary, avoiding a second workbook parse.
                reader=core.read_table
                def capture(*args,**kw):
                    raw=reader(*args,**kw)
                    if len(raw)>30:
                        meta=dict(path=str(f.resolve()),bytes=f.stat().st_size,sha256=hashlib.sha256(f.read_bytes()).hexdigest(),rows=len(raw),columns=list(raw),mapping=core.inspect_trace(raw),units='Timestamp 日期 → ms，PLC mm，速度/转矩/其他原始值',encoding='GB18030' if f.suffix=='.csv' else 'xlsx')
                        (dest/'input.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf8')
                        if '空压' in f.stem:
                            ref=pd.read_csv(next(Path('data').glob('*空压.csv')),encoding='gb18030')
                            pd.testing.assert_frame_equal(raw,ref,check_exact=True,check_dtype=False)
                            emit('all cells equal',raw.shape)
                    return raw
                core.read_table=capture
                app.import_files([str(f.resolve())])
                win=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
                next(w for w in win.winfo_children() if isinstance(w,ttk.Button)).invoke()
                core.read_table=reader
                root.update()
                assert app.result is not None
                grid,ss,m,notes=app.result
                emit('cycles',len(app.samples),'included',len(ss),'M',len(grid))
                rows=[]
                for s in app.samples:
                    d=s.data
                    l,b,c,r=s.bounds
                    rows.append(dict(id=s.name,group=s.group,issue=s.issue,start=int(d.row.iloc[0]),bottom=int(d.row.iloc[b]),release=int(d.row.iloc[c]),end=int(d.row.iloc[r]),points=len(d),start_ms=d.absolute.iloc[0],bottom_ms=d.absolute.iloc[b],release_ms=d.absolute.iloc[c],end_ms=d.absolute.iloc[-1],hold_ms=d.t.iloc[c],x0=d.x.iloc[0],x1=d.x.iloc[-1],peak=d.x.max(),xmin=d.x.min(),torque_max=d.torque.max(),vmin=d.v.min(),vmax=d.v.max(),down=d.x.iloc[b]-d.x.iloc[0],back=d.x.iloc[-1]-d.x.iloc[c],hold_span=d.x.iloc[b:c+1].max()-d.x.iloc[b:c+1].min()))
                pd.DataFrame(rows).to_csv(dest/'cycles.csv',index=False,encoding='utf-8-sig')
                assert len(rows)==10 and len(ss)==(9 if '15s' in f.name else 10)
                assert all(r['down']>0 and r['back']<0 and abs(r['x1']-.01)<.01 for r in rows)
                before=core.stats(m['torque'])
                for i,name in enumerate(names):
                    setval(chart=name,phase='full' if not i else 'down')
                    if not i:app.calculate()
                    if i==1:app.calculate()
                    paint()
                    app.fig.savefig(dest/f'{i}_{name}.png',dpi=100)
                setval(chart=names[1],view_start='32',view_end='34.7')
                paint()
                np.testing.assert_allclose(app.ax.get_xlim(),[32,34.7])
                app.click(SimpleNamespace(inaxes=app.ax,xdata=34.6))
                setval(chart=names[5])
                paint()
                assert abs(grid[app.cursor_idx]-34.6)<.006
                px,py=app.ax.transData.transform(app.scatter_xy[0])
                app.click(SimpleNamespace(inaxes=app.ax,xdata=app.scatter_xy[0][0],x=px,y=py))
                paint()
                assert app.current==app.scatter_names[0]
                for a,b in zip(before,core.stats(app.result[2]['torque'])):np.testing.assert_array_equal(a,b)
                emit('9 charts, zoom, statistics, cursor, scatter OK',app.current)
                filedialog.askdirectory=lambda:str(dest)
                app.export()
                assert (dest/'statistics.csv').exists()
                project=dest/'session.hcwave'
                filedialog.asksaveasfilename=filedialog.askopenfilename=lambda **kw:str(project)
                app.save()
                app.samples=[];app.result=None
                app.load()
                np.testing.assert_array_equal(app.result[2]['torque'],m['torque'])
                emit('project and export OK')
                setval(phase='hold',view_start='',view_end='')
                app.calculate();paint();app.fig.savefig(dest/'hold.png')
                setval(phase='return',chart=names[1])
                app.calculate();paint()
                emit('return',len(app.result[1]),app.notes)
                app.fig.savefig(dest/'return.png')
                del ss,m,before
                gc.collect()
            app.samples=[];app.result=None;app.current=None
            setval(condition='普通',chart=names[1],phase='down',step='.05',gap='0')
            for n in [1,2,10,50,100,1000]:
                app.samples=demo.make(n);app.refresh_tree();app.last_config=app.config()
                t=clock();app.result=core.align(app.samples,step=.05)
                stats=core.stats(app.result[2]['torque'][:max(1,n-1)])
                u=clock();paint();v=clock()
                assert len(app.result[1])==n
                emit('synthetic N M compute_s render_s process_peak_bytes',n,len(app.result[0]),u-t,v-u,proc.memory_info().peak_wset)
            emit('PASS')
            root.destroy()
        except BaseException:
            traceback.print_exc(file=log)
            raise
