from tkinter import filedialog,messagebox
from .convert import read_mesh,write_mesh,merge

def open_convert(app):
    if app.future or app.preview_future:return
    import tkinter as tk
    from tkinter import ttk
    w=tk.Toplevel(app.root); w.title('Convert / Combine'); w.transient(app.root)
    ttk.Label(w,text='Geometry only • Combine is not Boolean union • 3MF export assumes mm').pack(padx=12,pady=8)
    def run(combine):
        paths=filedialog.askopenfilenames(parent=w,filetypes=[('Meshes','*.stl *.obj *.ply *.3mf')]) if combine else [filedialog.askopenfilename(parent=w,filetypes=[('Meshes','*.stl *.obj *.ply *.3mf')])]
        if not paths or not paths[0]:return
        dest=filedialog.asksaveasfilename(parent=w,defaultextension='.stl',filetypes=[('STL','*.stl'),('OBJ','*.obj'),('PLY','*.ply'),('3MF (coordinates in mm)','*.3mf')])
        if not dest:return
        for b in buttons:b.configure(state='disabled')
        def work():
            t=merge(read_mesh(p) for p in paths) if combine else read_mesh(paths[0]);write_mesh(dest,t)
        f=app.pool.submit(work)
        def poll():
            if not f.done():w.after(100,poll);return
            try:f.result();messagebox.showinfo('Convert','Saved new file.',parent=w)
            except Exception as e:messagebox.showerror('Convert',str(e),parent=w)
            finally:
                for b in buttons:b.configure(state='normal')
        w.after(100,poll)
    buttons=[ttk.Button(w,text='Convert file',command=lambda:run(False)),ttk.Button(w,text='Combine meshes',command=lambda:run(True))]
    for b in buttons:b.pack(fill='x',padx=12,pady=5)
