"""Dedicated --ui-test checks. Run from the project folder with the saved V1.0 evidence."""
import sys, time, traceback, platform
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, simpledialog, messagebox
from PIL import ImageGrab
import numpy as np
import core
from tooltip import PHASE, CHANNEL, BoundsDialog, option

def run(App,names):
    out=Path('ui-results')
    out.mkdir(exist_ok=True)
    root=tk.Tk()
    with (out/'ui.log').open('w',encoding='utf8',buffering=1) as f:
        def log(*args):print(*args,file=f,flush=True)
        errors=[]
        def error(*args):
            errors.append(str(args))
            log(*args)
        root.report_callback_exception=error
        messagebox.showerror=messagebox.showwarning=error
        try:
            log(sys.executable,platform.platform())
            a=App(root)
            root.geometry('1580x1090+40+70')
            root.attributes('-topmost',True)
            root.update()
            def wait(ms):
                flag=tk.BooleanVar(root)
                root.after(ms,flag.set,True)
                root.wait_variable(flag)
            def shot(name,w=root):
                root.update()
                wait(300)
                x,y=w.winfo_rootx(),w.winfo_rooty()
                ImageGrab.grab((x,y,x+w.winfo_width(),y+w.winfo_height())).save(out/(name+'.png'))
            def walk(w):
                for child in w.winfo_children():
                    yield child
                    yield from walk(child)
            def audit(w):
                count=0;options=0
                for c in walk(w):
                    if c.winfo_class() not in ('TEntry','TButton','TCombobox','Button','Entry','Checkbutton','TRadiobutton','Treeview'):continue
                    text=getattr(c,'tip_text','')
                    key=getattr(c,'help_key','')
                    log(c.winfo_class(),key,text)
                    assert text and c.bind('<Enter>'),str(c)
                    count+=1
                    if isinstance(c,ttk.Combobox):
                        for v in c['values']:
                            assert option(key,v),(key,v)
                            options+=1
                log('controls/options',count,options)
            controls={c.help_key:c for c in walk(root) if hasattr(c,'help_key')}
            assert controls['phase'].get()=='下压阶段' and controls['channel'].get()=='实际扭矩'
            base=Path('../validation/run_20261218_151938')
            if not base.exists():base=Path('validation/run_20261218_151938')
            old=next(base.glob('1215*空压/session.hcwave'))
            filedialog.askopenfilename=lambda **kw:str(old)
            a.load();root.update()
            assert len(a.samples)==10 and a.result is not None
            log('legacy',old,a.val('phase'),a.val('channel'))
            a.settings['chart'].set(names[1])
            for k in ['view_start','view_end']:a.settings[k].set('')
            a.calculate();root.update()
            audit(root)
            for title in ['表头','Excel工作表','编码','分隔符']:
                def close():
                    win=next(w for w in root.winfo_children() if isinstance(w,simpledialog.Dialog))
                    try:audit(win)
                    finally:win.cancel()
                root.after(150,close)
                simpledialog.askstring(title,title,parent=root)
            p=next(Path('data').glob('*空压.csv'))
            a.map_dialog([str(p)],0,0,core.read_table(p,preview=True))
            root.update()
            win=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
            audit(win);win.destroy();root.update()
            for k,labels in [('phase',PHASE),('channel',CHANNEL)]:
                box=controls[k]
                assert tuple(box['values'])==tuple(labels.values())
                root.tk.call('ttk::combobox::Post',str(box))
                root.update()
                shot(k)
                lb=str(box)+'.popdown.f.l'
                root.tk.call('event','generate',lb,'<Motion>','-x',6,'-y',6,'-warp',1)
                wait(150)
                root.tk.call('event','generate',lb,'<Motion>','-x',12,'-y',8)
                root.update();log('list motion',a.tips.active,root.tk.call('bind',lb,'<Motion>'))
                wait(2150)
                assert a.tips.popup and a.tips.active==(box,0),(k,a.tips.active)
                log('popup row',k,a.tips.popup.winfo_children()[0]['text'])
                root.tk.call('ttk::combobox::Unpost',str(box))
                root.update()
                assert not a.tips.popup
            def choose(k,i):
                c=controls[k];c.current(i);c.event_generate('<<ComboboxSelected>>')
                root.update()
            for i,k in enumerate(PHASE):
                choose('phase',i);a.calculate();root.update()
                assert a.val('phase')==k and (a.result is None)==(i>=2)
                log('phase',k,controls['phase'].get(),a.val('chart'))
            choose('phase',0);a.settings['chart'].set(names[1]);a.calculate()
            for i,k in enumerate(CHANNEL):
                choose('channel',i);a.draw();root.update()
                assert a.val('channel')==k
                np.testing.assert_allclose(a.ax.lines[0].get_ydata(),np.nanmean(a.result[2][k],axis=0),rtol=0,atol=0)
                log('mean exact',k,controls['channel'].get())
            choose('phase',1);choose('channel',2);a.calculate()
            target=out/'roundtrip.hcwave'
            filedialog.asksaveasfilename=filedialog.askopenfilename=lambda **kw:str(target)
            a.save();choose('phase',0);choose('channel',1);a.load();root.update()
            assert (a.val('phase'),a.val('channel'),controls['phase'].get(),controls['channel'].get())==('return','v','回程阶段','实际速度')
            log('project restore PASS')
            choose('phase',0);choose('channel',1);a.calculate();root.update()
            w=controls['step']
            for _ in range(20):
                w.event_generate('<Enter>');w.event_generate('<Leave>')
            assert not a.tips.job and not a.tips.popup
            start=time.monotonic()
            w.event_generate('<Motion>',warp=True,x=12,y=8)
            wait(100)
            if not a.tips.job:w.event_generate('<Enter>')
            wait(1650);assert not a.tips.popup
            while not a.tips.popup and time.monotonic()-start<3:wait(20)
            log('hover seconds',time.monotonic()-start)
            assert a.tips.popup and a.tips.active[0]==w
            shot('tooltip')
            w.event_generate('<Leave>');assert not a.tips.popup
            for e in ['<ButtonPress-1>','<FocusOut>']:
                wait(250);w.event_generate('<Enter>');wait(2150);log('hide test',e,a.tips.active);assert a.tips.popup
                w.event_generate(e);assert not a.tips.popup
                if 'Button' in e:w.event_generate('<ButtonRelease-1>')
            a.toolbar.zoom();assert a.toolbar.mode;a.toolbar.zoom();assert not a.toolbar.mode
            a.tree.selection_set('0');root.update()
            for g,n in [('待测',10),('排除',9),('参考',10)]:
                a.set_group(g);assert len(a.result[1])==n and a.samples[0].group==g
                log('group',g,n)
            original=a.samples[0].bounds
            def dialog(mode):
                win=next(w for w in root.winfo_children() if isinstance(w,BoundsDialog))
                try:
                    entries=win.entries
                    assert [float(e.get()) for e in entries]==[win.sample.data.t.iloc[i] for i in win.sample.bounds]
                    if mode=='cancel':
                        audit(win);shot('bounds',win)
                        for i,v in [(0,''),(1,'bad'),(2,'NaN'),(3,'-inf'),(0,'1e999'),(2,'-1'),(2,'0'),(3,'999999'),(0,'-999999'),(2,'.01')]:
                            values=['-100.5','0','20','100'];values[i]=v
                            for e,value in zip(entries,values):e.delete(0,'end');e.insert(0,value)
                            win.ok()
                            assert win.winfo_exists() and win.error.get() and values==[e.get() for e in entries]
                            log(values,win.error.get())
                        shot('invalid',win)
                        win.cancel()
                    elif mode=='close':root.tk.call(win.protocol('WM_DELETE_WINDOW'))
                    else:
                        entries[0].delete(0,'end');entries[0].insert(0,'-29990.5')
                        win.ok()
                        assert win.result and win.result[0]>0
                        log('confirmed',win.sample.name,win.result)
                finally:
                    if win.winfo_exists():win.cancel()
            for mode in ['cancel','close']:
                root.after(300,dialog,mode);a.revise()
                assert a.samples[0].bounds==original
                log(mode,'unchanged')
            a.tree.selection_set('0','1');root.update()
            def first():
                dialog('ok');root.after(300,dialog,'ok')
            root.after(300,first);a.revise();root.update()
            assert all(s.bounds[0]>0 for s in a.samples[:2])
            assert a.result is not None and len(a.result[1])==10 and not errors,errors
            a.fig.savefig(out/'recalculated.png')
            log('PASS')
        except BaseException:
            traceback.print_exc(file=f)
            raise
        finally:root.destroy()
