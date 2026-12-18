"""Presentation-only adapters for the V1.0 Tk interface."""
import math
import re
import tkinter as tk
from tkinter import ttk, simpledialog
import numpy as np

PHASE = dict(down='下压阶段', **{'return':'回程阶段'}, hold='保压阶段', full='完整周期')
CHANNEL = dict(following='跟随误差', torque='实际扭矩', v='实际速度', x='实际位置',
               x_set='设定位置', v_set='设定速度', x_err='位置误差', v_err='速度误差',
               cfm='CFM压力反馈', encoder='全闭环编码器')
BOUND = ('起点','下压结束','回程开始','终点')
HELP = {
'导入 CSV / Excel':'追加一个或多个波形文件。相同布局可批量导入，不同列布局请分批映射。',
'导入文件夹':'读取所选目录当前层的波形文件，不递归子目录。',
'保存项目':'将采样数据、分析参数、分组和日志保存为 .hcwave 项目。',
'打开项目':'用保存的项目替换当前会话。未保存的修改请先保存。',
'导出图表 / CSV':'导出当前图像和日志。有位置域结果时还导出矩阵、统计和样本清单。',
'查看处理日志':'查看源行、触发锚点、分相边界、导入质量和位置回退处理。',
'重新计算':'按当前工况、阶段及分析参数重新计算并刷新图表。',
'condition':'仅分析选定工况。空压、带料、15s 保压与普通组分别统计。',
'修正选中周期的时间区间与分相':'按选择顺序逐个核对四个相对时间。确认后吸附最近原始采样点，不改原始数据。',
'参考':'参与均值、标准差、包络等统计。参考组不代表已通过质量检测。',
'待测':'参与波形对比，不计入参考统计。',
'排除':'保留样本数据，不参与当前分析或绘图。',
'tree':'选择周期可高亮，按 Ctrl 多选。更改组别后自动重算。',
'phase':'下压和回程可用位置域。保压和完整周期使用原始时间域。切换后重新计算。',
'direction':'选择下压时 PLC 位置的变化方向。1 表示增加，-1 表示减小。',
'mode':'选择分析范围。共同范围取交集，完整范围取并集，手动范围需填写起止位置。',
'start':'手动分析范围的起始 PLC 位置，单位 mm，影响网格与统计。',
'end':'手动分析范围的结束 PLC 位置，单位 mm，影响网格与统计。',
'step':'将不同周期转换到统一位置网格，单位 mm。步长越小点数越多，不提高原始测量精度。',
'reversal':'允许的最大反向位移，单位 mm。重复或微退时保留首次到达点，超限则排除该位置分支。',
'peak':'按峰值自动分相时的近峰区间宽度，单位 mm。已有明确边界时使用已有边界。',
'gap':'相邻位置跨度超过此值时不插值，单位 mm。0 表示不限制位置跨度。',
'cursor':'以最接近输入位置的网格点绘制散点，单位 mm。也可点击位置图更新。',
'channel':'选择显示量。散点、三维与相关图固定使用实际速度和扭矩。',
'limit':'均匀抽取三维轨迹，另保留选中样本。0 显示全部，不改变计算样本数。',
'band':'参考均值上下若干倍样本标准差，或第 5 至第 95 百分位区间。',
'刷新显示':'应用显示参数。分析配置改变时也会重新计算。',
'原始时间域':'按相对时间 ms 查看当前阶段的原始采样。',
'波形叠加':'在同一 PLC 位置网格比较各周期，红色为当前选中样本。',
'统计包络':'显示参考均值、选定统计区间和参考有效样本数。',
'偏差热力图':'每行一个周期，颜色为该位置相对参考均值的偏差。',
'原值热力图':'显示各周期位置插值结果，不减参考均值。',
'标准差':'显示每个位置的参考样本标准差。有效样本不足两个时留空。',
'速度–转矩散点':'查看游标位置各周期的实际速度和扭矩。点击散点可选中对应样本。',
'三维关系':'查看 PLC 位置、实际速度与扭矩组成的三维轨迹。',
'相关系数':'逐位置计算参考样本实际速度与扭矩的 Pearson 线性相关系数。配对不足三组或零方差时不可用。',
'Home':'恢复图表初始视图。','Back':'返回上一个视图。','Forward':'前进到下一视图。',
'Pan':'拖动平移，右键拖动缩放。再次点击退出。','Zoom':'拖框放大，右键拖框缩小。再次点击退出。',
'Subplots':'打开子图间距和边距设置。','Save':'将当前图形另存为图像文件。',
'确认导入并分析':'按当前映射导入并分析。同批文件共用映射，倍率和单位请保持一致。',
'表头':'输入列名所在的行号，第一行为 1。','Excel工作表':'填写工作表名称或从 0 开始的序号。CSV 忽略此项。',
'编码':'指定 CSV 编码，例如 gb18030。留空自动尝试。','分隔符':'填写分隔符，制表符填 tab。留空自动检测。',
'dt':'按行号生成名义时间轴时必须填写正采样周期，单位 ms。','time_mode':'指定原时间列的格式和单位，或选择行号生成名义时间。',
'torque_scale':'实际扭矩乘以该倍率。未确认标定请保留 1。','velocity_scale':'实际与设定速度乘以该倍率。',
'torque_unit':'设置扭矩显示单位，不执行换算。','velocity_unit':'设置速度显示单位，不执行换算。',
'split':'按采集信号选择切分方式。1215 要求下压、回程到位交替。',
'pre':'触发上升沿前保留的时间，单位 ms，仅 trigger 模式使用。',
'post':'触发上升沿后保留的时间，单位 ms，仅 trigger 模式使用。',
'group':'为导入的周期设置组别。不完整的 1215 周期默认排除。',
'确认':'校验并吸附边界。全部通过才应用到当前周期。','取消':'放弃本窗口修改并关闭。',
'OK':'确认当前输入。','Cancel':'取消当前输入。'}
for side in ('start','end'):
    HELP['view_'+side]='仅调整横坐标显示'+('起点' if side=='start' else '终点')+'，不影响统计。位置域用 mm，时间域用 ms，散点图除外。'
OPTIONS = dict(zip(PHASE.values(),('沿下压方向运动，可按实际位置对齐。','沿返回方向运动，独立进行位置分析。','查看下压结束至回程开始的时间波形。','查看选定周期时间区间的原始波形。')))
OPTIONS.update(zip(CHANNEL.values(),('读取映射的跟随误差原始通道。','反馈扭矩经导入倍率换算后的值。','反馈速度，使用导入时设置的倍率。','PLC 反馈位置，不等同于机械末端位移。','位置指令值。','速度指令值。','设定位置减实际位置。','设定速度减实际速度。','对照反馈通道，未经标定不代表绝对力。','读取映射的全闭环编码器数据。')))
OPTIONS.update({'common':'参考样本覆盖交集，无参考时采用参与样本交集。','union':'参与样本覆盖并集，各位置按有效样本统计。','manual':'使用分析起点和终点指定位置范围。','P5–P95':'第 5 至第 95 百分位区间。','日期':'解析日期时间戳并换算为相对毫秒。','index':'采样行号乘以名义周期。','ms':'时间列以毫秒计。','s':'时间列以秒计。','us':'时间列以微秒计。','1215':'下压与回程到位上升沿配对。','single':'每个文件作为一个周期。','trigger':'每个有效上升沿取前后窗口，以上升沿为零点。','cycle':'按连续相同的周期编号分段。'})
def option(key, value):
    if key=='direction':return '下压时位置'+('增加。' if value=='1' else '减小。')
    if key=='band' and value.isdigit():return '参考均值上下 '+value+' 倍样本标准差。'
    if key=='condition':return '仅查看和分析工况 '+value+' 的样本。'
    if key.startswith('map:'):return ('选取原始列 '+value+' 作为'+key[4:] if value else '不映射此通道，必填项不可留空。')
    return OPTIONS.get(value,HELP.get(value,''))

def field(parent, key, var, choices, width):
    mapping={'phase':PHASE,'channel':CHANNEL}.get(key)
    if mapping:
        shown=tk.StringVar(parent,value=mapping[var.get()])
        box=ttk.Combobox(parent,textvariable=shown,values=list(mapping.values()),state='readonly',width=width)
        var.trace_add('write',lambda *_:shown.set(mapping.get(var.get(),var.get())))
        box.bind('<<ComboboxSelected>>',lambda _:var.set(list(mapping)[box.current()]))
    elif choices:
        box=ttk.Combobox(parent,textvariable=var,values=choices,state='readonly',width=width)
    else:
        box=ttk.Entry(parent,textvariable=var,width=width)
    box.help_key=key
    return box

class Tips:
    def __init__(self,root):
        self.root=root
        self.job=self.popup=self.active=None
        root.bind_all('<Map>',self.attach,add='+')
        root.bind_all('<Deactivate>',self.hide,add='+')
        for event in ('<ButtonPress>','<KeyPress>','<FocusOut>'):
            root.bind_all(event,self.hide,add='+')

    def hide(self,*_):
        if self.job:self.root.after_cancel(self.job)
        self.job=self.active=None
        if self.popup:
            win,self.popup=self.popup,None
            win.destroy()

    def queue(self,widget,text,token=None):
        if self.active==(widget,token):return
        self.hide()
        self.active=(widget,token)
        def show():
            self.job=None
            if not widget.winfo_viewable():return
            x,y=widget.winfo_pointerxy()
            win=self.popup=tk.Toplevel(widget.winfo_toplevel())
            win.withdraw()
            win.overrideredirect(True)
            win.attributes('-topmost',True)
            if win.tk.call('tk','windowingsystem')=='win32':win.attributes('-disabled',True)
            tk.Label(win,text=text,bg='#fffce5',fg='#17263b',wraplength=340,justify='left',
                     padx=9,pady=6,relief='solid',borderwidth=1).pack()
            win.update_idletasks()
            if self.popup is not win:return
            w,h=win.winfo_reqwidth(),win.winfo_reqheight()
            if token is not None:
                x=widget.winfo_rootx()+widget.winfo_width()
                if x+w+12>win.winfo_screenwidth():x=widget.winfo_rootx()-w-24
            x=max(0,min(x+12,win.winfo_screenwidth()-w))
            y=y+22 if y+22+h<win.winfo_screenheight() else y-h-12
            win.geometry(f'+{x}+{max(y,0)}')
            win.deiconify()
        self.job=self.root.after(2000,show)

    def attach(self,event):
        self.register(event.widget)

    def register(self,w):
        if isinstance(w,str) or hasattr(w,'tip_text'):return
        key=getattr(w,'help_key','')
        if not key and isinstance(w,(tk.Button,tk.Checkbutton,ttk.Button,ttk.Radiobutton)):
            key=str(w.cget('text'))
        if not key and isinstance(w,tk.Entry):key=w.winfo_toplevel().title()
        text=HELP.get(key,getattr(w,'description',''))
        if not text:return
        w.tip_text=text
        w.bind('<Enter>',lambda _:self.queue(w,text),add='+')
        for e in ('<Leave>','<Destroy>','<Unmap>','<ButtonPress>'):
            w.bind(e,self.hide,add='+')
        if isinstance(w,ttk.Combobox):
            # Tk creates this list in Tcl, outside the Python widget tree.
            lb=w.tk.call('ttk::combobox::PopdownWindow',w._w)+'.f.l'
            def move(y):
                i=int(w.tk.call(lb,'nearest',y))
                value=str(w.tk.call(lb,'get',i))
                self.queue(w,option(key,value) or text,i)
            track=w.register(move)
            for e in ('<Enter>','<Motion>'):
                w.tk.call('bind',lb,e,'+'+track+' %y')
            cancel=w.register(self.hide)
            for e in ('<Leave>','<Unmap>','<ButtonPress>'):
                w.tk.call('bind',lb,e,'+'+cancel)

class BoundsDialog(simpledialog.Dialog):
    def __init__(self,parent,sample):
        self.sample=sample
        super().__init__(parent,sample.name)

    def body(self,frame):
        self.entries=[]
        d=self.sample.data
        for i,name in enumerate(BOUND):
            ttk.Label(frame,text=name+'（ms）').grid(row=i,column=0,sticky='w',padx=8,pady=5)
            entry=ttk.Entry(frame,width=22)
            entry.description=name+'相对于当前锚点的毫秒数，确认时吸附最近原始采样点。'
            entry.grid(row=i,column=1,padx=8,pady=5)
            if self.sample.bounds:entry.insert(0,str(d.t.iloc[self.sample.bounds[i]]))
            self.entries.append(entry)
        self.error=tk.StringVar(self)
        ttk.Label(frame,textvariable=self.error,foreground='#ac261a',wraplength=300).grid(row=4,columnspan=2)
        return self.entries[0]

    def buttonbox(self):
        bar=ttk.Frame(self)
        bar.pack(pady=8)
        for label,fn in [('确认',self.ok),('取消',self.cancel)]:
            ttk.Button(bar,text=label,command=fn).pack(side='left',padx=6)
        self.bind('<Return>',self.ok)
        self.bind('<Escape>',self.cancel)

    def validate(self):
        t=self.sample.data.t.to_numpy()
        times=[]; indices=[]
        for i,entry in enumerate(self.entries):
            raw=entry.get().strip()
            def reject(reason):
                self.error.set(BOUND[i]+'：'+reason)
                self.initial_focus=entry
                return False
            if not raw:return reject('不能为空。')
            if not re.fullmatch(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?',raw) or not math.isfinite(float(raw)):
                return reject('请输入有限数字，不接受 NaN 或无穷大。')
            v=float(raw)
            if not t.min()<=v<=t.max():return reject(f'有效范围为 {t.min()} 至 {t.max()} ms。')
            if i and v<=times[-1]:return reject('必须大于'+BOUND[i-1]+'。')
            index=int(np.argmin(abs(t-v)))
            if i and index<=indices[-1]:return reject('吸附后与'+BOUND[i-1]+'重合或倒序，请拉开间隔。')
            indices.append(index);times.append(v)
        self.result=tuple(indices)
        return True
