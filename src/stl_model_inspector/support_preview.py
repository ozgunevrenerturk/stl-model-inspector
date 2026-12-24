"""Model-aligned support preview using the existing planner and renderer."""
from .core import load_stl
from .printprep import supports
from .repair import export_stl
from .support_profiles import PROFILES
from .support_network import NETWORKS


def generate(source, options):
    return supports(load_stl(source), **options)


def generate_candidate(source, options, repair_mode='none'):
    from .core import inspect
    from .repair import repair
    from .optimize import transform
    t=load_stl(source)
    r=inspect(t)
    changed=False
    if not r['closed_consistent_edges'] or not (r['signed_volume_candidate'] or 0)>0:
        if repair_mode=='none':
            raise ValueError(f"Model blocked: {r['non_manifold_edges']} non-manifold edges, {r['boundary_edges']} boundary edges. Choose Repair copy or Voxel rebuild copy.")
        t,details=repair(t); r=details['after']; changed=True
        if repair_mode=='voxel' and (not r['closed_consistent_edges'] or not (r['signed_volume_candidate'] or 0)>0):
            t,details=transform(t,'watertight',resolution=128); r=details['after']
        if not r['closed_consistent_edges'] or not (r['signed_volume_candidate'] or 0)>0:
            raise ValueError('Repair copy remains invalid. Try Voxel rebuild copy; original unchanged.')
    q,report=supports(t,**options)
    return q,report,t if changed else None


def open_support_preview(app, source):
    import tkinter as tk
    import logging
    from tkinter import ttk, filedialog, messagebox
    if getattr(app,'support_panel',None) is not None and app.support_panel.winfo_exists():
        app.tabs.select(app.support_host); return
    host=ttk.Frame(app.support_host); host.pack(fill='both',expand=True); app.support_panel=host; app.tabs.select(app.support_host)
    toolbar=ttk.Frame(host); toolbar.pack(fill='x',side='top')
    canvas=tk.Canvas(host,highlightthickness=0); scroll=ttk.Scrollbar(host,orient='vertical',command=canvas.yview); scroll.pack(side='right',fill='y'); canvas.pack(side='left',fill='both',expand=True); canvas.configure(yscrollcommand=scroll.set)
    win=ttk.Frame(canvas,padding=4); item=canvas.create_window((0,0),window=win,anchor='nw'); win.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
    canvas.bind('<Configure>',lambda e:canvas.itemconfigure(item,width=max(e.width,win.winfo_reqwidth())))
    # Keep the main viewport interactive; lock model-changing actions while this panel owns it.
    for b in app.buttons:b.configure(state='disabled')
    app.list.configure(state='disabled')
    fields={}; state={'mesh':None,'future':None,'dirty':True,'candidate':None,'cancelled':False}; original=app.viewer.buffers; original_center=app.viewer.center.copy()
    repair_mode=tk.StringVar(value='repair')
    style=tk.StringVar(value='normal'); visible=tk.BooleanVar(value=True); translucent=tk.BooleanVar(value=False)
    from pathlib import Path
    from .support_styles import GALLERY
    top=ttk.Frame(win); top.grid(row=0,column=0,columnspan=2,sticky='w',padx=6,pady=(4,8))
    ttk.Label(top,text='Click a design to see it on your model',font=('TkDefaultFont',10,'bold')).grid(row=0,column=0,columnspan=4,sticky='w',pady=(0,4))
    tiles={}; host.icons={}
    def pick(name):
        if state['future'] is not None:status.set('Wait for the current design to finish');return
        style.set(name);preview()
    def mark(*_):
        for name,tile in tiles.items():tile.configure(bg='#2962c9' if name==style.get() else '#d5dde6')
    for i,(name,label) in enumerate(GALLERY.items()):
        icon=tk.PhotoImage(master=win,file=str(Path(__file__).with_name('icons')/f'{name}.png')); host.icons[name]=icon
        tile=tk.Frame(top,bg='#d5dde6',padx=2,pady=2); tile.grid(row=1+i//4,column=i%4,padx=2,pady=2); tiles[name]=tile
        tk.Button(tile,image=icon,text=label,compound='top',bg='#ffffff',fg='#18243a',activebackground='#eef4ff',relief='flat',bd=0,highlightthickness=0,padx=0,pady=1,font=('TkDefaultFont',8),command=lambda n=name:pick(n)).pack()
    style.trace_add('write',mark); mark()
    ttk.Label(win,text='Profile').grid(row=5,column=0,sticky='w',padx=10)
    ttk.Combobox(win,textvariable=style,values=(*GALLERY,*(s for s in (*PROFILES,*NETWORKS) if s not in GALLERY),'auto','custom'),state='readonly',width=15).grid(row=5,column=1,padx=10)
    defaults=dict(angle=45,radius=1.5,spacing=6,gap=.2,max_columns=200,wall=.25,sides=12,twist=45,taper=.8,levels=16)
    for row,(key,value) in enumerate(defaults.items(),8):
        ttk.Label(win,text=key.replace('_',' ').capitalize()).grid(row=row,column=0,sticky='w',padx=10,pady=2)
        fields[key]=tk.StringVar(value=str(value)); ttk.Entry(win,textvariable=fields[key],width=10).grid(row=row,column=1,padx=10)
    status=tk.StringVar(value='Sizes are in STL units, normally mm. Custom uses the last five fields.')
    ttk.Label(win,textvariable=status,wraplength=300,justify='left').grid(row=1,column=0,columnspan=2,padx=10,pady=8)
    def visibility():
        app.viewer.support_visibility(visible.get(),.35 if translucent.get() else 1.); app.draw()
    ttk.Checkbutton(win,text='Show supports',variable=visible,command=visibility).grid(row=3,column=0)
    ttk.Checkbutton(win,text='Transparent model',variable=translucent,command=visibility).grid(row=3,column=1)
    def restore():
        app.viewer.set_prepared((original[0],original[1],original_center)); app.draw()
    def dirty(*_):
        state['dirty']=True; model_button.configure(state='disabled');
        if state['candidate'] is not None:restore(); state['candidate']=None
        save_button.configure(state='disabled');both_button.configure(state='disabled'); app.viewer.clear_supports(); app.draw()
        if state['future'] is None:status.set('Parameters changed — generate again')
    def poll():
        f=state['future']
        if not f.done():
            if not state['cancelled']:status.set(f"Generating supports… {int(monotonic()-state['started'])} s")
            win.after(100,poll);return
        try:
            q,r,candidate=f.result()
            if state['cancelled']:return
            if state['dirty']:status.set('Parameters changed — generate again');return
            state['candidate']=candidate
            if candidate is not None:
                import numpy as np
                app.viewer.set_mesh(candidate,np.zeros(len(candidate),bool))
            app.viewer.set_supports(q); state['mesh']=q; visibility(); model_button.configure(state='normal' if candidate is not None else 'disabled')
            status.set(('Repaired COPY displayed; export both files.\n' if candidate is not None else '')+f"{r['columns']} {GALLERY.get(r['style'],r['style']).lower()} supports, volume {r['support_volume']:.5g} units³\n{r['on_model_count']} of them stand on the model itself" )
            save_button.configure(state='normal');both_button.configure(state='normal')
        except Exception as e:
            if not state['cancelled']:logging.getLogger('stl').exception('Support generation failed');status.set(str(e))
        finally:
            state['future']=None; app.preview_future=None; generate_button.configure(state='normal'); app.idle_progress()
            if state['cancelled']:close()
    def preview():
        if state['future'] is not None:return
        from threading import Event
        state['stop']=Event(); state['cancelled']=False
        try:
            options={k:(int(fields[k].get()) if k =='max_columns' else float(fields[k].get())) for k in ('angle','radius','spacing','gap','max_columns')}; options['style']=style.get()
            if style.get()=='custom':options['custom']={k:(int(fields[k].get()) if k in ('sides','levels') else float(fields[k].get())) for k in ('wall','sides','twist','taper','levels')}
        except ValueError:status.set('Invalid numeric parameter');return
        if repair_mode.get()=='voxel' and not messagebox.askyesno('Voxel rebuild','May alter details and cavities. Continue on a copy?',parent=app.root):return
        restore(); state['mesh']=None; state['candidate']=None; model_button.configure(state='disabled'); state['dirty']=False; app.viewer.clear_supports(); app.draw(); save_button.configure(state='disabled');both_button.configure(state='disabled'); generate_button.configure(state='disabled'); status.set('Generating supports…')
        options['cancel_event']=state['stop']; state['started']=monotonic(); app.progress.start_busy()
        state['future']=app.pool.submit(generate_candidate,source,options,repair_mode.get()); app.preview_future=state['future']; win.after(80,poll)
    def save():
        if state['dirty'] or state['mesh'] is None:return
        path=filedialog.asksaveasfilename(parent=app.root,defaultextension='.stl',filetypes=[('STL','*.stl')])
        if path:
            try:export_stl(path,state['mesh'])
            except Exception as e:messagebox.showerror('Export',str(e),parent=app.root)
    def close():
        if state['future'] is not None:
            state['cancelled']=True; state['stop'].set(); status.set('Cancelling at next safe checkpoint…'); return
        restore(); app.list.configure(state='readonly')
        for b in app.buttons:b.configure(state='normal')
        host.destroy(); app.support_panel=None; app.tabs.select(0)
    from time import monotonic
    ttk.Button(toolbar,text='Cancel / Close supports',command=close).pack(side='left')
    generate_button=ttk.Button(win,text='Generate again',command=preview);generate_button.grid(row=18,column=0,pady=10)
    save_button=ttk.Button(win,text='Export supports STL',command=save,state='disabled');save_button.grid(row=18,column=1,pady=10)
    for var in (*fields.values(),style):var.trace_add('write',dirty)
    ttk.Label(win,text='Invalid model handling').grid(row=6,column=0,sticky='w')
    ttk.Combobox(win,textvariable=repair_mode,values=('none','repair','voxel'),state='readonly',width=12).grid(row=6,column=1)
    ttk.Label(win,text='repair = repair copy; voxel = lossy rebuild copy',wraplength=240).grid(row=7,column=0,columnspan=2)
    def save_model():
        if state['dirty'] or state['candidate'] is None:return
        path=filedialog.asksaveasfilename(parent=app.root,defaultextension='.stl',filetypes=[('STL','*.stl')])
        if path:
            try:export_stl(path,state['candidate'])
            except Exception as e:messagebox.showerror('Export',str(e),parent=app.root)
    def save_both():
        if state['dirty'] or state['mesh'] is None:return
        path=filedialog.asksaveasfilename(parent=app.root,defaultextension='.3mf',filetypes=[('3MF','*.3mf')])
        if path:
            try:
                import numpy as np
                from .three_mf import write
                write(path,np.concatenate((state['candidate'] if state['candidate'] is not None else load_stl(source),state['mesh'])));status.set('Saved. Review support coverage and layer preview in your slicer before printing.')
            except Exception as e:messagebox.showerror('Export',str(e),parent=app.root)
    both_button=ttk.Button(win,text='Save model + supports (3MF)',command=save_both,state='disabled'); both_button.grid(row=2,column=0,columnspan=2,sticky='ew',pady=(6,0))
    model_button=ttk.Button(win,text='Export repaired copy',command=save_model,state='disabled'); model_button.grid(row=19,column=0)
    ttk.Button(win,text='Close supports',command=close).grid(row=19,column=1)
    repair_mode.trace_add('write',dirty)
    def apply_profile(data):
        for k,v in data['parameters'].items():
            if k in fields:fields[k].set(str(v))
        style.set('custom');status.set('Loaded '+data['name']+' — '+data['author']+'; height follows model')
    def import_profile():
        from .community import load_profile
        path=filedialog.askopenfilename(parent=app.root,filetypes=[('Support profile','*.json')])
        if not path:return
        try:
            data=load_profile(path)
            apply_profile(data)
        except Exception as e:status.set(str(e))
    ttk.Button(win,text='Import community profile',command=import_profile).grid(row=20,column=0,columnspan=2,sticky='ew')

    from .library_gui import open_library
    ttk.Button(win,text='Community Library',command=lambda:open_library(app.root,apply_profile)).grid(row=21,column=0,columnspan=2,sticky='ew')
