"""Shared local catalog picker for both support design workflows."""
import tkinter as tk
from tkinter import ttk, filedialog
from .community_library import catalog


def open_library(parent, apply):
    win = tk.Toplevel(parent); win.title('Community Support Library'); win.transient(parent)
    status = tk.StringVar(value='Choose a local folder containing JSON profiles.')
    entries = []
    tree = ttk.Treeview(win, columns=('author','faces','volume','status'), show='tree headings', height=10)
    tree.heading('#0', text='Profile'); tree.column('#0',width=190)
    for key in ('author','faces','volume','status'):
        tree.heading(key,text=key.title()); tree.column(key,width=110)
    tree.pack(fill='both',expand=True,padx=8,pady=8)
    query=tk.StringVar(master=win)
    ttk.Entry(win,textvariable=query).pack(fill="x",padx=8)
    ttk.Label(win,text="Filter by profile, author or status").pack(anchor="w",padx=8)
    def refresh(*_):
        tree.delete(*tree.get_children())
        term=query.get().strip().casefold()
        for i,e in enumerate(entries):
            d=e.get("profile",{}); name=d.get("name",e["file"])
            if term not in " ".join((name,d.get("author",""),e["status"])).casefold():continue
            tree.insert("", "end",iid=str(i),text=name,values=(d.get("author",""),e.get("triangles",""),format(e["volume"],".5g") if "volume" in e else "",e["status"]))
    query.trace_add("write",refresh)
    def browse():
        path=filedialog.askdirectory(parent=win)
        if not path:return
        try: result=catalog(path)
        except (ValueError,OSError) as exc:status.set(str(exc));return
        entries[:]=result; refresh()
        status.set(f'{len(entries)} profiles. Geometry checks do not certify printing.')
    def selected(*_):
        if tree.selection():
            e=entries[int(tree.selection()[0])];status.set(e.get('error','Geometry checked; physical validation not checked.'))
    def use():
        if not tree.selection():return
        e=entries[int(tree.selection()[0])]
        if e['status']!='geometry-checked':return
        apply(e['profile']);win.destroy()
    tree.bind('<<TreeviewSelect>>',selected)
    ttk.Label(win,textvariable=status,wraplength=600).pack(padx=8)
    bar=ttk.Frame(win);bar.pack(pady=8)
    ttk.Button(bar,text='Choose folder',command=browse).pack(side='left',padx=4)
    ttk.Button(bar,text='Use selected profile',command=use).pack(side='left',padx=4)
    return win
