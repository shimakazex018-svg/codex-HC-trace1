import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('TkAgg')
from matplotlib.figure import Figure
from matplotlib.collections import LineCollection
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib import font_manager
import core

for font in ['Microsoft YaHei','SimHei','Noto Sans CJK SC','WenQuanYi Zen Hei','Arial Unicode MS']:
    if font in {f.name for f in font_manager.fontManager.ttflist}:
        matplotlib.rcParams['font.sans-serif']=[font,'DejaVu Sans']; break
matplotlib.rcParams['axes.unicode_minus']=False
LABELS={'following':'跟随误差','time':'时间戳','x':'PLC实际位置','v':'实际速度','torque':'转矩原始值','x_set':'设定位置','v_set':'设定速度','cfm':'CFM','encoder':'全闭环编码器','trigger':'触发（ABSDONEHOLD）','cycle':'周期编号','x_err':'位置误差','v_err':'速度误差'}
NAMES=['原始时间域','波形叠加','统计包络','偏差热力图','标准差','速度–转矩散点','三维关系','相关系数','原值热力图']

class App:
    def __init__(self,root):
        self.root=root; root.title('海昌160 · 波形分析 V1.0 · 离线分析'); root.geometry('1480x850'); root.minsize(1000,650)
        self.samples=[]; self.result=None; self.current=None; self.last_map={}; self.notes=[]
        self.settings={k:tk.StringVar(value=v) for k,v in dict(phase='down',direction='1',mode='common',start='',end='',step='0.01',reversal='0.01',peak='0.01',gap='0',view_start='',view_end='',cursor='',channel='torque',band='3',chart=NAMES[1],torque_unit='原始值',velocity_unit='原始值',condition='普通',limit='50').items()}
        bar=ttk.Frame(root,padding=7); bar.pack(fill='x')
        for text,fn in [('导入 CSV / Excel',self.import_files),('导入文件夹',self.import_folder),('保存项目',self.save),('打开项目',self.load),('导出图表 / CSV',self.export),('查看处理日志',self.log),('重新计算',self.calculate)]: ttk.Button(bar,text=text,command=fn).pack(side='left',padx=3)
        body=ttk.Panedwindow(root,orient='horizontal'); body.pack(fill='both',expand=True)
        left=ttk.Frame(body,padding=8,width=300); right=ttk.Frame(body,padding=8); body.add(left,weight=0); body.add(right,weight=1)
        ttk.Label(left,text='样本管理 | 参考组用于统计，待测组仅叠加').pack(anchor='w')
        self.conditions=ttk.Combobox(left,textvariable=self.settings['condition'],state='readonly')
        self.conditions.pack(fill='x')
        self.conditions.bind('<<ComboboxSelected>>',lambda e:self.calculate())
        ttk.Button(left,text='修正选中周期的时间区间与分相',command=self.revise).pack(fill='x')
        lf=ttk.Frame(left); lf.pack(fill='both',expand=True,pady=4)
        self.tree=ttk.Treeview(lf,columns=('group','n'),show='tree headings',selectmode='extended',height=17); self.tree.heading('#0',text='周期'); self.tree.heading('group',text='组别'); self.tree.heading('n',text='行数'); self.tree.column('#0',width=210); self.tree.column('group',width=55); self.tree.column('n',width=65)
        scroll=ttk.Scrollbar(lf,command=self.tree.yview); self.tree.configure(yscrollcommand=scroll.set); self.tree.pack(side='left',fill='both',expand=True); scroll.pack(side='right',fill='y'); self.tree.bind('<<TreeviewSelect>>',self.select)
        gb=ttk.Frame(left); gb.pack(fill='x');
        for g in ['参考','待测','排除']: ttk.Button(gb,text=g,command=lambda g=g:self.set_group(g)).pack(side='left',expand=True,fill='x')
        ttk.Label(left,text='参考组不代表已经质检合格。\n双击或选择样本可高亮；改变组别后重新计算。',wraplength=310).pack(anchor='w',pady=6)
        params=ttk.LabelFrame(right,text='分析参数（PLC位置坐标，不等于机械末端位置）',padding=5); params.pack(fill='x')
        fields=[('阶段','phase',['down','return','hold','full']),('下压方向','direction',['1','-1']),('范围','mode',['common','union','manual']),('分析起点','start',None),('分析终点','end',None),('位置步长','step',None),('回退容差','reversal',None),('峰值邻域','peak',None),('最大插值间距（0不限）','gap',None)]
        for i,(label,key,choices) in enumerate(fields):
            f=ttk.Frame(params); f.grid(row=i//5,column=i%5,sticky='ew',padx=3,pady=2); ttk.Label(f,text=label).pack(anchor='w'); self.field(f,key,choices,15).pack(fill='x'); params.columnconfigure(i%5,weight=1)
        view=ttk.LabelFrame(right,text='显示参数（不改变统计基准）',padding=5); view.pack(fill='x',pady=4)
        for label,key,choices in [('显示起点','view_start',None),('显示终点','view_end',None),('位置游标','cursor',None),('通道','channel',['following','torque','v','x','x_set','v_set','x_err','v_err','cfm','encoder']),('三维条数 0全','limit',None),('包络','band',['1','2','3','P5–P95'])]:
            f=ttk.Frame(view); f.pack(side='left',padx=4); ttk.Label(f,text=label).pack(anchor='w'); self.field(f,key,choices,9).pack()
        ttk.Button(view,text='刷新显示',command=self.draw_safe).pack(side='left',padx=4)
        chartbar=ttk.Frame(right); chartbar.pack(fill='x',pady=3)
        for name in NAMES: ttk.Radiobutton(chartbar,text=name,value=name,variable=self.settings['chart'],command=self.draw_safe).pack(side='left',padx=3)
        self.fig=Figure(figsize=(10,6),dpi=100,layout='constrained'); self.canvas=FigureCanvasTkAgg(self.fig,master=right); self.canvas.get_tk_widget().pack(fill='both',expand=True); NavigationToolbar2Tk(self.canvas,right).update(); self.canvas.mpl_connect('button_press_event',self.click)
        self.status=tk.StringVar(value='请导入原始波形文件，或打开随附的模拟演示项目。'); ttk.Label(root,textvariable=self.status,wraplength=1450,padding=6).pack(fill='x')
    def field(self,parent,key,choices,width):
        if choices: return ttk.Combobox(parent,textvariable=self.settings[key],values=choices,state='readonly',width=width)
        return ttk.Entry(parent,textvariable=self.settings[key],width=width)
    def val(self,k): return self.settings[k].get()
    def num(self,k,optional=False):
        s=self.val(k).strip()
        return None if optional and not s else float(s)
    def import_folder(self):
        p=filedialog.askdirectory();
        if p: self.import_files([str(f) for f in sorted(Path(p).iterdir()) if f.suffix.lower() in ('.csv','.xlsx','.xls','.txt','.tsv') and not f.name.startswith('~$')])
    def import_files(self,paths=None):
        if paths is None: paths=filedialog.askopenfilenames(filetypes=[('波形文件','*.csv *.xlsx *.xls *.txt *.tsv'),('所有文件','*.*')])
        if not paths: return
        hdr=simpledialog.askinteger('表头','列名位于第几行？（从1开始）',initialvalue=1,minvalue=1,parent=self.root)
        if hdr is None:return
        sheet=simpledialog.askstring('Excel工作表','Excel工作表名称或从0开始的序号（CSV忽略）',initialvalue='0',parent=self.root)
        if sheet is None:return
        sheet=int(sheet) if sheet.isdigit() else sheet
        self.encoding=simpledialog.askstring('编码','CSV 编码，留空自动',initialvalue='') or ''
        self.sep=simpledialog.askstring('分隔符','留空自动，Tab 输入 tab',initialvalue='') or ''
        if self.sep=='tab':self.sep='\t'
        try: preview=core.read_table(paths[0],hdr-1,sheet,True,self.encoding,self.sep)
        except Exception as e: self.import_notes=getattr(self,'import_notes',[])+[str(e)];messagebox.showerror('预览失败',str(e));return
        self.map_dialog(paths,hdr-1,sheet,preview)
    def map_dialog(self,paths,hdr,sheet,df):
        win=tk.Toplevel(self.root);win.title('列映射与周期切分');win.geometry('860x730'); win.transient(self.root); win.grab_set()
        ttk.Label(win,text='请核对列名及单位。同一次批量导入使用相同映射；不同格式请分批导入。').pack(pady=8)
        box=ttk.Frame(win,padding=8);box.pack(fill='x'); cols=list(map(str,df.columns)); maps={}
        profile=core.inspect_trace(df); known=len(profile)>=8 and 'trigger' in profile
        hints={'following':['跟随误差'],'time':['time','时间'],'x':['actualposition','actposition','actpos','实际位置','反馈位置','x'],'v':['actualvelocity','actvelocity','actvel','实际速度','反馈速度','v'],'torque':['torque','转矩','扭矩'],'x_set':['setposition','设定位置','指令位置'],'v_set':['setvelocity','设定速度','指令速度'],'cfm':['cfm','压力'],'encoder':['encoder','编码器'],'trigger':['absdonehold'],'cycle':['cycle','周期编号']}
        for i,k in enumerate(core.CHANNELS):
            def norm(s):return ''.join(ch for ch in s.lower() if ch.isalnum())
            candidates=[c for c in cols if any(norm(h)==norm(c) or (len(norm(h))>2 and norm(h) in norm(c)) for h in hints[k])]
            default=self.last_map.get(k,''); default=default if default in cols else (candidates[0] if len(candidates)==1 else '')
            v=tk.StringVar(value=profile.get(k,default));maps[k]=v
            ttk.Label(box,text=LABELS[k]+(' *' if k in core.REQUIRED else '')).grid(row=i//2,column=(i%2)*2,sticky='w',pady=3); ttk.Combobox(box,textvariable=v,values=['']+cols,state='readonly',width=30).grid(row=i//2,column=(i%2)*2+1,padx=4)
        opts={k:tk.StringVar(value=v) for k,v in dict(dt='',time_mode='日期' if known else 'ms',torque_scale='1',velocity_scale='1',torque_unit=self.val('torque_unit'),velocity_unit=self.val('velocity_unit'),split='1215' if known else 'trigger' if maps['trigger'].get() else 'single',pre='2000',post='20000',group='参考').items()}
        for i,(k,label,choices) in enumerate([('dt','名义采样周期 ms',None),('time_mode','时间模式',['日期','index','ms','s','us']),('torque_scale','转矩倍率（1000=额定时0.00636）',None),('velocity_scale','速度倍率',None),('torque_unit','转矩显示单位',None),('velocity_unit','速度显示单位',None),('split','切分方式',['1215','single','trigger','cycle']),('pre','上升沿前 ms',None),('post','上升沿后 ms',None),('group','导入组',['参考','待测','排除'])]):
            r=i//2+6;c=i%2*2;ttk.Label(box,text=label).grid(row=r,column=c,sticky='w',pady=3); w=ttk.Combobox(box,textvariable=opts[k],values=choices,state='readonly',width=30) if choices else ttk.Entry(box,textvariable=opts[k],width=32);w.grid(row=r,column=c+1,padx=4)
        ttk.Label(win,text='1215=下压与回程双沿配对；single=每个文件一次；trigger=每个上升沿一次（时间零点为上升沿）；cycle=连续周期编号。\nindex=行号×名义周期，保留原时间列；不擅自修复时间戳。倍率与单位请在不同文件间保持一致。',wraplength=820).pack(padx=8,pady=5)
        preview=tk.Text(win,height=8,wrap='none');preview.pack(fill='both',expand=True,padx=8);preview.insert('1.0',df.head(6).to_string(index=False));preview.configure(state='disabled')
        def run():
            mapping={k:v.get() for k,v in maps.items()}; o={k:v.get() for k,v in opts.items()}; new=[]; errors=[]; logs=[]
            try:
                if self.samples and (o['torque_unit']!=self.val('torque_unit') or o['velocity_unit']!=self.val('velocity_unit')):raise ValueError('追加数据的显示单位必须与当前项目一致')
                for p in paths:
                    try:
                        raw=core.read_table(p,hdr,sheet,False,self.encoding,self.sep); raw.columns=raw.columns.map(str)
                        use={k:c for k,c in mapping.items() if c in raw or k in core.REQUIRED or k=='time'}
                        if o['split']=='1215' and known:
                            use={**core.inspect_trace(raw),**use}
                        a=core.normalize(raw,use,float(o['dt'] or 0),o['time_mode'],float(o['torque_scale']),float(o['velocity_scale']))
                        s=core.trace(a,p) if o['split']=='1215' else core.split_cycles(a,Path(p).stem,o['split'],float(o['pre']),float(o['post']),p,o['group'])
                        for item in s:
                            item.condition=core.condition(p)
                            if not item.issue:item.group=o['group']
                        logs.extend([str(use),str(o),str(core.quality(a))])
                        new.extend(s);logs.append(f'{p}: {len(raw)} 行 / {len(s)} 周期 / {o["time_mode"]}, dt={o["dt"]} ms；原始时间重复 {int(a.time_raw.duplicated().sum()) if "time_raw" in a else "未知"}')
                    except Exception as e:errors.append(f'{Path(p).name}: {e}')
                if not new:self.import_notes=getattr(self,'import_notes',[])+errors;raise ValueError('\n'.join(errors))
            except Exception as e:messagebox.showerror('导入失败',str(e),parent=win);return
            existing={s.name for s in self.samples}
            for s in new:
                name=s.name; n=2
                while s.name in existing:s.name=f'{name}@{n}';n+=1
                existing.add(s.name)
            self.settings['condition'].set(new[0].condition);self.samples.extend(new);self.last_map=mapping;self.import_notes=getattr(self,'import_notes',[])+logs+errors
            for k in ['torque_unit','velocity_unit']:self.settings[k].set(o[k])
            win.destroy();self.refresh_tree();self.calculate()
            if any(s.issue for s in new):self.status.set('存在不完整周期，已排除。详见处理日志。 '+self.status.get())
            if errors:messagebox.showwarning('部分文件未导入','\n'.join(errors[:15]))
        ttk.Button(win,text='确认导入并分析',command=run).pack(pady=8)
    def revise(self):
        for idx in self.tree.selection():
            s=self.samples[int(idx)]
            d=s.data
            text=simpledialog.askstring(s.name,'按相对毫秒输入 起点,下压结束,回程开始,终点。仅调整分相，保留原始点。',initialvalue=','.join(str(d.t.iloc[i]) for i in s.bounds))
            if not text:return
            try:
                v=[float(t) for t in text.split(',')]
                b=tuple(int(np.argmin(abs(d.t.to_numpy()-t))) for t in v)
                if len(b)!=4 or min(np.diff(b))<=0 or v[0]<d.t.min() or v[-1]>d.t.max():raise ValueError('时间必须在样本内严格递增')
                s.bounds=b;d.attrs['bounds']=b
            except Exception as e:messagebox.showerror('分相失败',str(e));return
        self.calculate()
    def refresh_tree(self):
        self.conditions['values']=sorted({s.condition for s in self.samples})
        self.tree.delete(*self.tree.get_children());
        for i,s in enumerate(self.samples):self.tree.insert('', 'end',iid=str(i),text=s.condition+' '+s.name,values=(s.group,len(s.data)))
    def select(self,_=None):
        ids=self.tree.selection(); self.current=self.samples[int(ids[-1])].name if ids else None
        if ids and self.val('condition')!=self.samples[int(ids[-1])].condition:
            self.settings['condition'].set(self.samples[int(ids[-1])].condition);self.calculate()
        elif self.samples:self.draw_safe()
    def set_group(self,g):
        for i in self.tree.selection(): self.samples[int(i)].group=g;self.tree.set(i,'group',g)
        self.calculate()
    def config(self):
        return tuple(self.val(k) for k in 'condition phase direction mode start end step reversal peak gap'.split())
    def calculate(self):
        self.result=None; self.notes=[]
        self.last_config=self.config()
        active=[s for s in self.samples if s.group!='排除' and s.condition==self.val('condition')]
        if not active:self.draw_safe();return
        try:
            if self.val('phase') in ('down','return'):
                self.result=core.align(active,self.val('phase'),int(self.val('direction')),self.val('mode'),self.num('start',True),self.num('end',True),self.num('step'),self.num('reversal'),self.num('peak'),self.num('gap')); self.notes=self.result[3]
                grid=self.result[0]; c=self.num('cursor',True)
                if c is None or not grid[0]<=c<=grid[-1]:self.settings['cursor'].set(f'{grid[len(grid)//2]:.8g}')
            else:self.settings['chart'].set(NAMES[0])
            self.draw_safe()
        except Exception as e:
            self.notes.append(str(e));self.settings['chart'].set(NAMES[0]);self.draw_safe();messagebox.showwarning('位置域计算未完成',str(e))
    def draw_safe(self):
        if self.samples and self.config()!=getattr(self,'last_config',None):
            self.calculate();return
        try:self.draw()
        except Exception as e:self.status.set('显示失败：'+str(e));self.canvas.draw_idle()
    def draw(self):
        self.fig.clear(); chart=self.val('chart'); ch=self.val('channel'); label='反馈转矩' if ch=='torque' else LABELS.get(ch,ch); unit=self.val('torque_unit') if ch=='torque' else self.val('velocity_unit') if ch in ('v','v_set','v_err') else 'mm' if ch in ('x','x_set','x_err') else '原始单位'
        ax=self.fig.add_subplot(111,projection='3d' if chart==NAMES[6] else None); self.ax=ax; self.scatter_names=[];self.heat_names=[]
        active=[s for s in self.samples if s.group!='排除' and s.condition==self.val('condition')]; info=f'导入 {len(self.samples)} 周期 | 参与 {len(active)} | 参考 {sum(s.group=="参考" for s in active)} | 待测 {sum(s.group=="待测" for s in active)}'
        if chart==NAMES[0]:
            lines=[]; test=[]
            for s in active:
                try:d=core.phase_data(s.data,self.val('phase'),int(self.val('direction')),self.num('peak'))
                except ValueError:continue
                if ch not in d:continue
                xy=d[['t',ch]].to_numpy(float)
                if s.name==self.current:ax.plot(*xy.T,color='red',lw=1.5,label=s.name,zorder=5)
                else:(lines if s.group=='参考' else test).append(xy)
            for ll,col in [(lines,'#397bb5'),(test,'#e08a24')]:
                if ll:ax.add_collection(LineCollection(ll,colors=col,alpha=.3,linewidths=.7))
            ax.autoscale();ax.set(xlabel='时间 (ms)',ylabel=f'{label} ({unit})',title='原始时间域 / '+self.val('phase'))
        elif self.result is None:ax.text(.5,.5,'请选择下压或回程，并重新计算位置域',ha='center',transform=ax.transAxes)
        else:
            x,ss,mats,_=self.result; groups=np.array([s.group for s in ss]); base=groups=='参考'; names=[s.name for s in ss]; sel=names.index(self.current) if self.current in names else None
            j=int(np.argmin(abs(x-(self.num('cursor',True) if self.num('cursor',True) is not None else x[len(x)//2])))); self.cursor_idx=j
            if ch not in mats and chart not in (NAMES[5],NAMES[6],NAMES[7]):raise ValueError('所选通道没有数据')
            a=mats.get(ch,mats['torque']);n,mu,sd,q=core.stats(a[base]);info+=f' | 插值 游标通道N={n[j]} | 位置域有效 {len(ss)}，参考有效 {int(base.sum())} | 网格 {len(x)} 点 | 游标 {x[j]:.6g} mm'
            if chart==NAMES[1]:
                for g,col in [('参考','#397bb5'),('待测','#e08a24')]:
                    idx=np.flatnonzero(groups==g); ll=[np.column_stack((x,a[i])) for i in idx if i!=sel]
                    if ll:ax.add_collection(LineCollection(ll,colors=col,alpha=min(.6,max(.035,8/max(len(ll),1))),linewidths=.8))
                if base.any():ax.plot(x,mu,'k',lw=1.4,label='参考均值')
                if sel is not None:ax.plot(x,a[sel],color='red',lw=1.6,label=names[sel]);
                ax.autoscale();ax.set_ylabel(f'{label} ({unit})')
            elif chart==NAMES[2]:
                if not base.any():ax.text(.5,.5,'没有参考样本',ha='center',transform=ax.transAxes)
                else:
                    band=self.val('band'); lo,hi=(q[0],q[2]) if band=='P5–P95' else (mu-float(band)*sd,mu+float(band)*sd)
                    ax.fill_between(x,lo,hi,where=n>=2,alpha=.25,label=band);ax.plot(x,mu,label='参考均值');
                for i in np.flatnonzero(~base):ax.plot(x,a[i],alpha=.35,color='#e08a24')
                if sel is not None:ax.plot(x,a[sel],color='red',lw=1.5,label=names[sel]);
                ax.set_ylabel(f'{label} ({unit})');ax2=ax.twinx();ax2.plot(x,n,':',color='gray',alpha=.6);ax2.set_ylabel('参考有效 N(x)')
            elif chart in (NAMES[3],NAMES[8]):
                z=a-mu if chart==NAMES[3] else a;self.heat_names=names
                if np.isfinite(z).any():
                    lim=max(float(np.nanpercentile(abs(z),98)),1e-12);im=ax.imshow(z,aspect='auto',interpolation='nearest',extent=(x[0]-(x[1]-x[0])/2,x[-1]+(x[1]-x[0])/2,len(ss)+.5,.5),cmap='RdBu_r',vmin=-lim,vmax=lim);self.fig.colorbar(im,ax=ax,label=f'{chart} ({unit})，颜色98%截幅');
                    if sel is not None:ax.axhline(sel+1,color='black',lw=1)
                else:ax.text(.5,.5,'无参考或有效数据',ha='center',transform=ax.transAxes)
                ax.set_ylabel('周期序号')
            elif chart==NAMES[4]:
                ax.plot(x,sd,label='样本标准差');ax.set_ylabel(f'标准差 ({unit})');ax2=ax.twinx();ax2.plot(x,n,':',color='gray',alpha=.6);ax2.set_ylabel('参考有效 N(x)')
            elif chart==NAMES[5]:
                v,t=mats['v'][:,j],mats['torque'][:,j]; valid=np.isfinite(v)&np.isfinite(t);self.scatter_names=[names[i] for i in np.flatnonzero(valid)];self.scatter_xy=np.column_stack([v[valid],t[valid]])
                ax.scatter(v[valid],t[valid],c=np.where(base[valid],'#397bb5','#e08a24'),s=24,alpha=.8)
                if sel is not None and valid[sel]:ax.scatter(v[sel],t[sel],c='red',s=65)
                nn,rr=core.pearson(mats['v'][base,j:j+1],mats['torque'][base,j:j+1]);ax.set(xlabel=f'速度 ({self.val("velocity_unit")})',ylabel=f'转矩 ({self.val("torque_unit")})',title=f'位置 {x[j]:.6g} mm | 参考配对 N={nn[0]} | r={rr[0]:.3f}');
            elif chart==NAMES[6]:
                indices=list(np.linspace(0,len(ss)-1,min(len(ss),int(self.val('limit')) or len(ss)),dtype=int));
                if sel is not None and sel not in indices:indices.append(sel)
                for i in indices:ax.plot(x,mats['v'][i],mats['torque'][i],color='red' if i==sel else '#397bb5' if base[i] else '#e08a24',alpha=1 if i==sel else .35,lw=1.5 if i==sel else .7)
                ax.set(xlabel='PLC位置 (mm)',ylabel=f'速度 ({self.val("velocity_unit")})',zlabel=f'转矩 ({self.val("torque_unit")})',title=f'显示 {len(indices)}/{len(ss)} 条三维轨迹')
            elif chart==NAMES[7]:
                nn,r=core.pearson(mats['v'][base],mats['torque'][base]);ax.plot(x,r,label='Pearson r');ax.set(ylim=(-1.05,1.05),ylabel='相关系数');ax2=ax.twinx();ax2.plot(x,nn,':',color='gray',alpha=.6);ax2.set_ylabel('参考配对 N(x)')
            if chart not in (NAMES[5],NAMES[6]):ax.set(xlabel='PLC实际位置 (mm)',title=chart+' / '+label);ax.axvline(x[j],color='gray',ls='--',lw=.8)
        if chart!=NAMES[5]:
            lo,hi=self.num('view_start',True),self.num('view_end',True)
            if lo is not None or hi is not None:ax.set_xlim(left=lo,right=hi)
        if chart!=NAMES[6]:
            ax.grid(alpha=.2); handles,labels=ax.get_legend_handles_labels()
            if handles:ax.legend(loc='best',fontsize=8)
        self.fig.suptitle(self.val('condition')+'  ·  '+('原始采样' if chart==NAMES[0] else '位置插值')+'  ·  '+(self.current or '全部')+'  蓝参考 / 橙待测',fontsize=10)
        self.status.set(self.val('condition')+' '+info+(' | 红色=选中；蓝色=参考，橙色=待测。小样本统计仅作探索。' if active else ''));self.canvas.draw_idle()
    def click(self,event):
        if event.inaxes is None or event.xdata is None:return
        if event.inaxes!=self.ax and self.val('chart') not in (NAMES[2],NAMES[4],NAMES[7]):return
        if getattr(self.canvas.toolbar,'mode',''):return
        chart=self.val('chart'); name=None
        if chart in (NAMES[3],NAMES[8]) and self.heat_names:
            i=int(round(event.ydata))-1
            if 0<=i<len(self.heat_names):name=self.heat_names[i]
        elif chart==NAMES[5] and self.scatter_names:
            pts=self.ax.transData.transform(self.scatter_xy);d=np.linalg.norm(pts-[event.x,event.y],axis=1);i=int(np.argmin(d));name=self.scatter_names[i] if d[i]<15 else None
        if name:
            i=next(i for i,s in enumerate(self.samples) if s.name==name);self.tree.selection_set(str(i));self.tree.see(str(i));self.current=name
        if chart in (NAMES[1],NAMES[2],NAMES[3],NAMES[4],NAMES[7],NAMES[8]):self.settings['cursor'].set(f'{event.xdata:.8g}')
        self.draw_safe()
    def log(self):
        win=tk.Toplevel(self.root);win.title('导入与位置域处理日志');win.geometry('900x500');t=tk.Text(win,wrap='word');t.pack(fill='both',expand=True);t.insert('1.0','\n'.join([core.summary(s) for s in self.samples]+getattr(self,'import_notes',[])+self.notes));t.configure(state='disabled')
    def save(self):
        p=filedialog.asksaveasfilename(defaultextension='.hcwave',filetypes=[('海昌波形项目','*.hcwave')]);
        if p:
            try:core.save_project(p,self.samples,{**{k:v.get() for k,v in self.settings.items()},'import_notes':getattr(self,'import_notes',[])});self.status.set('已保存 '+p)
            except Exception as e:messagebox.showerror('保存失败',str(e))
    def load(self):
        p=filedialog.askopenfilename(filetypes=[('海昌波形项目','*.hcwave')]);
        if not p:return
        try:
            samples,settings=core.load_project(p);self.samples=samples;self.current=None;self.import_notes=settings.get('import_notes',[])
            for k,v in settings.items():
                if k in self.settings:self.settings[k].set(v)
            self.refresh_tree();self.calculate()
        except Exception as e:messagebox.showerror('读取失败',str(e))
    def export(self):
        if self.samples and self.config()!=getattr(self,'last_config',None):self.calculate()
        try:self.draw()
        except Exception as e:messagebox.showerror('无法导出',str(e));return
        p=filedialog.askdirectory();
        if not p:return
        try:
            p=Path(p)
            if (p/'current_chart.png').exists() or (p/'statistics.csv').exists():
                from datetime import datetime
                p=p/datetime.now().strftime('Wave_%Y%m%d_%H%M%S_%f');p.mkdir()
            self.fig.savefig(p/'current_chart.png',dpi=160)
            if self.result:
                x,ss,mats,_=self.result;base=np.array([s.group=='参考' for s in ss]);df=pd.DataFrame({'position_plc_mm':x});
                for k,a in mats.items():
                    n,m,s,q=core.stats(a[base]);df[f'{k}_N']=n;df[f'{k}_mean']=m;df[f'{k}_std']=s;df[f'{k}_minus3s']=m-3*s;df[f'{k}_plus3s']=m+3*s;df[f'{k}_p05']=q[0];df[f'{k}_p50']=q[1];df[f'{k}_p95']=q[2];pd.DataFrame(a,index=[s.name for s in ss],columns=x).to_csv(p/f'aligned_{k}.csv',encoding='utf-8-sig')
                df['paired_N'],df['pearson_r']=core.pearson(mats['v'][base],mats['torque'][base]);df.to_csv(p/'statistics.csv',index=False,encoding='utf-8-sig');pd.DataFrame({'sample':[s.name for s in ss],'group':[s.group for s in ss],'source':[s.source for s in ss]}).to_csv(p/'samples.csv',index=False,encoding='utf-8-sig')
            (p/'analysis_log.txt').write_text('\n'.join(getattr(self,'import_notes',[])+self.notes),encoding='utf-8');self.status.set('已导出 '+str(p))
        except Exception as e:messagebox.showerror('导出失败',str(e))

if __name__=='__main__':
    import sys
    if '--validate' in sys.argv:
        import replay
        replay.run(App,NAMES)
        sys.exit()
    root=tk.Tk();app=App(root);root.mainloop()

