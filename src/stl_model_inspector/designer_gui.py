import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from .support_designer import design
from .repair import export_stl


def open_designer(parent):
    win=tk.Toplevel(parent);win.title('Support Designer');win.transient(parent)
    fields={}; defaults=dict(height=10,radius=1,wall=.25,sides=12,twist=45,taper=.8,levels=16)
    for i,(key,value) in enumerate(defaults.items()):
        ttk.Label(win,text=key.capitalize()).grid(row=i,column=0,padx=8,pady=4,sticky='w')
        fields[key]=tk.StringVar(value=str(value));ttk.Entry(win,textvariable=fields[key],width=12).grid(row=i,column=1,padx=8)
    canvas=tk.Canvas(win,width=240,height=240,background='white');canvas.grid(row=0,column=2,rowspan=8,padx=8)
    status=tk.StringVar();ttk.Label(win,textvariable=status,wraplength=430).grid(row=8,column=0,columnspan=3)
    state={"mesh":None,"yaw":.35,"pitch":.2,"last":None}
    def draw():
        q=state["mesh"]
        if q is None:return
        p=q.reshape(-1,3); p=p-(p.min(axis=0)+p.max(axis=0))/2
        a,b=state["yaw"],state["pitch"]
        import numpy as np
        x=p[:,0]*np.cos(a)-p[:,1]*np.sin(a); y=p[:,0]*np.sin(a)+p[:,1]*np.cos(a)
        xy=np.column_stack((x,p[:,2]*np.cos(b)-y*np.sin(b))); xy*=210/max(np.ptp(xy,axis=0).max(),1e-12);xy[:,1]*=-1;xy+=120
        canvas.delete("all")
        for tri in xy.reshape(-1,3,2)[::max(1,int(np.ceil(len(q)/2500)))]:canvas.create_polygon(*tri.ravel(),outline="#527a9a",fill="")
    def start(e):state["last"]=(e.x,e.y)
    def drag(e):
        if state["last"] is None:return
        x,y=state["last"];state["yaw"]+=(e.x-x)*.015;state["pitch"]+=(e.y-y)*.015;state["last"]=(e.x,e.y);draw()
    canvas.bind("<ButtonPress-1>",start);canvas.bind("<B1-Motion>",drag)
    def preview():
        try:
            q,r=design(**{k:(int(v.get()) if k in ('sides','levels') else float(v.get())) for k,v in fields.items()})
            state["mesh"]=q;draw()
            status.set(f"{len(q)} triangles | volume {r['signed_volume_candidate']:.5g} | closed edges")
            return q
        except Exception as e:state["mesh"]=None;canvas.delete("all");status.set(str(e));return None
    def save():
        q=preview()
        if q is None:return
        path=filedialog.asksaveasfilename(parent=win,defaultextension='.stl',filetypes=[('STL','*.stl')])
        if path:
            try:export_stl(path,q)
            except Exception as e:messagebox.showerror('Export',str(e),parent=win)
    ttk.Button(win,text='Preview',command=preview).grid(row=9,column=0,pady=8)
    ttk.Button(win,text='Export STL',command=save).grid(row=9,column=1,pady=8)
    def save_profile():
        from .community import save_profile as write
        path=filedialog.asksaveasfilename(parent=win,defaultextension='.json',filetypes=[('Support profile','*.json')])
        if not path:return
        try:
            params={k:(int(v.get()) if k in ('sides','levels') else float(v.get())) for k,v in fields.items()}
            write(path,dict(schema=1,name=name.get(),author=author.get(),parameters=params));status.set('Profile exported')
        except Exception as e:status.set(str(e))
    name=tk.StringVar(value='Custom support');author=tk.StringVar()
    ttk.Label(win,text='Profile name').grid(row=10,column=0);ttk.Entry(win,textvariable=name).grid(row=10,column=1)
    ttk.Label(win,text='Author').grid(row=11,column=0);ttk.Entry(win,textvariable=author).grid(row=11,column=1)
    ttk.Button(win,text='Export profile JSON',command=save_profile).grid(row=12,column=0,columnspan=2)
    preview()

    def apply_profile(data):
        for k,v in data['parameters'].items():fields[k].set(str(v))
        name.set(data['name']);author.set(data['author']);preview()
    from .library_gui import open_library
    ttk.Button(win,text='Community Library',command=lambda:open_library(win,apply_profile)).grid(row=13,column=0,columnspan=2)
