"""One explicit parameter form, without platform-private Tk dialog calls."""
import math

MODES={'advanced-repair':'Advanced hole repair','reduce':'Reduce polygons','fill':'Fill holes','smooth':'Smooth surface','remesh':'Voxel remesh','watertight':'Watertight candidate','orient':'Print orientation','supports':'Generate supports','thicken':'Thicken','local-thicken':'Regional thickening','hollow':'Hollow (sealed cavity)'}
VOXEL={'remesh','watertight','thicken','local-thicken','hollow'}
FIELDS={'reduce':[('reduction','Reduction percent','50')], 'fill':[('hole_radius','Maximum hole radius','1')], 'smooth':[('iterations','Iterations','10'),('passband','Passband (lower = stronger)','0.1')], 'orient':[('angle','Overhang angle','45')]}
FIELDS['advanced-repair']=[('hole_radius','Maximum hole radius','1'),('max_sampled_deviation','Maximum sampled deviation','1')]
for mode in VOXEL:
    FIELDS[mode]=[('resolution','Grid resolution','128'),('max_sampled_deviation','Max sampled deviation (optional)','')]
    if mode in ('thicken','local-thicken','hollow'): FIELDS[mode]+=[('offset','Offset (STL units)','1')]
    if mode=='local-thicken': FIELDS[mode]+=[('region','Min XYZ, max XYZ','')]

def parse_options(mode, values):
    out={}
    for key,_,_ in FIELDS.get(mode,[]):
        raw=values[key].strip()
        if key=='max_sampled_deviation' and not raw and mode!='advanced-repair':continue
        if key=='region':
            nums=[float(x) for x in raw.replace(',',' ').split()]
            if len(nums)!=6 or not all(map(math.isfinite,nums)) or any(a>=b for a,b in zip(nums[:3],nums[3:])):raise ValueError('Region requires six ordered finite coordinates')
            out[key]=[nums[:3],nums[3:]];continue
        v=int(raw) if key in ('iterations','resolution') else float(raw)
        if not math.isfinite(v):raise ValueError('Finite numbers required')
        lo,hi={'reduction':(1,95),'iterations':(1,100),'resolution':(16,256),'angle':(1,89),'passband':(0.000001,2),'max_sampled_deviation':(0,math.inf)}.get(key,(0.000001,math.inf))
        if not lo<=v<=hi:raise ValueError(f'{key}: allowed range {lo}–{hi}')
        out[key]=v/100 if key=='reduction' else v
    return out

def open_operations(app, source):
    import tkinter as tk
    from tkinter import ttk, messagebox
    host=getattr(app,'operation_host',None)
    if host is None:
        host=ttk.Frame(app.tabs,padding=8);app.operation_host=host;app.tabs.add(host,text='Optimize')
    for child in host.winfo_children():child.destroy()
    app.tabs.select(host)
    mode=tk.StringVar(master=host,value='reduce'); fields={}
    ttk.Label(host,text='Mesh operation').pack(anchor='w')
    select=ttk.Combobox(host,textvariable=mode,values=list(MODES),state='readonly');select.pack(fill='x')
    title=ttk.Label(host);title.pack(anchor='w')
    body=ttk.Frame(host);body.pack(fill='x')
    status=ttk.Label(host,wraplength=240);status.pack(fill='x')
    def rebuild(*_):
        for child in body.winfo_children():child.destroy()
        fields.clear();title.configure(text=MODES[mode.get()]);status.configure(text='')
        for key,label,default in FIELDS.get(mode.get(),[]):
            ttk.Label(body,text=label).pack(anchor='w');var=tk.StringVar(master=host,value=default);fields[key]=var;ttk.Entry(body,textvariable=var).pack(fill='x')
        if mode.get() in VOXEL:status.configure(text='Lossy reconstruction may change cavities and detail.')
    def apply():
        try: options=parse_options(mode.get(),{k:v.get() for k,v in fields.items()})
        except ValueError as e:status.configure(text=str(e));return
        if mode.get() in VOXEL and not messagebox.askyesno('Reconstruct','May change thin features and cavities. Continue on a separate copy?',parent=app.root):return
        app.run_operation(source,mode.get(),options)
    select.bind('<<ComboboxSelected>>',rebuild);rebuild()
    ttk.Button(host,text='Apply / Export candidate',command=apply).pack(fill='x',pady=6)
    def close():
        host.destroy();app.operation_host=None
    ttk.Button(host,text='Close',command=close).pack(fill='x')
    return select,fields,apply
