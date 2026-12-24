"""Desktop adapter for the shared split engine."""
from tkinter import ttk, filedialog
import tkinter as tk
import numpy as np
from pathlib import Path
from .core import load_stl
from .split import split, fit_parts, scale, export_parts


def open_split(app, source):
    host=getattr(app,'split_host',None)
    if host is None:
        host=app.split_host=ttk.Frame(app.tabs,padding=8); app.tabs.add(host,text='Split')
    for child in host.winfo_children(): child.destroy()
    app.tabs.select(host)
    mode=tk.StringVar(value='Plane'); axis=tk.StringVar(value='X'); pos=tk.StringVar(value='50'); xyz=tk.StringVar(value='220,220,250'); status=tk.StringVar(value='Units follow source STL. Plane position is percent of bounds.')
    for label,var,values in [('Operation',mode,['Plane','Fit build volume','Scale','Pin joint','Magnet pockets']),('Axis',axis,['X','Y','Z'])]:
        ttk.Label(host,text=label).pack(anchor='w'); ttk.Combobox(host,textvariable=var,values=values,state='readonly').pack(fill='x')
    ttk.Label(host,text='Plane position (%)').pack(anchor='w'); ttk.Entry(host,textvariable=pos).pack(fill='x')
    ttk.Label(host,text='XYZ dimensions / scale factors / connector radius, depth, clearance').pack(anchor='w'); ttk.Entry(host,textvariable=xyz).pack(fill='x')
    ttk.Label(host,text='Connectors: placed at the centre of the cut, or at the widest solid spot if the centre is hollow. Approximate voxel geometry. Enter radius, depth, clearance in XYZ field. Physical fit unverified.',wraplength=245).pack(fill='x')
    ttk.Label(host,textvariable=status,wraplength=245).pack(fill='x',pady=8)
    def run():
        if app.future or app.preview_future or getattr(app,'support_panel',None): return
        i=app.list.current()
        if i<0 or app.reports[i].get('file')!=source: status.set('Selection changed; reopen Split.'); return
        try:
            m=mode.get(); a='XYZ'.index(axis.get()); p=float(pos.get()); d=[float(x) for x in xyz.get().split(',')]
        except ValueError: status.set('Invalid numeric parameters'); return
        folder=filedialog.askdirectory(parent=app.root,title='Choose parent folder for new numbered STL parts')
        if not folder:return
        target=Path(folder)/(Path(source).stem+'-'+m.lower().replace(' ','-'))
        def work():
            t=load_stl(source)
            if m=='Plane': parts=split(t,a,t[:,:,a].min()+p/100*(t[:,:,a].max()-t[:,:,a].min()))
            elif m=='Fit build volume': parts=fit_parts(t,d)
            elif m in ('Pin joint','Magnet pockets'):
                from .connectors import connected_split
                parts=connected_split(t,a,t[:,:,a].min()+p/100*np.ptp(t[:,:,a]),*d,mode='pin' if m=='Pin joint' else 'magnet')
            else: parts=[scale(t,d)]
            export_parts(target,parts); return len(parts)
        app.preview_future=app.pool.submit(work); button.configure(state='disabled'); app.list.configure(state='disabled')
        for b in app.buttons:b.configure(state='disabled')
        app.progress.start_busy(); status.set('Processing…')
        def poll():
            if not app.preview_future.done(): app.root.after(100,poll); return
            try: status.set(f'{app.preview_future.result()} STL files saved in {target}')
            except Exception as e: status.set(str(e))
            finally:
                app.preview_future=None; app.idle_progress(); button.configure(state='normal'); app.list.configure(state='readonly')
                for b in app.buttons:b.configure(state='normal')
        app.root.after(100,poll)
    button=ttk.Button(host,text='Generate numbered STL files',command=run); button.pack(fill='x')
