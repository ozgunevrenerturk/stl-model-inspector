"""Local desktop viewer; full finite-face preview, full core analysis."""
import tkinter as tk
import logging
import sys
from logging.handlers import RotatingFileHandler
from . import __version__
from .operation_panel import open_operations
from tkinter import ttk, filedialog, messagebox
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from time import perf_counter
from threading import Event
from queue import SimpleQueue, Empty
from .viewer import prepare_mesh, load_render_modules
from .core import load_stl, inspect
from .advanced import triangle_set_comparison, sampled_surface_distance
from .reporting import export_reports, report_lines

def project(triangles, yaw, pitch):
    c,s=np.cos(yaw),np.sin(yaw); d,e=np.cos(pitch),np.sin(pitch)
    return triangles @ np.array([[c,0,s],[0,1,0],[-s,0,c]]) @ np.array([[1,0,0],[0,d,-e],[0,e,d]])

class SoftButton(tk.Canvas):
    """Compact rounded control with keyboard activation and disabled state."""
    def __init__(self, master, text, command, primary=False, state='normal', width=None):
        self.command=command; self.label=text; self.primary=primary; self.disabled=state=='disabled'; self.hover=False
        super().__init__(master,width=width or max(40,len(text)*6+18),height=25,bg=ttk.Style(master).lookup('TFrame','background') or '#f2f6f9',highlightthickness=0,takefocus=1)
        for event in ('<Configure>','<FocusIn>','<FocusOut>'): self.bind(event,lambda e:self.paint())
        self.bind('<Enter>',lambda e:self.over(True)); self.bind('<Leave>',lambda e:self.over(False))
        self.bind('<ButtonRelease-1>',lambda e:self.invoke() if 0<=e.x<self.winfo_width() and 0<=e.y<self.winfo_height() else None)
        self.bind('<space>',lambda e:self.invoke()); self.bind('<Return>',lambda e:self.invoke()); self.paint()
    def over(self,value): self.hover=value; self.paint()
    def invoke(self):
        if not self.disabled: self.command()
    def configure(self,cnf=None,**kw):
        if 'state' in kw: self.disabled=kw.pop('state')=='disabled'; self.paint()
        if cnf or kw: return super().configure(cnf,**kw)
    def paint(self):
        self.delete('all'); w=int(self.cget('width')); h=25; r=8
        fill=('#e4e9ef' if self.disabled else '#1d55b5' if self.hover and self.primary else '#2863c7' if self.primary else '#e5edf7' if self.hover else '#ffffff')
        edge='#2863c7' if self.focus_get()==self else '#d7e0ea'
        self.create_polygon(r,1,w-r,1,w-1,1,w-1,r,w-1,h-r,w-1,h-1,w-r,h-1,r,h-1,1,h-1,1,h-r,1,r,1,1,smooth=True,fill=fill,outline=edge)
        self.create_text(w/2,h/2,text=self.label,font=('TkDefaultFont',8),fill='#94a3b8' if self.disabled else 'white' if self.primary else '#243140')

class BusyBar(ttk.Progressbar):
    """Empty while idle; an indeterminate bar otherwise shows a stuck block."""
    def start_busy(self):
        self.configure(mode='indeterminate');self.start(12)

class App:
    def __init__(self, root):
        self.root=root; root.title('STL Model Inspector '+__version__); root.geometry('1280x800'); root.minsize(760,480)
        self.pool=ThreadPoolExecutor(max_workers=1); self.future=None; self.reports=[]; self.mesh=None; self.yaw=.55; self.pitch=.45; self.zoom=1; self.drag=None; self.viewer=None; self.image=None; self.pending=None; self.prepared=None; self.events=SimpleQueue(); self.cancel_event=Event(); self.timings={}; self.preview_future=None; self.preview_generation=0; self.first_frame=False
        self.warmup=self.pool.submit(self.warm_renderer)
        bg='#f2f6f9'; ink='#243140'; root.configure(bg=bg)
        style=ttk.Style(root); style.theme_use('clam')
        style.configure('.',font=('TkDefaultFont',8),background=bg,foreground=ink)
        style.configure('TButton',padding=(5,2),borderwidth=1,background='#ffffff')
        style.configure('Primary.TButton',background='#5055b5',foreground='white')
        style.map('Primary.TButton',background=[('active','#41469c'),('disabled','#aeb2cb')])
        style.configure('Heading.TLabel',font=('TkDefaultFont',11,'bold'),background='white')
        style.configure('Panel.TFrame',background='white'); style.configure('Panel.TLabel',background='white')
        style.configure('TScrollbar',width=7,arrowsize=7,background='#cbd5e1',troughcolor='#f2f6f9',bordercolor='#f2f6f9'); style.configure('TScale',sliderlength=12,background='#dbe5f0',troughcolor='#e2e8f0'); style.configure('TProgressbar',thickness=4,background='#2863c7',troughcolor='#e2e8f0'); style.configure('TNotebook',borderwidth=0); style.configure('TNotebook.Tab',padding=(8,3))
        header=tk.Frame(root,bg='#ffffff'); header.pack(fill='x')
        tk.Label(header,text='STL Model Inspector '+__version__,bg='#ffffff',fg='#243140',font=('TkDefaultFont',11,'bold')).pack(side='left',padx=10,pady=5)
        tk.Label(header,text='Ozgun Evren Erturk | LOCAL / SOURCE SAFE',bg='#ffffff',fg='#64748b',font=('TkDefaultFont',8)).pack(side='right',padx=16)
        bar=ttk.Frame(root,padding=(10,4)); bar.pack(fill='x'); self.buttons=[]
        second=ttk.Frame(root,padding=(10,0,10,4)); second.pack(fill='x')
        for label,fn in [('Open STL',self.open),('Print ready',self.ready_selected),('Batch',self.batch),('Compare',self.compare),('Export report',self.export),('Repair STL',self.repair_selected),('Optimize',self.optimize_selected),('Split',self.split_selected),('Create',self.create_selected),('Convert',self.convert_selected),('Support Designer',self.support_designer),('Undo',self.undo_candidate),('Redo',self.redo_candidate)]:
            b=SoftButton(bar if label in ('Open STL','Print ready','Batch','Compare','Export report','Repair STL','Optimize') else second,label,fn,primary=label in ('Open STL','Print ready')); b.pack(side='left',padx=(0,6)); self.buttons.append(b)
        self.cancel_button=SoftButton(bar,'Cancel',self.cancel_event.set,state='disabled'); self.cancel_button.pack(side='right')
        pane=ttk.Panedwindow(root,orient='horizontal'); pane.pack(fill='both',expand=True,padx=16,pady=(0,8))
        left=ttk.Frame(pane,padding=8); pane.add(left,weight=4)
        side=ttk.Frame(pane,padding=10,style='Panel.TFrame',width=260); pane.add(side,weight=1)
        viewbar=ttk.Frame(left); viewbar.pack(fill='x',pady=(0,6))
        self.direction=ttk.Combobox(viewbar,values=['Iso','Top','Front','Side','Back','Left','Bottom'],state='readonly',width=5); self.direction.set('Iso'); self.direction.pack(side='right'); self.direction.bind('<<ComboboxSelected>>',lambda e:self.reset())
        self.wire=tk.BooleanVar(); ttk.Checkbutton(viewbar,text='Wireframe',variable=self.wire,command=self.draw).pack(side='right',padx=5)
        for label,fn in reversed([('Fit',self.reset),('Zoom +',lambda:self.scale(1.25)),('Zoom −',lambda:self.scale(.8))]):
            SoftButton(viewbar,label,fn,width=48).pack(side='right',padx=2)
        self.face_label=ttk.Label(viewbar,text='Model preview'); self.face_label.pack(side='left')
        ttk.Label(left,text='Gray: model  •  Blue: supports  •  Red: issues  •  Grid: model base (not printer size)').pack(anchor='w')
        self.canvas=tk.Canvas(left,bg='#edf4f8',highlightthickness=0); self.canvas.pack(fill='both',expand=True)
        self.section=tk.BooleanVar(); self.section_axis=tk.StringVar(value='Z'); self.section_pos=tk.DoubleVar(value=50)
        controls=ttk.Frame(left); controls.pack(fill='x',pady=(6,0)); ttk.Checkbutton(controls,text='Section',variable=self.section,command=self.draw).pack(side='left')
        axis=ttk.Combobox(controls,textvariable=self.section_axis,values=['X','Y','Z'],state='readonly',width=3); axis.pack(side='left'); axis.bind('<<ComboboxSelected>>',lambda e:self.draw())
        ttk.Scale(controls,from_=0,to=100,variable=self.section_pos,command=lambda _:self.draw()).pack(side='left',fill='x',expand=True,padx=6)
        ttk.Label(controls,text='Drag: orbit • Shift: pan • Scroll: zoom',font=('TkDefaultFont',8)).pack(side='right')
        self.list=ttk.Combobox(side,state='readonly',width=26); self.list.pack(fill='x'); self.list.bind('<<ComboboxSelected>>',self.select)
        ttk.Label(side,text='Inspection',style='Heading.TLabel').pack(anchor='w',pady=(10,2))
        self.summary=ttk.Label(side,text='Open a model',style='Panel.TLabel',wraplength=280); self.summary.pack(anchor='w',pady=(0,8))
        tabs=ttk.Notebook(side); self.tabs=tabs; tabs.pack(fill='both',expand=True)
        results=ttk.Frame(tabs,style='Panel.TFrame'); advanced=ttk.Frame(tabs,padding=5); tabs.add(results,text='Results'); tabs.add(advanced,text='Advanced'); self.support_host=ttk.Frame(tabs); tabs.add(self.support_host,text='Supports')
        self.cards=tk.Text(results,width=29,height=12,wrap='word',bg='white',fg=ink,relief='flat',padx=5,pady=6,font=('TkDefaultFont',8)); rs=ttk.Scrollbar(results,command=self.cards.yview); rs.pack(side='right',fill='y'); self.cards.configure(yscrollcommand=rs.set); self.cards.pack(fill='both',expand=True)
        self.cards.tag_configure('heading',font=('TkDefaultFont',8,'bold'),spacing1=5); self.cards.tag_configure('value',font=('TkDefaultFont',10,'bold')); self.cards.configure(state='disabled')
        self.history=[]; self.redo_history=[]; self.last_request=None; self.threshold=tk.StringVar(); self.detailed=tk.BooleanVar(); ttk.Checkbutton(advanced,text='Detailed analysis',variable=self.detailed).pack(anchor='w'); ttk.Label(advanced,text='Thin threshold (STL units)').pack(anchor='w'); ttk.Entry(advanced,textvariable=self.threshold,width=10).pack(anchor='w',pady=(0,6))
        SoftButton(advanced,'Reanalyze current files',self.reanalyze).pack(anchor='w',pady=(0,6))
        self.info=tk.Text(advanced,wrap='word',width=28,height=10,relief='flat',padx=5,pady=5,font=('TkDefaultFont',8)); scroll=ttk.Scrollbar(advanced,command=self.info.yview); scroll.pack(side='right',fill='y'); self.info.configure(yscrollcommand=scroll.set); self.info.pack(fill='both',expand=True); self.info.tag_configure('heading',font=('TkDefaultFont',8,'bold'),spacing1=8); self.info.tag_configure('unknown',foreground='#b45309'); self.info.configure(state='disabled')
        self.status=tk.StringVar(value='Open an STL file • Local processing • No uploads'); ttk.Label(root,textvariable=self.status,padding=(16,3)).pack(fill='x'); self.progress=BusyBar(root,mode='determinate'); self.progress.pack(fill='x',padx=16,pady=(0,6))
        root.after_idle(lambda: pane.sashpos(0,max(400,pane.winfo_width()-280)))
        self.canvas.bind('<ButtonPress-2>',self.press); self.canvas.bind('<B2-Motion>',self.pan); self.canvas.bind('<ButtonPress-3>',self.press); self.canvas.bind('<B3-Motion>',self.pan); self.canvas.bind('<Shift-B1-Motion>',self.pan); self.canvas.bind('<Configure>',lambda _:self.draw()); self.canvas.bind('<ButtonPress-1>',self.press); self.canvas.bind('<B1-Motion>',self.move); self.canvas.bind('<MouseWheel>',lambda e:self.scale(1.12 if e.delta>0 else 1/1.12)); self.canvas.bind('<Button-4>',lambda e:self.scale(1.12)); self.canvas.bind('<Button-5>',lambda e:self.scale(1/1.12))
        root.protocol('WM_DELETE_WINDOW',self.close); root.bind('<Command-o>',lambda e:self.open() if not self.future and not self.preview_future and not getattr(self,'support_panel',None) else None); root.bind('<Control-o>',lambda e:self.open() if not self.future and not self.preview_future and not getattr(self,'support_panel',None) else None)
    @staticmethod
    def warm_renderer():
        start=perf_counter(); load_render_modules(); return perf_counter()-start
    def open(self):
        p=filedialog.askopenfilename(filetypes=[('STL','*.stl'),('All files','*')]);
        if p:self.start([p])
    def batch(self):
        p=filedialog.askopenfilenames(filetypes=[('STL','*.stl')]);
        if p:self.start(p)
    def compare(self):
        p=filedialog.askopenfilenames(filetypes=[('STL','*.stl')]);
        if len(p)==2:self.start(p,True)
        elif p:messagebox.showinfo('Compare','Select exactly two files.')
    @staticmethod
    def analyze(paths, comparison):
        reports=[]
        for p in paths:
            try: reports.append({'file':str(p),**inspect(load_stl(p))})
            except (ValueError,OSError) as e:reports.append({'file':str(p),'error':str(e)})
        if comparison and all('error' not in r for r in reports):
            a,b=reports; b['comparison_kind']='summary_and_quantized_triangle_multiset' if 'quantized_triangle_multiset_equal' in b else 'summary_only'; b['triangle_count_delta']=b['triangle_count']-a['triangle_count']; b['surface_area_delta']=b['surface_area']-a['surface_area']
        return reports
    def work(self,paths,comparison,detailed=False,threshold=None):
        reports=[]; prepared=None; timings={}; comparison_mesh=None
        for i,p in enumerate(paths):
            if self.cancel_event.is_set():break
            try:
                self.events.put(f'Reading {i+1}/{len(paths)}'); start=perf_counter(); t=load_stl(p); read=perf_counter()-start
                if self.cancel_event.is_set():break
                self.events.put(f'Analyzing {i+1}/{len(paths)}'); start=perf_counter(); r={'file':str(p),**inspect(t,detailed=detailed,thickness_threshold=threshold)}; analysis=perf_counter()-start
                if self.cancel_event.is_set():break
                if i==0:
                    self.events.put('Preparing full geometry'); start=perf_counter(); bad=np.zeros(len(t),bool)
                    for ids in r['issues'].values():bad[ids]=True
                    prepared=prepare_mesh(t,bad); timings={'read':read,'analysis':analysis,'prepare':perf_counter()-start}
                if comparison:
                    if i==0: comparison_mesh=t
                    elif comparison_mesh is not None:
                        r["quantized_triangle_multiset_equal"]=triangle_set_comparison(comparison_mesh,t,1e-5)
                        if detailed: r["sampled_surface_distance"]=sampled_surface_distance(comparison_mesh,t)
                reports.append(r)
            except (ValueError,OSError) as e:reports.append({'file':str(p),'error':str(e)})
        if comparison and len(reports)==2 and all('error' not in r for r in reports):
            a,b=reports; b['comparison_kind']='summary_and_quantized_triangle_multiset' if 'quantized_triangle_multiset_equal' in b else 'summary_only'; b['triangle_count_delta']=b['triangle_count']-a['triangle_count']; b['surface_area_delta']=b['surface_area']-a['surface_area']
        return reports,prepared,timings
    def reanalyze(self):
        if self.last_request and not self.future and not self.preview_future: self.start(*self.last_request)
    def start(self,paths,comparison=False):
        if self.future or self.preview_future or getattr(self,'support_panel',None) is not None:return
        try:
            threshold=float(self.threshold.get()) if self.threshold.get().strip() else None
            if threshold is not None and (not np.isfinite(threshold) or threshold<=0): raise ValueError()
        except ValueError:
            messagebox.showerror("Invalid threshold","Enter a positive finite number in STL units."); return
        self.last_request=(tuple(paths),comparison)
        self.cancel_event.clear(); self.summary.configure(text='Analyzing…'); self.face_label.configure(text='Model preview'); self.cards.configure(state='normal'); self.cards.delete('1.0','end'); self.cards.configure(state='disabled'); self.info.configure(state='normal'); self.info.delete('1.0','end'); self.info.configure(state='disabled'); self.status.set('Reading…'); self.reports=[]; self.mesh=None; self.draw(); self.list.configure(values=[],state='disabled'); self.list.set('')
        for b in self.buttons:b.configure(state='disabled')
        self.cancel_button.configure(state='normal'); self.progress.start_busy()
        self.future=self.pool.submit(self.work,paths,comparison,self.detailed.get(),threshold); self.root.after(80,self.poll)
    def poll(self):
        try:
            while True:self.status.set(self.events.get_nowait())
        except Empty:pass
        if not self.future.done():self.root.after(80,self.poll);return
        try:
            self.reports,self.prepared,self.timings=self.future.result(); self.list.configure(values=[f'{i+1}. {Path(r["file"]).name}' for i,r in enumerate(self.reports)])
            if self.reports:self.list.current(0); self.select()
            self.status.set(('Cancelled • ' if self.cancel_event.is_set() else '')+f'{sum("error" not in r for r in self.reports)}/{len(self.reports)} analyzed • Not manufacturing certification')
        except Exception as e:messagebox.showerror('Analysis failed',str(e))
        finally:
            self.future=None; self.idle_progress(); self.cancel_button.configure(state='disabled'); self.list.configure(state='readonly')
            for b in self.buttons:b.configure(state='normal')
    def select(self,event=None):
        i=self.list.current()
        if i<0:return
        r=self.reports[i]; self.show_summary(r); self.mesh=None; self.info.configure(state='normal'); self.info.delete('1.0','end')
        for line in report_lines(r):self.info.insert('end',line+'\n','heading' if line.isupper() else 'unknown' if line.startswith('•') else ())
        self.info.configure(state='disabled')
        if 'error' not in r:
            if i==0 and self.prepared is not None:
                self.apply_preview(self.prepared)
            else:
                self.preview_generation+=1
                self.list.configure(state='disabled')
                self.status.set('Preparing selected model…')
                self.preview_future=self.pool.submit(self.prepare_selected,r)
                self.root.after(80,self.poll_preview)
        else:self.draw()
    def show_summary(self,r):
        self.cards.configure(state='normal'); self.cards.delete('1.0','end')
        if 'error' in r:
            self.summary.configure(text='Analysis failed'); self.cards.insert('end',r['error'])
        else:
            self.summary.configure(text=f"{r['triangle_count']:,} triangles • {len(r['not_checked'])} checks not performed")
            def val(k):
                v=r.get(k); return 'Unknown' if v is None else ('Yes' if v else 'No') if isinstance(v,bool) else f'{v:,.2f}' if isinstance(v,float) and k!='tolerance' else f'{v:,}' if isinstance(v,int) else str(v)
            for a,b in [('triangle_count','edge_connected_components'),('surface_area','signed_volume_candidate'),('closed_consistent_edges','tolerance')]:
                row=tk.Frame(self.cards,bg='white'); row.columnconfigure((0,1),weight=1,uniform='metric')
                for col,k in enumerate((a,b)):
                    label={'triangle_count':'Triangles','edge_connected_components':'Components','signed_volume_candidate':'Volume candidate','closed_consistent_edges':'Closed edges'}.get(k,k.replace('_',' ').capitalize())
                    cell=tk.Frame(row,bg='white'); cell.grid(row=0,column=col,sticky='nsew',padx=3,pady=2)
                    tk.Label(cell,text=label,bg='white',fg='#526070',font=('TkDefaultFont',8),wraplength=130,justify='left').pack(anchor='w')
                    tk.Label(cell,text=val(k),bg='white',fg='#243140',font=('TkDefaultFont',10,'bold')).pack(anchor='w')
                self.cards.window_create('end',window=row); self.cards.insert('end','\n')
            self.cards.insert('end','FACE DIAGNOSTICS\n','heading')
            for k,v in r['issues'].items(): self.cards.insert('end',f"{k.replace('_',' ').capitalize()}: {len(v):,}\n")
            for k in ('boundary_edges','non_manifold_edges','winding_conflict_edges'): self.cards.insert('end',f"{k.replace('_',' ').capitalize()}: {val(k)}\n")
            self.cards.insert('end','NOT CHECKED\n','heading')
            for k in r['not_checked']: self.cards.insert('end',k.replace('_',' ')+'\n')
            self.cards.insert('end','Units: unspecified STL units\nFull report in Advanced.')
        self.cards.configure(state='disabled')
    @staticmethod
    def prepare_selected(r):
        t=load_stl(r['file']); bad=np.zeros(len(t),bool)
        for ids in r['issues'].values():bad[ids]=True
        return prepare_mesh(t,bad)
    def poll_preview(self):
        if not self.preview_future.done():self.root.after(80,self.poll_preview);return
        try:self.apply_preview(self.preview_future.result()); self.status.set('Preview ready')
        except Exception as e:messagebox.showerror('Preview failed',str(e))
        finally:self.preview_future=None; self.list.configure(state='readonly')
    def apply_preview(self,prepared):
        try:
            start=perf_counter()
            from .viewer import Viewer
            if self.viewer is None:
                self.viewer=Viewer(); self.timings["viewer_import"]=self.viewer.import_seconds
                if self.warmup.done() and self.warmup.exception() is None:self.timings["viewer_preload"]=self.warmup.result()
            mesh_start=perf_counter()
            self.viewer.set_prepared(prepared); self.mesh=True
            self.timings['viewer_mesh']=perf_counter()-mesh_start
            self.timings['viewer_setup']=perf_counter()-start; self.first_frame=True
        except Exception as e:messagebox.showerror('Preview failed',str(e))
        self.reset()
    def reset(self):
        if self.mesh is not None:self.viewer.reset(self.direction.get())
        self.draw()
    def press(self,e):self.drag=(e.x,e.y)
    def move(self,e):
        if self.drag and self.mesh is not None:
            self.viewer.orbit(e.x-self.drag[0],e.y-self.drag[1]); self.drag=(e.x,e.y); self.draw()
    def pan(self,e):
        if self.drag and self.mesh is not None:
            self.viewer.pan(e.x-self.drag[0],e.y-self.drag[1],self.canvas.winfo_height()); self.drag=(e.x,e.y); self.draw()
    def scale(self,f):
        if self.mesh is not None:self.viewer.zoom(f); self.draw()
    def draw(self):
        if self.pending is None:self.pending=self.root.after(20,self.render)
    def render(self):
        self.pending=None; c=self.canvas; w,h=c.winfo_width(),c.winfo_height()
        if self.mesh is None:c.delete('all'); c.create_text(w/2,h/2,text='Open an STL model',fill='#526070');return
        if min(w,h)<2:return
        start=perf_counter(); self.viewer.section(self.section.get(),self.section_axis.get(),self.section_pos.get()/100); data=self.viewer.frame(w,h,self.wire.get()); c.delete('all')
        if self.image is None:self.image=tk.PhotoImage(data=data,format='PPM')
        else:self.image.configure(data=data,format='PPM')
        c.create_image(0,0,anchor='nw',image=self.image)
        if self.first_frame:
            self.first_frame=False; self.timings['first_frame']=perf_counter()-start
            print('STL timings (seconds):',self.timings,flush=True)
        self.face_label.configure(text=f'{self.viewer.count:,} model faces • red = flagged' + (f' • {self.viewer.support_count:,} blue support faces' if self.viewer.support_count else ''))
    def support_designer(self):
        from .designer_gui import open_designer
        if self.future or self.preview_future:return
        i=self.list.current()
        if i<0 or self.mesh is None or 'error' in self.reports[i]:
            open_designer(self.root); return
        from .support_preview import open_support_preview
        open_support_preview(self, self.reports[i]['file'])

    def convert_selected(self):
        from .convert_gui import open_convert
        open_convert(self)

    def create_selected(self):
        from .create_gui import open_create
        open_create(self)

    def needs_model(self,action):
        """Explain why a button did nothing instead of ignoring the click."""
        i=self.list.current()
        if i>=0 and 'error' not in self.reports[i]:return False
        messagebox.showinfo(action,'This file could not be read. Open another STL first.' if i>=0 else 'Open an STL file first.')
        return True
    def idle_progress(self):
        self.progress.stop();self.progress.configure(mode='determinate',value=0)

    def split_selected(self):
        if self.future or self.preview_future or getattr(self,"support_panel",None): return
        i=self.list.current()
        if self.needs_model('Split'): return
        from .split_gui import open_split
        open_split(self,self.reports[i]["file"])

    def optimize_selected(self):
        if self.future or self.preview_future:return
        i=self.list.current()
        if self.needs_model('Optimize'):return
        source=self.reports[i]['file']
        open_operations(self, source)

    def run_operation(self, source, mode, options):
        if self.future or self.preview_future or getattr(self,'support_panel',None) is not None:return
        i=self.list.current()
        if i<0 or self.reports[i].get('file')!=source:
            messagebox.showerror('Optimize','Model selection changed. Reopen Optimize.');return
        if mode=='supports':self.support_designer();return
        dest=filedialog.asksaveasfilename(defaultextension='.stl',initialfile=Path(source).stem+'-'+mode+'.stl',filetypes=[('STL','*.stl')])
        if not dest:return
        if Path(dest).exists():messagebox.showerror('Optimize','Choose a new file');return
        self.status.set('Preparing candidate…');self.progress.start_busy()
        for b in self.buttons:b.configure(state='disabled')
        self.list.configure(state='disabled')
        self.preview_future=self.pool.submit(self.optimize_file,source,dest,mode,options)
        self.root.after(80,lambda:self.poll_repair(dest))
    @staticmethod
    def optimize_file(source,dest,mode,options):
        from .optimize import transform
        from .repair import export_stl
        from .printprep import orient,supports
        original=load_stl(source)
        if mode in ('orient','supports'): t,r={'orient':orient,'supports':supports}[mode](original,**options)
        else: t,r=transform(original,mode,**options)
        r['exported']=export_stl(dest,t);return r
    def ready_selected(self):
        if self.future or self.preview_future or getattr(self,'support_panel',None) is not None:return
        if self.needs_model('Print ready'):return
        from .ready import PRINTERS
        source=self.reports[self.list.current()]['file']
        box=tk.Toplevel(self.root);box.title('Print ready');box.transient(self.root);box.configure(bg='#ffffff',padx=18,pady=14)
        tk.Label(box,text='Repair, orient and support this model in one step.\nYou get one 3MF file to open in your slicer.',justify='left',bg='#ffffff').pack(anchor='w',pady=(0,10))
        printer=ttk.Combobox(box,state='readonly',width=40,values=[f"{k} ({' × '.join(f'{v:g}' for v in s)} mm)" for k,s in PRINTERS.items()]);printer.current(0);printer.pack(anchor='w')
        units=ttk.Combobox(box,state='readonly',width=40,values=['File units: millimetres','File units: centimetres','File units: inches','File units: metres']);units.current(0);units.pack(anchor='w',pady=(6,0))
        from .support_styles import GALLERY
        design=ttk.Combobox(box,state='readonly',width=40,values=['Support design: '+v for v in GALLERY.values()]);design.current(0);design.pack(anchor='w',pady=(6,0))
        wants=tk.BooleanVar(box,True);turn=tk.BooleanVar(box,True)
        tk.Checkbutton(box,text='Add supports (experimental)',variable=wants,bg='#ffffff',highlightthickness=0).pack(anchor='w',pady=(8,0))
        tk.Checkbutton(box,text='Find the best side down',variable=turn,bg='#ffffff',highlightthickness=0).pack(anchor='w')
        def go():
            bed=list(PRINTERS.values())[printer.current()];options=dict(add_supports=wants.get(),turn=turn.get(),units=('mm','cm','in','m')[units.current()],style=list(GALLERY)[design.current()]);box.destroy();self.run_ready(source,bed,options)
        row=tk.Frame(box,bg='#ffffff');row.pack(anchor='e',pady=(12,0))
        ttk.Button(row,text='Cancel',command=box.destroy).pack(side='left',padx=6);ttk.Button(row,text='Save 3MF',command=go).pack(side='left')
        self.ready_box=box
    def run_ready(self,source,bed,options):
        dest=filedialog.asksaveasfilename(defaultextension='.3mf',initialfile=Path(source).stem+'-ready.3mf',filetypes=[('3MF','*.3mf'),('STL','*.stl')])
        if not dest:return
        if Path(dest).exists():messagebox.showerror('Print ready','Choose a new file; existing files are never overwritten.');return
        self.status.set('Preparing the model for printing…');self.progress.start_busy()
        for b in self.buttons:b.configure(state='disabled')
        self.list.configure(state='disabled')
        self.preview_future=self.pool.submit(self.ready_file,source,dest,bed,options);self.root.after(80,lambda:self.poll_ready(dest))
    @staticmethod
    def ready_file(source,dest,bed,options):
        from .ready import make_ready,write_ready
        model,columns,report=make_ready(load_stl(source),bed,**options);write_ready(dest,model,columns,bed)
        return report,prepare_mesh(model,np.zeros(len(model),bool)),columns
    def poll_ready(self,dest):
        if not self.preview_future.done():self.root.after(80,lambda:self.poll_ready(dest));return
        from .ready import describe,find_slicer,open_in_slicer
        result=None
        try:result=self.preview_future.result()
        except Exception as e:logging.getLogger('stl').exception('Print preparation failed');messagebox.showerror('Print ready',str(e));self.status.set('No file was made • Original unchanged')
        finally:
            self.preview_future=None;self.idle_progress();self.list.configure(state='readonly')
            for b in self.buttons:b.configure(state='normal')
        if result is None:return
        report,prepared,columns=result;self.apply_preview(prepared)
        if columns is not None:self.viewer.set_supports(columns);self.draw()
        self.status.set(f'Saved {Path(dest).name}');text='\n'.join(describe(report))
        text=text.replace(', or use --no-supports','')
        if find_slicer() and report['fits']:
            if messagebox.askyesno('Print ready',text+'\n\nOpen it in your slicer now?'):open_in_slicer(dest)
        else:messagebox.showinfo('Print ready',text)

    def repair_selected(self):
        if self.future or self.preview_future:return
        i=self.list.current()
        if self.needs_model('Repair'):return
        source=self.reports[i]['file']
        dest=filedialog.asksaveasfilename(defaultextension='.stl',initialfile=Path(source).stem+'-repaired.stl',filetypes=[('STL','*.stl')])
        if not dest:return
        if Path(dest).exists():messagebox.showerror('Repair','Choose a new file; existing files are never overwritten.');return
        self.status.set('Repairing candidate…'); self.progress.start_busy()
        for b in self.buttons:b.configure(state='disabled')
        self.list.configure(state='disabled')
        self.preview_future=self.pool.submit(self.repair_file,source,dest)
        self.root.after(80,lambda:self.poll_repair(dest))
    @staticmethod
    def repair_file(source,dest):
        from .repair import repair,export_stl
        t,result=repair(load_stl(source)); result['exported']=export_stl(dest,t); return result
    def undo_candidate(self):
        if self.future or self.preview_future or getattr(self,'support_panel',None) or not self.history:return
        source,dest=self.history.pop();self.redo_history.append((source,dest));self.start([source])
    def redo_candidate(self):
        if self.future or self.preview_future or getattr(self,'support_panel',None) or not self.redo_history:return
        source,dest=self.redo_history.pop();self.history.append((source,dest));self.start([dest])
    def poll_repair(self,dest):
        if not self.preview_future.done():self.root.after(80,lambda:self.poll_repair(dest));return
        try:
            r=self.preview_future.result(); a=r['exported']; b=r['before']
            if r.get('operation')=='supports':
                messagebox.showinfo('Separate support candidate',f"Profile: {r.get('style','normal')}\nColumns: {r['columns']}\nProcessed candidates: {r['processed_candidates']} / {r['sampled_candidates']}\nRejected: {r['rejected']}\nOverhang faces: {r['overhang_faces']}\nSeparate STL only; original model unchanged. Not complete support planning.")
            elif 'operation' in r:
                messagebox.showinfo('Mesh candidate',f"{r['operation']}: {b['triangle_count']} → {a['triangle_count']} faces\nBoundary edges: {b['boundary_edges']} → {a['boundary_edges']}\nNon-manifold edges: {b['non_manifold_edges']} → {a['non_manifold_edges']}\nClosed consistent edges: {a['closed_consistent_edges']}\nNot a printability guarantee. Original unchanged.")
            else:messagebox.showinfo('Repair candidate',f"Removed: {r['removed_faces']} | Reoriented: {r['flipped_faces']} | Planar holes filled: {r['filled_holes']} | Rejected paths: {r['rejected_boundary_paths']}\nBoundary edges: {b['boundary_edges']} → {a['boundary_edges']}\nNon-manifold edges: {b['non_manifold_edges']} → {a['non_manifold_edges']}\nClosed consistent edges: {a['closed_consistent_edges']}\nNot a printability guarantee. Original unchanged.")
            success=True
        except Exception as e:logging.getLogger('stl').exception('Mesh operation failed');messagebox.showerror('Operation failed',str(e));success=False
        finally:
            self.preview_future=None; self.idle_progress(); self.list.configure(state='readonly')
            for b in self.buttons:b.configure(state='normal')
        if success:
            i=self.list.current()
            if i>=0:self.history.append((self.reports[i]['file'],dest));self.redo_history.clear()
            self.start([dest])
        else:self.status.set('Operation failed • Original unchanged')
    def export(self):
        if not self.reports:messagebox.showinfo('Export report','Open an STL file first.');return
        p=filedialog.asksaveasfilename(defaultextension='.json',filetypes=[('JSON','*.json'),('CSV','*.csv'),('HTML','*.html')]);
        if p:
            try:export_reports(p,self.reports)
            except (OSError,ValueError) as e:messagebox.showerror('Export failed',str(e))
    def close(self):
        if not self.warmup.done() or (self.future and not self.future.done()) or (self.preview_future and not self.preview_future.done()):messagebox.showinfo('Analysis running','Wait for analysis to finish before closing.');return
        self.pool.shutdown(wait=False)
        if self.pending is not None:self.root.after_cancel(self.pending)
        if self.viewer is not None:self.viewer.close()
        self.root.destroy()

def main():
    root=tk.Tk()
    logger=logging.getLogger('stl'); logger.setLevel(logging.INFO)
    try:
        path=Path.home()/'.stl-model-inspector'; path.mkdir(exist_ok=True)
        handler=RotatingFileHandler(path/'desktop.log',maxBytes=1000000,backupCount=2,encoding='utf-8');logger.addHandler(handler)
    except OSError:logger.addHandler(logging.StreamHandler())
    from importlib.metadata import version, PackageNotFoundError
    try: vtk_version=version('vtk')
    except PackageNotFoundError: vtk_version='not installed'
    logger.info('Version %s Python %s Tk %s VTK %s',__version__,sys.version,root.tk.call('info','patchlevel'),vtk_version)
    def callback_error(kind,value,tb):
        logger.error('Tk callback failed',exc_info=(kind,value,tb))
        print(f'Tk callback failed: {value}',file=sys.stderr)
        messagebox.showerror('Operation error',str(value),parent=root)
    root.report_callback_exception=callback_error
    App(root);root.mainloop()
if __name__=='__main__':main()
