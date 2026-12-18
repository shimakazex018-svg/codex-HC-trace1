"""Compare numerical artists rendered by the old and new GUI, ignoring translated labels."""
import importlib.util,sys,hashlib
from pathlib import Path
import numpy as np, tkinter as tk
import app,core
from tooltip import PHASE,CHANNEL
spec=importlib.util.spec_from_file_location('legacy_gui',sys.argv[1])
legacy=importlib.util.module_from_spec(spec)
spec.loader.exec_module(legacy)
session=next(Path(sys.argv[2]).glob('1215*空压/session.hcwave'))
def digest(ax):
    h=hashlib.sha256()
    def add(v):
        a=np.ma.asarray(v,dtype=float).filled(np.nan)
        h.update(str(a.shape).encode())
        h.update(a.tobytes())
    for axes in ax.figure.axes:
        for line in axes.lines:
            for data in (line.get_data_3d() if hasattr(line,'get_data_3d') else line.get_data()):add(data)
        for image in axes.images:add(image.get_array())
        for col in axes.collections:
            add(col.get_offsets())
            for path in col.get_paths():add(path.vertices)
    return h.hexdigest()
def render(module):
    root=tk.Tk()
    root.withdraw()
    a=module.App(root)
    a.samples,opts=core.load_project(session)
    for k,v in opts.items():
        if k in a.settings:a.settings[k].set(v)
    for k in ('view_start','view_end'):a.settings[k].set('')
    data={}
    for phase in PHASE:
        a.settings['phase'].set(phase)
        a.calculate()
        for channel in CHANNEL:
            a.settings['channel'].set(channel)
            for name in (app.NAMES if phase=='down' and channel=='torque' else [app.NAMES[int(phase in ('down','return'))]]):
                a.settings['chart'].set(name)
                a.draw()
                data[phase,channel,name]=digest(a.ax)
    root.update_idletasks()
    root.destroy()
    return data
old=render(legacy)
new=render(app)
for k,value in old.items():
    print(*k,value,new[k],value==new[k])
assert old==new
print('PASS',len(old))
