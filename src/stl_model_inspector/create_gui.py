"""Create tab; no source STL required."""
import tkinter as tk
from tkinter import ttk, filedialog
from .create import image_grid, create_mesh
from .repair import export_stl
from .shape_create import svg_shape, text_shape, mask_shape, extrude


def open_create(app):
    if app.future or app.preview_future or getattr(app,'support_panel',None): return
    host=getattr(app,'create_host',None)
    if host is None:
        host=app.create_host=ttk.Frame(app.tabs,padding=8); app.tabs.add(host,text='Create')
    for c in host.winfo_children(): c.destroy()
    app.tabs.select(host)
    source=tk.StringVar(); mode=tk.StringVar(value='lithophane'); status=tk.StringVar(value='Lattice: width=XY size, min=radius, max=pitch, height=Z. Other modes: choose image.')
    def choose():
        p=filedialog.askopenfilename(parent=app.root,filetypes=[('Images / SVG / fonts','*.png *.jpg *.jpeg *.bmp *.webp *.svg *.ttf *.otf')]);
        if p: source.set(p)
    ttk.Button(host,text='Choose image / SVG / font',command=choose).pack(fill='x'); ttk.Label(host,textvariable=source,wraplength=245).pack(fill='x')
    ttk.Combobox(host,textvariable=mode,values=['lithophane','relief','shade','svg','text','cookie cutter','stamp relief','cubic lattice','gyroid lattice'],state='readonly').pack(fill='x')
    text=tk.StringVar(value="Sample")
    ttk.Label(host,text="Text (font file required for text mode)").pack(anchor="w")
    ttk.Entry(host,textvariable=text).pack(fill="x")
    fields=[]
    for label,value in [('Width / shade inner diameter (mm)','100'),('Minimum thickness (mm)','0.8'),('Maximum thickness (mm)','3'),('Height (0 = image aspect / extrusion 3 mm)','0'),('Image resolution (8–256)','160')]:
        ttk.Label(host,text=label).pack(anchor='w'); v=tk.StringVar(value=value); fields.append(v); ttk.Entry(host,textvariable=v).pack(fill='x')
    ttk.Label(host,textvariable=status,wraplength=245).pack(fill='x')
    def run():
        if app.future or app.preview_future or getattr(app,'support_panel',None): return
        try: params=[float(v.get()) for v in fields[:4]]; res=int(fields[4].get()); path=source.get(); m=mode.get()
        except ValueError: status.set('Invalid parameters'); return
        if not path and not m.endswith('lattice'): status.set('Choose an image first'); return
        target=filedialog.asksaveasfilename(parent=app.root,defaultextension='.stl',filetypes=[('STL','*.stl')]);
        if not target:return
        content=text.get()
        def work():
            if m.endswith('lattice'):
                from .lattice import lattice
                q=lattice([params[0],params[0],params[3] or params[0]],pitch=params[2],radius=params[1],style=m.split()[0])
            elif m in ('svg','text','cookie cutter'):
                if m=='text': shape=text_shape(content,path)
                elif path.lower().endswith('.svg'): shape=svg_shape(path)
                elif m=='cookie cutter': shape=mask_shape(image_grid(path,res)<.5)
                else: raise ValueError('Choose a supported SVG')
                q=extrude(shape,params[0],params[3] or (12 if m=='cookie cutter' else 3),params[1] if m=='cookie cutter' else 0)
            else:
                q=create_mesh(image_grid(path,res),'relief' if m=='stamp relief' else m,*params)
            export_stl(target,q); return len(q)
        app.preview_future=app.pool.submit(work); button.configure(state='disabled'); app.list.configure(state='disabled'); app.progress.start_busy()
        for b in app.buttons:b.configure(state='disabled')
        status.set('Generating…')
        def poll():
            if not app.preview_future.done(): app.root.after(100,poll); return
            try: status.set(f'Saved {app.preview_future.result()} triangles: {target}')
            except Exception as e: status.set(str(e))
            finally:
                app.preview_future=None; app.idle_progress(); button.configure(state='normal'); app.list.configure(state='readonly')
                for b in app.buttons:b.configure(state='normal')
        app.root.after(100,poll)
    button=ttk.Button(host,text='Generate STL',command=run); button.pack(fill='x')
