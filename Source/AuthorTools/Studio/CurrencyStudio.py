"""Windows desktop currency editor. Run with Python 3.10+ and Pillow."""
import copy,json,os,queue,shutil,sys,threading,tempfile,hashlib,io,zipfile
from pathlib import Path
from ui_widgets import widget_under_pointer
import scanner_colors
sys.dont_write_bytecode=True
from studio_paths import data_directory,migrate_legacy
PORTABLE_CACHE=data_directory(Path(__compiled__.containing_dir).resolve()if __compiled__.onefile else Path(__file__).resolve().parent)if'__compiled__'in globals()else None
if PORTABLE_CACHE is not None:
    migrate_legacy(PORTABLE_CACHE)
    portable_temp=PORTABLE_CACHE/'Temp';portable_temp.mkdir(parents=True,exist_ok=True)
    os.environ['TEMP']=str(portable_temp);os.environ['TMP']=str(portable_temp);tempfile.tempdir=str(portable_temp)
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,colorchooser
from PIL import Image,ImageTk,ImageOps
import custom_frame_generation
from modular_exports import new_project_id
import custom_frame_layout
from builder import base_info,validate_project,composition_summary,pile_capacity,selected_base,selected_new,sha,MOD,FRONT,BACK,RIBBON
from studio_version import VERSION,CREATOR
import story_data,banknotes,pile_budget,coin_data
from currency_data import currency_tag,currency_label
import package_io,game_install
from build_tools import core_template
from game_ui import GameStudioMixin
from native_ui import NativeCurrencyMixin

HERE=Path(__file__).resolve().parent
FACE_SETTINGS={'front':'front_settings','back':'back_settings'}
ARTWORK_SIDES=(('front','Front',0,0,FRONT),('back','Back',0,1,BACK),('uv_front','UV Front',1,0,FRONT),('uv_back','UV Back',1,1,BACK))

def artwork_image(note,side,package=None,pack_id=None):
    uv=side.startswith('uv_')
    if uv and(note.get('no_uv',False)or note.get('keep_native_uv',False)):return None
    atlas_key='uv_atlas'if uv else'atlas'
    if package is not None:
        texture=note.get('uv'if uv else'texture')
        if not texture:return None
        with package_io.open_package(package)as content:raw=io.BytesIO(content.read(MOD+'/CurrencyPacks/'+pack_id+'/'+texture))
        atlas=True
    else:
        raw=note.get(atlas_key)or note.get(side)
        if not raw:return None
        atlas=bool(note.get(atlas_key))
    with Image.open(raw)as image:result=ImageOps.exif_transpose(image).convert('RGB')
    if atlas:result=result.crop(FRONT if side in('front','uv_front')else BACK)
    return result
def workspace():
    if PORTABLE_CACHE is not None:return PORTABLE_CACHE
    for parent in HERE.parents:
        if(parent/'Source/Scripts/CFQuests.lua').exists():return parent
    return HERE

class ArtworkViewer(tk.Toplevel):
    def __init__(self,parent,image,title,save_name=None):
        super().__init__(parent)
        self.title(title+' · Image viewer');self.transient(parent);self.geometry('1000x680');self.minsize(500,360)
        self.original=image.copy();self.zoom=1.0;self.fitted=True;self.offset=(0,0)
        self.max_zoom=min(8.0,8192/max(image.size),(16000000/(image.width*image.height))**.5)
        bar=ttk.Frame(self,padding=8);bar.pack(fill='x');self.zoom_text=tk.StringVar()
        for text,command in(('-',lambda:self.set_zoom(self.zoom/1.25)),('+',lambda:self.set_zoom(self.zoom*1.25)),('Fit',self.fit),('100%',lambda:self.set_zoom(1.0))):ttk.Button(bar,text=text,command=command,width=7).pack(side='left',padx=(0,6))
        if save_name:
            def save():
                path=filedialog.asksaveasfilename(parent=self,title='Save original PNG',initialfile=save_name,defaultextension='.png',filetypes=[('PNG image','*.png')])
                if path:self.original.save(path,format='PNG')
            ttk.Button(bar,text='Save PNG…',command=save).pack(side='left',padx=4)
        ttk.Label(bar,textvariable=self.zoom_text).pack(side='left',padx=10)
        ttk.Label(bar,text='Mouse wheel: zoom · Drag: move',style='Muted.TLabel').pack(side='right')
        body=ttk.Frame(self);body.pack(fill='both',expand=True);body.rowconfigure(0,weight=1);body.columnconfigure(0,weight=1)
        self.canvas=tk.Canvas(body,bg='#24313b',highlightthickness=0,cursor='fleur');self.canvas.grid(row=0,column=0,sticky='nsew')
        vertical=ttk.Scrollbar(body,orient='vertical',command=self.canvas.yview);vertical.grid(row=0,column=1,sticky='ns')
        horizontal=ttk.Scrollbar(body,orient='horizontal',command=self.canvas.xview);horizontal.grid(row=1,column=0,sticky='ew')
        self.canvas.configure(yscrollcommand=vertical.set,xscrollcommand=horizontal.set)
        self.item=self.canvas.create_image(0,0,anchor='nw')
        self.canvas.bind('<Configure>',lambda event:self.fit()if self.fitted else self.draw())
        self.canvas.bind('<MouseWheel>',self.wheel)
        self.canvas.bind('<ButtonPress-1>',lambda event:self.canvas.scan_mark(event.x,event.y))
        self.canvas.bind('<B1-Motion>',lambda event:self.canvas.scan_dragto(event.x,event.y,gain=1))
        self.bind('<Escape>',lambda event:self.destroy());self.after_idle(self.fit)

    def fit(self):
        self.fitted=True
        self.zoom=max(.01,min(1.0,self.max_zoom,(max(1,self.canvas.winfo_width()-20))/self.original.width,(max(1,self.canvas.winfo_height()-20))/self.original.height))
        self.draw();self.canvas.xview_moveto(0);self.canvas.yview_moveto(0)

    def set_zoom(self,value,anchor=None):
        x,y=anchor or(self.canvas.winfo_width()/2,self.canvas.winfo_height()/2)
        ix=(self.canvas.canvasx(x)-self.offset[0])/self.zoom;iy=(self.canvas.canvasy(y)-self.offset[1])/self.zoom
        self.fitted=False;self.zoom=max(.05,min(self.max_zoom,value));self.draw()
        width=max(self.render_size[0],self.canvas.winfo_width());height=max(self.render_size[1],self.canvas.winfo_height())
        self.canvas.xview_moveto((self.offset[0]+ix*self.zoom-x)/width);self.canvas.yview_moveto((self.offset[1]+iy*self.zoom-y)/height)

    def draw(self):
        self.render_size=(max(1,round(self.original.width*self.zoom)),max(1,round(self.original.height*self.zoom)))
        self.photo=ImageTk.PhotoImage(self.original.resize(self.render_size,Image.Resampling.LANCZOS),master=self)
        width=max(self.render_size[0],self.canvas.winfo_width());height=max(self.render_size[1],self.canvas.winfo_height())
        self.offset=(max(0,(width-self.render_size[0])//2),max(0,(height-self.render_size[1])//2))
        self.canvas.itemconfigure(self.item,image=self.photo);self.canvas.coords(self.item,*self.offset);self.canvas.configure(scrollregion=(0,0,width,height))
        self.zoom_text.set(str(round(self.zoom*100))+'% · '+str(self.original.width)+' × '+str(self.original.height)+' px')

    def wheel(self,event):
        if event.delta:self.set_zoom(self.zoom*(1.2 if event.delta>0 else 1/1.2),(event.x,event.y))
        return 'break'

class Studio(NativeCurrencyMixin,GameStudioMixin,tk.Tk):
    def __init__(self):
        if '__compiled__'not in globals()and 'WindowsApps'in sys.base_prefix:
            # Tcl's native loader cannot read scripts from some packaged Python
            # locations. Set a readable matching copy BEFORE Tcl initializes.
            source=Path(sys.base_prefix)/'tcl'
            cache=workspace()/'StudioRuntimeCache'/hashlib.sha256(str(source).encode()).hexdigest()[:12]
            if not(cache/'tcl8.6/init.tcl').is_file():shutil.copytree(source,cache,dirs_exist_ok=True)
            os.environ['TCL_LIBRARY']=str(cache/'tcl8.6');os.environ['TK_LIBRARY']=str(cache/'tk8.6')
        super().__init__()
        self.title('Currency Studio · Cash Cleaner Simulator');self.geometry('1280x900');self.minsize(1120,790)
        self.configure(bg='#eef3f5');self.currencies=[];self.current=None;self.note_index=None;self.base=None;self.base_selection={};self.story_choices={};self.story_widgets={};self.loaded_base_path=None;self.events=queue.Queue();self.photos=[];self.composition_photos=[];self.composition_rows={}
        self.vars={k:tk.StringVar()for k in('id','code','series','name','symbol','icon_image','usd_rate','value','front','back','uv_front','uv_back','atlas','uv_atlas','tape_donor','tape_color','ribbon_image','scanner_band','scanner_background','credits')}
        self.base_edits={};self.editing_base=None;self.identity_entries={};self.frame_sets={};self.frame_preview_members={}
        self.collectible=tk.BooleanVar(value=False)
        self.is_vertical={side:tk.BooleanVar(value=False) for side in FACE_SETTINGS}
        self.no_uv=tk.BooleanVar(value=True);self.base_path=tk.StringVar();self.output=tk.StringVar(value=str(workspace()/'StudioBuilds'));self.release=tk.StringVar(value='CurrencyFramework-Custom');self.status=tk.StringVar(value="Add a currency or open a saved project.");self.counts=tk.StringVar(value='')
        self.base_display=tk.StringVar();self.base_path.trace_add('write',self.update_base_display)
        self.pack_id=new_project_id()
        self.build_format=tk.StringVar(value='ZIP')
        style=ttk.Style(self);style.theme_use('clam')
        style.configure('.',font=('Segoe UI',10),background='#eef3f5',foreground='#182e3b')
        style.configure('TFrame',background='#eef3f5');style.configure('Card.TFrame',background='white')
        style.configure('Card.TLabel',background='white');style.configure('Title.TLabel',font=('Segoe UI Semibold',26))
        style.configure('CardMuted.TLabel',background='white',foreground='#637b87')
        style.configure('Compact.TButton',padding=(10,5))
        style.configure('Heading.TLabel',font=('Segoe UI Semibold',15));style.configure('Muted.TLabel',foreground='#637b87')
        style.configure('TButton',padding=(12,8));style.configure('Accent.TButton',background='#087f8c',foreground='white',font=('Segoe UI Semibold',10))
        style.map('Accent.TButton',background=[('active','#056b77'),('disabled','#94abb1')])
        style.configure('Treeview',rowheight=32,background='white',fieldbackground='white',borderwidth=0)
        style.configure('Currency.Treeview',rowheight=36,font=('Segoe UI',11),background='white',fieldbackground='white',borderwidth=0)
        style.map('Currency.Treeview',background=[('selected','#d9eff0')],foreground=[('selected','#124b53')])
        style.configure('Treeview.Heading',font=('Segoe UI Semibold',10),padding=8)
        self._layout();self.setup_game_controls();self.setup_native_controls();self.after(100,self._events)
        self.editing_enabled(False)
        core=core_template(required=False)
        if core is not None:
            self.base_path.set(str(core))
            try:self.load_base(silent=True)
            except Exception:self.base_path.set('')
        # Show the completed editor even when a console-less parent supplied
        # a hidden initial startup state; avoid displaying half-built widgets.
        self.update_idletasks();self.withdraw();self.after(100,self.deiconify)

    def _workspace(self):return workspace()

    def artwork_viewer(self,image,title,save_name=None):
        return ArtworkViewer(self,image,title,save_name=save_name)

    def _layout(self):
        top=ttk.Frame(self,padding=(24,18));top.pack(fill='x');self.top_bar=top
        brand=ttk.Frame(top);brand.pack(side='left')
        ttk.Label(brand,text='Currency Studio',style='Title.TLabel').pack(anchor='w')
        ttk.Label(brand,text='Custom currencies for Cash Cleaner Simulator',style='Muted.TLabel').pack(anchor='w')
        ttk.Button(top,text='About',command=self.about).pack(side='right',padx=(8,0))
        ttk.Button(top,text="Open project",command=self.open_project).pack(side='right')
        ttk.Button(top,text="Import ZIPs…",command=lambda:self.guarded(self.import_pack_archives)).pack(side='right',padx=8)
        ttk.Button(top,text="Save project",command=self.save_project).pack(side='right',padx=8)
        ttk.Button(top,text='New package',command=lambda:self.guarded(self.new_package)).pack(side='right',padx=8)
        paths=ttk.Frame(self,padding=(24,0,24,14));paths.pack(fill='x');paths.columnconfigure(1,weight=1)
        ttk.Label(paths,text="Project source").grid(row=0,column=0,sticky='w',padx=(0,12))
        ttk.Entry(paths,textvariable=self.base_display,state='readonly').grid(row=0,column=1,sticky='ew')
        ttk.Label(paths,textvariable=self.counts,style='Muted.TLabel').grid(row=1,column=1,sticky='w',pady=(5,0))
        body=ttk.Panedwindow(self,orient='horizontal');body.pack(fill='both',expand=True,padx=24)
        sidebar=ttk.Frame(body,padding=12);body.add(sidebar,weight=1);self.currency_sidebar=sidebar
        self.currency_list_heading=ttk.Label(sidebar,text="New currencies",font=('Segoe UI Semibold',13));self.currency_list_heading.pack(anchor='w',pady=(0,10))
        currency_rows=ttk.Frame(sidebar);currency_rows.pack(fill='both',expand=True)
        self.list=ttk.Treeview(currency_rows,show='tree',selectmode='browse',height=5,style='Currency.Treeview');self.list.column('#0',width=170,minwidth=100,stretch=True)
        self.list.pack(side='left',fill='both',expand=True)
        currency_scroll=ttk.Scrollbar(currency_rows,orient='vertical',command=self.list.yview);currency_scroll.pack(side='right',fill='y');self.list.configure(yscrollcommand=currency_scroll.set)
        self.list.bind('<ButtonRelease-1>',self.select_currency)
        self.list.bind('<KeyRelease>',lambda event:self.select_currency()if event.keysym in('Up','Down','Home','End','Prior','Next','space','Return')else None)
        ttk.Button(sidebar,text="+ Add currency",command=self.add_currency,style='Accent.TButton').pack(fill='x',pady=(12,6))
        ttk.Button(sidebar,text="Remove from project",command=self.remove_currency).pack(fill='x')
        self.tabs=ttk.Notebook(body);body.add(self.tabs,weight=5)
        def keep_sidebar_visible(event):
            if event.width>600 and (not getattr(self,'_sidebar_initialized',False)or body.sashpos(0)<220):
                self._sidebar_initialized=True;body.sashpos(0,220)
        body.bind('<Configure>',keep_sidebar_visible)
        self.composition_tab=ttk.Frame(self.tabs,padding=18);self.currency_tab=ttk.Frame(self.tabs);self.notes_tab=ttk.Frame(self.tabs,padding=18);self.quests_tab=ttk.Frame(self.tabs,padding=18);self.build_tab=ttk.Frame(self.tabs,padding=24)
        self.collection_frame_tab = ttk.Frame(self.tabs, padding=18)
        for frame,title in((self.composition_tab,"  Package contents  "),(self.currency_tab,"  Currency  "),(self.notes_tab,"  Banknotes & ribbons  "),(self.collection_frame_tab,"  Collection Frame  "),(self.quests_tab,'  Quests  '),(self.build_tab,"  Build  ")):self.tabs.add(frame,text=title)
        self.frame_canvas=tk.Canvas(self.collection_frame_tab,bg='#eef3f5',highlightthickness=0)
        frame_scroll=ttk.Scrollbar(self.collection_frame_tab,orient='vertical',command=self.frame_canvas.yview)
        frame_scroll.pack(side='right',fill='y');self.frame_canvas.pack(side='left',fill='both',expand=True)
        self.frame_canvas.configure(yscrollcommand=frame_scroll.set)
        self.frame_content=ttk.Frame(self.frame_canvas,padding=(0,0,12,12))
        frame_window=self.frame_canvas.create_window((0,0),window=self.frame_content,anchor='nw')
        self.frame_content.bind('<Configure>',lambda event:self.frame_canvas.configure(scrollregion=self.frame_canvas.bbox('all')))
        self.frame_canvas.bind('<Configure>',lambda event:self.frame_canvas.itemconfigure(frame_window,width=event.width))
        ttk.Label(self.frame_content, textvariable=self.vars['code'], style='Heading.TLabel').pack(anchor='w', pady=(0, 10))
        self.collection_frame_generation = tk.StringVar(master=self, value='existing')
        ttk.Radiobutton(self.frame_content, text='Existing generation',
                        variable=self.collection_frame_generation, value='existing').pack(anchor='w')
        ttk.Radiobutton(self.frame_content, text='Custom generation',
                        variable=self.collection_frame_generation, value='custom').pack(anchor='w', pady=(6, 0))
        ttk.Radiobutton(self.frame_content, text='No collection frames',
                        variable=self.collection_frame_generation, value='none').pack(anchor='w', pady=(6, 0))
        _, self.frame_layout = custom_frame_generation.editor(self.frame_content, self.collection_frame_generation, lambda: self.frame_sets, self.frame_member_previews)
        self.currency_canvas=tk.Canvas(self.currency_tab,bg='#eef3f5',highlightthickness=0)
        currency_scroll=ttk.Scrollbar(self.currency_tab,orient='vertical',command=self.currency_canvas.yview)
        currency_scroll.pack(side='right',fill='y');self.currency_canvas.pack(side='left',fill='both',expand=True)
        self.currency_canvas.configure(yscrollcommand=currency_scroll.set)
        currency_content=self.currency_content=ttk.Frame(self.currency_canvas,padding=(24,20,24,20))
        currency_window=self.currency_canvas.create_window((0,0),window=currency_content,anchor='nw')
        currency_content.bind('<Configure>',lambda event:self.currency_canvas.configure(scrollregion=self.currency_canvas.bbox('all')))
        def currency_resize(event):
            self.currency_canvas.itemconfigure(currency_window,width=event.width)
            for widget in currency_content.winfo_children():
                if isinstance(widget,ttk.Label)and widget.cget('wraplength'):widget.configure(wraplength=max(180,event.width-220))
        self.currency_canvas.bind('<Configure>',currency_resize)
        currency_content.columnconfigure(1,weight=1)
        ttk.Label(currency_content,text="Currency details",style='Heading.TLabel').grid(row=0,column=0,columnspan=2,sticky='w',pady=(0,18))
        fields=[('id',"Pack ID","For example, PLN2026. Keep this ID stable after installation."),('code',"Currency code","For example, PLN; registered as a separate game currency."),('series',"Series (optional)","Letters or digits, for example 1992. Creates a separate currency ID: code_series. Set before publishing; saved money keeps this identity."),('name',"Name","Full name of this banknote set."),('symbol',"Symbol","In-game label, such as PLN, zł or ₴."),('usd_rate',"USD per unit","Game balance: enter 1 for parity with USD. Bundled UAH uses 1 UAH = 1 USD.")]
        for row,(key,title,hint)in enumerate(fields,1):
            ttk.Label(currency_content,text=title).grid(row=row*2-1,column=0,sticky='w',padx=(0,18),pady=(9,0))
            entry=ttk.Entry(currency_content,textvariable=self.vars[key]);entry.grid(row=row*2-1,column=1,sticky='ew',pady=(9,0));self.identity_entries[key]=entry
            ttk.Label(currency_content,text=hint,style='Muted.TLabel',wraplength=650).grid(row=row*2,column=1,sticky='w',pady=(4,8))
        ttk.Label(currency_content,text="Sources / license").grid(row=13,column=0,sticky='w',pady=12)
        ttk.Entry(currency_content,textvariable=self.vars['credits']).grid(row=13,column=1,sticky='ew')
        ttk.Label(currency_content,text='T3 screen icon').grid(row=14,column=0,sticky='w',pady=(10,0))
        icon_row=ttk.Frame(currency_content);icon_row.grid(row=14,column=1,sticky='ew',pady=(10,0));icon_row.columnconfigure(0,weight=1)
        ttk.Entry(icon_row,textvariable=self.vars['icon_image'],state='readonly').grid(row=0,column=0,sticky='ew')
        ttk.Button(icon_row,text='Choose PNG…',command=lambda:self.guarded(self.choose_icon)).grid(row=0,column=1,padx=6)
        ttk.Button(icon_row,text='Auto from symbol',command=lambda:self.vars['icon_image'].set('')).grid(row=0,column=2)
        ttk.Label(currency_content,text='Square PNG · 1:1 · recommended 128 × 128 px · transparent background.\nLeave empty to generate from Symbol. Native screen size: 55 × 55.',style='Muted.TLabel',wraplength=650).grid(row=15,column=1,sticky='w',pady=4)
        self.icon_preview=ttk.Label(currency_content,background='#243a50');self.icon_preview.grid(row=16,column=1,sticky='w',pady=4)
        for key in('symbol','icon_image'):self.vars[key].trace_add('write',self.preview_icon)
        ttk.Label(currency_content,text="Currencies automatically join quests, T3, the scanner, packs and piles.",style='Muted.TLabel',wraplength=720).grid(row=17,column=0,columnspan=2,sticky='w',pady=12)
        def currency_wheel(event):
            if self.currency_canvas.yview()!=(0.0,1.0):self.currency_canvas.yview_scroll(-int(event.delta/120),'units')
            return 'break'
        def bind_currency_wheel(widget):
            widget.bind('<MouseWheel>',currency_wheel)
            for child in widget.winfo_children():bind_currency_wheel(child)
        bind_currency_wheel(currency_content);self.currency_canvas.bind('<MouseWheel>',currency_wheel)
        self._notes_layout();self._build_layout();self._composition_layout();self._quests_layout()
        from coin_ui import CoinEditor
        self.coin_editor=CoinEditor(self)
        for tab in self.tabs.tabs():self.tabs.tab(tab,text=self.tabs.tab(tab,'text').strip())
        self.tabs.bind('<<NotebookTabChanged>>',self.tab_changed)
        bottom=ttk.Frame(self,padding=(24,14));bottom.pack(side='bottom',fill='x',before=body);ttk.Label(bottom,textvariable=self.status,wraplength=1120).pack(anchor='w')

    def _notes_layout(self):
        ttk.Label(self.notes_tab,text="Denominations and artwork",style='Heading.TLabel').pack(anchor='w',pady=(0,10))
        self.notes_split=ttk.Panedwindow(self.notes_tab,orient='horizontal');self.notes_split.pack(fill='both',expand=True)
        left=ttk.Frame(self.notes_split,padding=(0,0,8,0));self.notes_list_panel=left;self.notes_split.add(left,weight=0)
        right=ttk.Frame(self.notes_split,padding=(8,0,0,0));self.notes_detail_panel=right;self.notes_split.add(right,weight=1)
        self._notes_split_initialized=False
        def initial_split(event):
            if not self._notes_split_initialized and event.width>100:
                self._notes_split_initialized=True;self.notes_split.sashpos(0,165)
        self.notes_split.bind('<Configure>',initial_split)
        actions=ttk.Frame(left);actions.pack(fill='x',pady=(0,8));self.note_actions=actions
        self.add_note_button=ttk.Button(actions,text="+ Banknote",command=self.add_note);self.add_note_button.pack(fill='x')
        note_list=ttk.Frame(left);self.note_list=note_list;note_list.pack(fill='both',expand=True);note_list.rowconfigure(0,weight=1);note_list.columnconfigure(0,weight=1)
        self.table=ttk.Treeview(note_list,columns=('value',),show='headings',height=9,selectmode='browse')
        self.table.heading('value',text="Denomination");self.table.column('value',width=125,minwidth=105,stretch=True)
        self.table.grid(row=0,column=0,sticky='nsew');self.table.bind('<<TreeviewSelect>>',self.select_note)
        note_scroll=ttk.Scrollbar(note_list,orient='vertical',command=self.table.yview);note_scroll.grid(row=0,column=1,sticky='ns')
        horizontal=ttk.Scrollbar(note_list,orient='horizontal',command=self.table.xview);horizontal.grid(row=1,column=0,sticky='ew');self.table.configure(yscrollcommand=note_scroll.set,xscrollcommand=horizontal.set)
        canvas=tk.Canvas(right,bg='#eef3f5',highlightthickness=0);self.notes_canvas=canvas
        scrollbar=ttk.Scrollbar(right,orient='vertical',command=canvas.yview);scrollbar.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True);canvas.configure(yscrollcommand=scrollbar.set)
        content=ttk.Frame(canvas,padding=(0,0,12,12));self.notes_content=content;window=canvas.create_window((0,0),window=content,anchor='nw')
        content.bind('<Configure>',lambda event:canvas.configure(scrollregion=canvas.bbox('all')))
        def size_details(event):
            canvas.itemconfigure(window,width=event.width)
            self.note_details_label.configure(wraplength=max(150,event.width-self.remove_note_button.winfo_reqwidth()-20))
        canvas.bind('<Configure>',size_details)
        def wheel(event):
            widget=widget_under_pointer(self,event)
            if widget is not None and str(widget).startswith(str(content)):
                canvas.yview_scroll(-int(event.delta/120),'units');return 'break'
            if widget is not None and str(widget).startswith(str(self.frame_content)):
                if isinstance(widget,ttk.Combobox):return
                self.frame_canvas.yview_scroll(-int(event.delta/120),'units');return 'break'
            build_content=getattr(self,'build_content',None)
            if widget is not None and build_content is not None and str(widget).startswith(str(build_content)):
                if widget is self.log:return
                self.build_canvas.yview_scroll(-int(event.delta/120),'units');return 'break'
        self.bind_all('<MouseWheel>',wheel,add='+')
        detail_header=ttk.Frame(content);self.note_header=detail_header;detail_header.pack(fill='x',pady=(0,8))
        self.note_details=tk.StringVar();self.note_details_label=ttk.Label(detail_header,textvariable=self.note_details,style='Muted.TLabel',wraplength=600);self.note_details_label.pack(side='left',fill='x',expand=True)
        self.remove_note_button=ttk.Button(detail_header,text="Remove",command=self.remove_note);self.remove_note_button.pack(side='right',anchor='n',padx=(12,0),pady=(4,4))
        for key in('tape_donor','tape_color'):self.vars[key].trace_add('write',self.update_note_details)
        editor=ttk.Frame(content);self.notes_editor=editor;editor.pack(fill='both',expand=True);editor.columnconfigure(1,weight=1)
        settings=ttk.Frame(editor);self.banknote_settings=settings;settings.grid(row=0,column=0,columnspan=4,sticky='w')
        settings_inner=ttk.Frame(settings,padding=(0,4));settings_inner.pack(fill='both',expand=True)
        denomination=ttk.Frame(settings_inner);denomination.grid(row=0,column=0,sticky='n',padx=(0,16));denomination.rowconfigure((0,1),minsize=34)
        self.denomination_label=ttk.Label(denomination,text="Denomination",style='Muted.TLabel');self.denomination_label.grid(row=0,column=0,sticky='w')
        self.value_entry=ttk.Entry(denomination,textvariable=self.vars['value'],width=10);self.value_entry.grid(row=1,column=0,sticky='nsew',pady=(4,0))
        self.collectible_toggle=ttk.Checkbutton(denomination,text='Collectible',variable=self.collectible)
        self.collectible_toggle.grid(row=2,column=0,sticky='w',pady=(8,0))
        tk.Frame(settings_inner,bg='#dce5ea',width=1).grid(row=0,column=1,sticky='ns',padx=(0,16))
        ribbon=ttk.Frame(settings_inner);self.ribbon_controls=ribbon;ribbon.grid(row=0,column=2,sticky='nw');ribbon.rowconfigure((0,1),minsize=34)
        self.ribbon_label=ttk.Label(ribbon,text="Pack ribbon",style='Muted.TLabel');self.ribbon_label.grid(row=0,column=0,sticky='w',padx=(0,10))
        self.donor=ttk.Combobox(ribbon,textvariable=self.vars['tape_donor'],values=("Auto",'GBP.5','USD.10','USD.20','USD.50','USD.100'),state='readonly',width=14);self.donor.grid(row=0,column=1,sticky='w')
        self.ribbon_color_label=ttk.Label(ribbon,text='Color',style='Muted.TLabel');self.ribbon_color_label.grid(row=1,column=0,sticky='w',padx=(0,10),pady=(4,0))
        color=ttk.Frame(ribbon);color.grid(row=1,column=1,sticky='w',pady=(4,0));self.ribbon_color_controls=color
        self.ribbon_swatch=tk.Canvas(color,width=24,height=26,bg='#e3ebee',highlightthickness=1,highlightbackground='#cbd8df',cursor='hand2');self.ribbon_swatch.grid(row=0,column=0,padx=(0,6));self.ribbon_swatch_mark=self.ribbon_swatch.create_text(12,13,text='A',fill='#637b87');self.ribbon_swatch.bind('<Button-1>',lambda event:self.choose_color())
        hex_field=ttk.Frame(color);hex_field.grid(row=0,column=1,sticky='ns',padx=(0,6))
        self.ribbon_color_entry=ttk.Entry(hex_field,textvariable=self.vars['tape_color'],width=8);self.ribbon_color_entry.pack(fill='both',expand=True)
        self.ribbon_color_hint=ttk.Label(hex_field,text='Auto',style='CardMuted.TLabel');self.ribbon_color_hint.place(x=6,rely=.5,anchor='w')
        self.ribbon_color_hint.bind('<Button-1>',lambda event:self.ribbon_color_entry.focus_set());self.ribbon_color_entry.bind('<FocusIn>',lambda event:self.ribbon_color_hint.place_forget());self.ribbon_color_entry.bind('<FocusOut>',self.update_note_details)
        self.choose_ribbon_color_button=ttk.Button(color,text="Choose…",command=self.choose_color,style='Compact.TButton');self.choose_ribbon_color_button.grid(row=0,column=2,padx=(0,6))
        self.reset_ribbon_color_button=ttk.Button(color,text="Game color",command=lambda:self.vars['tape_color'].set(''),style='Compact.TButton');self.reset_ribbon_color_button.grid(row=0,column=3)
        ttk.Label(ribbon,text='Ribbon image (optional)',style='Muted.TLabel').grid(row=2,column=0,sticky='w',padx=(0,10),pady=(8,0))
        upload=ttk.Frame(ribbon);upload.grid(row=2,column=1,sticky='ew',pady=(8,0));upload.columnconfigure(0,weight=1)
        ttk.Entry(upload,textvariable=self.vars['ribbon_image'],width=18).grid(row=0,column=0,sticky='ew')
        ttk.Button(upload,text='Browse…',style='Compact.TButton',command=self.choose_ribbon_image).grid(row=0,column=1,padx=6)
        ttk.Button(upload,text='Clear',style='Compact.TButton',command=self.clear_ribbon_image).grid(row=0,column=2)
        ttk.Label(ribbon,text='341 × 114 px · 3:1 · Grayscale mask; game applies ribbon colors',style='Muted.TLabel',wraplength=340).grid(row=3,column=1,sticky='w',pady=4)
        self.ribbon_preview=tk.Label(ribbon,bg='#e0e9ed',text='No custom ribbon image',cursor='hand2');self.ribbon_preview.grid(row=4,column=1,sticky='w')
        self.ribbon_preview.bind('<Button-1>',lambda event:self.open_ribbon_image())
        ttk.Label(ribbon,text='Scanner band color',style='Muted.TLabel').grid(row=5,column=0,sticky='w',pady=(8,0))
        scanner_colors.field(ribbon,self.vars['scanner_band'],'Scanner band color').grid(row=5,column=1,sticky='w',pady=(8,0))
        ttk.Label(ribbon,text='Scanner background color',style='Muted.TLabel').grid(row=6,column=0,sticky='w',pady=(4,0))
        scanner_colors.field(ribbon,self.vars['scanner_background'],'Scanner background color').grid(row=6,column=1,sticky='w',pady=(4,0))
        self.scanner_default_hint=tk.StringVar()
        ttk.Label(ribbon,textvariable=self.scanner_default_hint,style='Muted.TLabel',wraplength=340).grid(row=7,column=1,sticky='w',pady=(4,0))
        self.vars['ribbon_image'].trace_add('write',self.update_ribbon_preview)
        artwork=ttk.Frame(editor);artwork.grid(row=1,column=0,columnspan=4,sticky='ew',pady=(8,4));artwork.columnconfigure((0,1),weight=1,uniform='artwork')
        self.artwork_cards={};self.artwork_entries={};self.note_previews={}
        for key,title,row,column,box in ARTWORK_SIDES:
            card=ttk.LabelFrame(artwork,text=title,padding=8);card.grid(row=row,column=column,sticky='nsew',padx=(0,12)if column==0 else(0,0),pady=(0,8));card.columnconfigure(0,weight=1);self.artwork_cards[key]=card
            entry=ttk.Entry(card,textvariable=self.vars[key],width=18);entry.grid(row=0,column=0,sticky='ew');self.artwork_entries[key]=entry
            ttk.Button(card,text="Browse…",command=lambda k=key:self.choose_image(k)).grid(row=0,column=1,padx=(6,0))
            ttk.Label(card,text='1008 × 430 px · 2.34:1',style='Muted.TLabel').grid(row=1,column=0,columnspan=2,sticky='w',pady=4)
            label=tk.Label(card,bg='#e0e9ed',text='Choose an image',height=6);label.grid(row=2,column=0,columnspan=2,sticky='ew');self.note_previews[key]=label
            label.bind('<Button-1>',lambda event,k=key:self.open_artwork(k,'editor'))
            if key in self.is_vertical:
                ttk.Checkbutton(card,text='Vertical artwork',variable=self.is_vertical[key]).grid(row=3,column=0,columnspan=2,sticky='w',pady=(4,0))
        self.front_preview=self.note_previews['front'];self.back_preview=self.note_previews['back']
        self._preview_job=None
        for key in('front','back','uv_front','uv_back','atlas','uv_atlas'):self.vars[key].trace_add('write',self.queue_preview)
        self.no_uv.trace_add('write',self.queue_preview)
        ttk.Checkbutton(editor,text="This banknote has no UV artwork",variable=self.no_uv).grid(row=5,column=0,columnspan=4,sticky='w',pady=5)
        ttk.Button(editor,text="Apply banknote",command=self.apply_note,style='Accent.TButton').grid(row=8,column=1,sticky='w',pady=10)
        ttk.Button(editor,text="Import prepared 1024×1024 atlases…",command=self.import_atlases).grid(row=10,column=0,columnspan=3,sticky='w')
        ttk.Label(editor,text='1024 × 1024 px · 1:1',style='Muted.TLabel').grid(row=10,column=3,sticky='w',padx=8)

    def _build_layout(self):
        root=self.build_tab;root.rowconfigure(0,weight=1);root.columnconfigure(0,weight=1)
        self.build_canvas=tk.Canvas(root,bg='#eef3f5',highlightthickness=0)
        self.build_canvas.grid(row=0,column=0,sticky='nsew')
        scroll=ttk.Scrollbar(root,orient='vertical',command=self.build_canvas.yview);scroll.grid(row=0,column=1,sticky='ns')
        self.build_canvas.configure(yscrollcommand=scroll.set)
        f=ttk.Frame(self.build_canvas,padding=(0,0,12,12));self.build_content=f
        window=self.build_canvas.create_window((0,0),window=f,anchor='nw')
        f.bind('<Configure>',lambda event:self.build_canvas.configure(scrollregion=self.build_canvas.bbox('all')))
        self.build_canvas.bind('<Configure>',lambda event:self.build_canvas.itemconfigure(window,width=event.width))
        f.columnconfigure(0,weight=1);f.columnconfigure(1,weight=1)
        ttk.Label(f,text="Build your mod",style='Heading.TLabel').grid(row=0,column=0,columnspan=2,sticky='w',pady=(0,14))
        form=ttk.Frame(f,padding=(0,0,18,0));form.grid(row=1,column=0,sticky='new');form.columnconfigure(0,weight=1)
        ttk.Label(form,text="Output folder").grid(row=0,column=0,columnspan=2,sticky='w',pady=(0,5))
        ttk.Entry(form,textvariable=self.output).grid(row=1,column=0,sticky='ew')
        ttk.Button(form,text="Choose…",command=self.choose_output).grid(row=1,column=1,padx=(8,0))
        ttk.Label(form,text="Package name").grid(row=2,column=0,columnspan=2,sticky='w',pady=(12,5))
        ttk.Entry(form,textvariable=self.release).grid(row=3,column=0,columnspan=2,sticky='ew')
        description=ttk.Label(form,text="Builds Core and the open Project Pack in the selected format.",style='Muted.TLabel',wraplength=400)
        description.grid(row=4,column=0,columnspan=2,sticky='w',pady=12)
        formats=ttk.Frame(form);formats.grid(row=5,column=0,columnspan=2,sticky='w',pady=(0,8))
        ttk.Label(formats,text='Output format').pack(side='left',padx=(0,8))
        ttk.Combobox(formats,textvariable=self.build_format,values=('ZIP','Folder','Both'),state='readonly',width=12).pack(side='left')
        buttons=ttk.Frame(form);buttons.grid(row=6,column=0,columnspan=2,sticky='w',pady=(0,8))
        ttk.Button(buttons,text="Validate data",command=self.check).pack(side='left')
        self.build_button=ttk.Button(buttons,text="Build",command=self.build_zip,style='Accent.TButton');self.build_button.pack(side='left',padx=10)
        self.reserve_card=ttk.LabelFrame(f,text='Pile rendering',padding=14);self.reserve_card.grid(row=1,column=1,sticky='new')
        self.reserve_title=tk.StringVar();self.reserve_reference=tk.StringVar()
        title=ttk.Label(self.reserve_card,textvariable=self.reserve_title,font=('Segoe UI Semibold',11),wraplength=400);title.pack(anchor='w',fill='x')
        reference=ttk.Label(self.reserve_card,textvariable=self.reserve_reference,wraplength=400);reference.pack(anchor='w',fill='x',pady=(7,8))
        guide=ttk.Label(self.reserve_card,text='Historical renderer-per-design test: 8 slots → 113 FPS · 16 → 96 · 64 → 50.\n16 piles × 30,000 bills, 8 active denominations.\nNot a prediction for the current two-renderer library; actual FPS varies.',style='Muted.TLabel',wraplength=400);guide.pack(anchor='w',fill='x')
        ttk.Button(self.reserve_card,text='Benchmark details',command=self.show_pile_benchmark,style='Compact.TButton').pack(anchor='w',pady=(10,0))
        def resize_budget(event):
            for label in(title,reference,guide):label.configure(wraplength=max(200,event.width-32))
        self.reserve_card.bind('<Configure>',resize_budget)
        form.bind('<Configure>',lambda event:description.configure(wraplength=max(200,event.width-18)))
        self.update_build_budget(0)
        self.progress=ttk.Progressbar(f,mode='indeterminate');self.progress.grid(row=2,column=0,columnspan=2,sticky='ew',pady=(16,12))
        self.log=tk.Text(f,height=7,wrap='word',font=('Segoe UI',10),bg='white',fg='#294452',borderwidth=0,padx=14,pady=12);self.log.grid(row=3,column=0,columnspan=2,sticky='nsew');f.rowconfigure(3,weight=1)
        ttk.Label(f,text="Checks cover data, images, tags and ZIP integrity. Check new artwork and balance in game.",style='Muted.TLabel',wraplength=750).grid(row=4,column=0,columnspan=2,sticky='w',pady=(10,0))

    def update_build_budget(self,slots):
        title,reference=pile_budget.preview(slots)
        self.reserve_title.set(title);self.reserve_reference.set(reference)

    def show_pile_benchmark(self):
        dialog=tk.Toplevel(self);dialog.title('Pile rendering benchmark');dialog.transient(self)
        body=ttk.Frame(dialog,padding=22);body.pack(fill='both',expand=True)
        ttk.Label(body,text='Renderer reserve: measured reference',style='Heading.TLabel').pack(anchor='w',pady=(0,12))
        ttk.Label(body,text=pile_budget.BENCHMARK_TABLE,wraplength=650).pack(anchor='w',pady=(0,12))
        ttk.Label(body,text=pile_budget.BENCHMARK_CONTEXT,wraplength=650,style='Muted.TLabel').pack(anchor='w')
        ttk.Label(body,text='The complete game palettes select templates once at startup: 4, 8, 12…128.\nOrdinary and collectible versions of the same denomination share a slot.\nAuthored artwork for existing game denominations also uses this reserve.\nBills and coins select independently. No per-pile palette scans are added.',wraplength=650).pack(anchor='w',pady=14)
        ttk.Button(body,text='Close',command=dialog.destroy).pack(anchor='e')

    def _composition_layout(self):
        f=self.composition_tab
        ttk.Label(f,text="Everything included in your package",style='Heading.TLabel').pack(anchor='w')
        ttk.Label(f,text="Click an Include checkbox to enable or exclude a currency or banknote.\nNative game currencies remain available; this list shows our mod contents.",style='Muted.TLabel',wraplength=780).pack(anchor='w',pady=(6,10))
        actions=ttk.Frame(f);actions.pack(fill='x',pady=(0,8))
        ttk.Button(actions,text="Include all",command=lambda:self.select_all(True)).pack(side='left')
        ttk.Button(actions,text="Exclude all",command=lambda:self.select_all(False)).pack(side='left',padx=8)
        ttk.Button(actions,text='Edit selected currency',command=lambda:self.guarded(self.edit_base_currency)).pack(side='left',padx=8)
        ttk.Button(actions,text='Reset currency edits',command=self.reset_base_currency).pack(side='left')
        self.composition_split=ttk.Panedwindow(f,orient='horizontal');self.composition_split.pack(fill='both',expand=True)
        self._composition_split_initialized=False
        def initial_split(event):
            if not self._composition_split_initialized and event.width>100:
                self._composition_split_initialized=True;self.composition_split.sashpos(0,round(event.width*.43))
        self.composition_split.bind('<Configure>',initial_split)
        rows=ttk.Frame(self.composition_split);self.composition_list_panel=rows;self.composition_split.add(rows,weight=4);rows.rowconfigure(0,weight=1);rows.columnconfigure(0,weight=1)
        self.composition=ttk.Treeview(rows,columns=('included','source','details'),show='tree headings',height=9,selectmode='browse')
        self.composition.heading('#0',text="Currency / denomination");self.composition.column('#0',width=170,minwidth=130)
        for key,title,width in(('included',"Include",65),('source',"Source",65),('details',"Details",130)):
            self.composition.heading(key,text=title);self.composition.column(key,width=width,minwidth=65 if key=='included'else 55,anchor='center'if key=='included'else'w')
        self.composition.grid(row=0,column=0,sticky='nsew')
        scroll=ttk.Scrollbar(rows,orient='vertical',command=self.composition.yview);scroll.grid(row=0,column=1,sticky='ns')
        horizontal=ttk.Scrollbar(rows,orient='horizontal',command=self.composition.xview);horizontal.grid(row=1,column=0,sticky='ew');self.composition.configure(yscrollcommand=scroll.set,xscrollcommand=horizontal.set)
        self.composition.bind('<Button-1>',self.composition_click);self.composition.bind('<space>',self.composition_space);self.composition.bind('<<TreeviewSelect>>',self.composition_preview)
        self.composition_info=tk.StringVar(value="Select a banknote to preview its artwork.")
        right=ttk.Frame(self.composition_split,padding=(10,0,0,0));self.composition_preview_panel=right;self.composition_split.add(right,weight=5)
        self.composition_information=ttk.Label(right,textvariable=self.composition_info,style='Muted.TLabel',wraplength=360);self.composition_information.pack(fill='x',pady=(0,6))
        ttk.Label(right,text='Click an image to open the zoom viewer.',style='Muted.TLabel').pack(anchor='w',pady=(0,5))
        self.composition_canvas=tk.Canvas(right,bg='#eef3f5',highlightthickness=0,width=360)
        scroll=ttk.Scrollbar(right,orient='vertical',command=self.composition_canvas.yview);scroll.pack(side='right',fill='y');self.composition_canvas.pack(side='left',fill='both',expand=True);self.composition_canvas.configure(yscrollcommand=scroll.set)
        previews=ttk.Frame(self.composition_canvas);previews.columnconfigure(0,weight=1);self.composition_artwork_content=previews
        self._composition_window=self.composition_canvas.create_window((0,0),window=previews,anchor='nw')
        previews.bind('<Configure>',lambda event:self.composition_canvas.configure(scrollregion=self.composition_canvas.bbox('all')))
        self.composition_canvas.bind('<Configure>',self.resize_composition_previews)
        def wheel(event):
            widget=widget_under_pointer(self,event)
            if widget is self.composition_canvas or(widget is not None and str(widget).startswith(str(previews))):
                self.composition_canvas.yview_scroll(-int(event.delta/120),'units');return 'break'
        self.bind_all('<MouseWheel>',wheel,add='+')
        self.composition_cards={};self.composition_previews={};self.composition_images={}
        for index,(key,title,row,column,box)in enumerate(ARTWORK_SIDES):
            card=ttk.LabelFrame(previews,text=title,padding=5);card.grid(row=index,column=0,sticky='ew',pady=(0,8));self.composition_cards[key]=card
            label=tk.Label(card,bg='#e0e9ed',text=title+' side',height=5);label.pack(fill='x');self.composition_previews[key]=label
            label.bind('<Button-1>',lambda event,k=key:self.open_artwork(k,'package'))
            if row:card.grid_remove()
        self.composition_front=self.composition_previews['front'];self.composition_back=self.composition_previews['back']

    def editing_enabled(self,enabled):
        for tab in(self.currency_tab,self.notes_tab,self.collection_frame_tab,self.coin_editor.tab):self.tabs.tab(tab,state='normal'if enabled else'disabled')

    def editing_currency(self):
        return self.base_edits[self.editing_base]if self.editing_base else self.currencies[self.current]if self.current is not None else None

    def base_packs(self):
        import base_edit
        return [base_edit.expanded(p,self.base_edits.get(p['id']))for p in self.base['packs']]if self.base else[]

    def new_package(self):
        core=core_template()
        self.pack_id=new_project_id()
        self.currencies=[];self.base_edits={};self.editing_base=None;self.current=None;self.note_index=None;self.frame_sets={}
        self.coin_editor.load(None)
        self.base_selection={};self.story_choices={};self.story_widgets={};self.loaded_base_path=None
        self.base_path.set(str(core));self.release.set('CurrencyFramework-Custom')
        self.refresh_list();self.table.delete(*self.table.get_children());self.clear_note();self.editing_enabled(False)
        self.load_base(silent=True);self.tabs.select(self.composition_tab);self.status.set('Empty package ready. Add your first currency; no previous mod ZIP is needed.')

    def edit_base_currency(self):
        self.store_currency();selection=self.composition.selection()
        if not selection:return
        source,index,_=self.composition_rows[selection[0]]
        if source=='new':self.show_currency(index);self.tabs.select(self.currency_tab);return
        original=self.base['packs'][index];id=original['id']
        if id not in self.base_edits:
            import base_edit
            cache=workspace()/'StudioBaseCache'/self.base['sha256']/id;cache.mkdir(parents=True,exist_ok=True)
            p={k:original[k]for k in('id','code','name','symbol','usd_rate','tag')};p['native']=original.get('native',False);p['notes']=[]
            with package_io.open_package(self.loaded_base_path)as z:
                import coin_assets
                p['coins']=coin_assets.import_sources(original,z,MOD,cache/'Coins')
                import coin_roll_artwork
                coin_roll_artwork.import_currency(p,original,z,MOD,cache/'Coins')
                if original.get('frames_disabled'):
                    p['collection_frame'] = {'mode': 'none'}
                else:
                    custom_frame_generation.import_artwork(p, z, MOD, cache)
                if original.get('icon'):
                    icon=cache/'CurrencyIcon.png';icon.write_bytes(z.read(MOD+'/CurrencyPacks/'+id+'/'+original['icon']));p['icon_image']=str(icon)
                for d in original['denominations']:
                    note={'value':d['value'],'collectible':d.get('collectible',False),'base_tag':d['tag'],'no_uv':False,'keep_native_uv':d.get('keep_native_uv',False)}
                    for key,image_key in(('atlas','texture'),('uv_atlas','uv')):
                        dest=cache/Path(d[image_key]).name;dest.write_bytes(z.read(MOD+'/CurrencyPacks/'+id+'/'+d[image_key]));note[key]=str(dest)
                        with Image.open(dest)as im:
                            for side,box in(('front',FRONT),('back',BACK)):
                                crop=cache/(banknotes.stem(d['value'],d.get('collectible',False))+'_'+key+'_'+side+'.png');im.crop(box).save(crop);note[('uv_'if key=='uv_atlas'else'')+side]=str(crop)
                    tape=d.get('tape',{})if d.get('collectible')else original.get('pack_tapes',{}).get(d['value'],{})
                    if d.get('custom_ribbon'):
                        with Image.open(io.BytesIO(z.read(MOD+'/CurrencyPacks/'+original['id']+'/'+d['texture'])))as im:
                            crop=cache/(banknotes.stem(d['value'],d.get('collectible',False))+'_ribbon.png');im.crop(RIBBON).save(crop);note['ribbon_image']=str(crop)
                    scanner_colors.copy(d,note)
                    note['tape_donor']=tape.get('tag','').split('Denomination.')[-1]
                    note['tape_color']=base_edit.ribbon_hex(tape['color'])if'color'in tape else'';p['notes'].append(note)
                if 'collection_frame' in p:
                    custom_frame_layout.import_layouts(p, z, MOD+'/CurrencyPacks/'+id+'/CollectionFrames')
            custom_frame_generation.migrate_currency(p, self.frame_sets)
            self.base_edits[id]=p
        self.current=None;self.editing_base=id;self.note_index=None;p=self.base_edits[id];self.editing_enabled(True)
        self.coin_editor.load(p)
        custom_frame_generation.restore(p, self.collection_frame_generation, self.frame_layout)
        for key in('id','code','name','symbol','icon_image','usd_rate','credits'):self.vars[key].set(str(p.get(key,'')))
        tag=currency_tag(p);root='Object.Property.Denomination.'+p['code']+'_'
        self.vars['series'].set(tag[len(root):]if tag.startswith(root)else'')
        for key in('id','code','series'):self.identity_entries[key].state(['disabled'])
        self.refresh_notes();self.show_note(0);self.tabs.select(self.currency_tab)
        self.update_native_controls()
        self.status.set('Editing base currency '+p['code']+'. Existing IDs and denominations are kept. Add a banknote for a new denomination.')

    def reset_base_currency(self):
        selection=self.composition.selection()
        if not selection:return
        source,index,_=self.composition_rows[selection[0]]
        if source!='base':return
        id=self.base['packs'][index]['id'];self.base_edits.pop(id,None);self.base_selection.pop(id,None)
        if self.editing_base==id:self.editing_base=None;self.note_index=None;self.editing_enabled(False);self.table.delete(*self.table.get_children());self.clear_note()
        self.refresh_composition();self.refresh_quests();self.status.set('Restored the original currency from the base ZIP.')

    def tab_changed(self,event=None):
        if self.tabs.select()==str(self.coin_editor.tab):
            p=self.editing_currency()
            if self.coin_editor.currency is not p:self.coin_editor.load(p)
        if self.tabs.select()==str(self.collection_frame_tab) and self.editing_currency() is not None:
            self.store_currency();self.frame_layout.refresh_sets();self.frame_layout.load(self.editing_currency())
        if self.tabs.select()==str(self.composition_tab):self.store_currency();self.refresh_composition()
        if self.tabs.select()==str(self.quests_tab):self.store_currency();self.refresh_quests()
        if self.tabs.select()==str(self.build_tab):self.store_currency();self.refresh_composition()

    def _quests_layout(self):
        outer=self.quests_tab
        panel=tk.Canvas(outer,bg='#eef3f5',highlightthickness=0)
        panel_scroll=ttk.Scrollbar(outer,orient='vertical',command=panel.yview)
        panel_scroll.pack(side='right',fill='y')
        panel.pack(side='left',fill='both',expand=True)
        panel.configure(yscrollcommand=panel_scroll.set)
        f=ttk.Frame(panel)
        panel_window=panel.create_window((0,0),window=f,anchor='nw')
        f.bind('<Configure>',lambda e:panel.configure(scrollregion=panel.bbox(panel_window)))
        panel.bind('<Configure>',lambda e:panel.itemconfigure(panel_window,width=e.width))

        def scroll_quests(event):
            widget=widget_under_pointer(self,event)
            if isinstance(widget,(ttk.Combobox,ttk.Spinbox,ttk.Treeview)):
                return
            if widget is panel or (widget is not None and str(widget).startswith(str(f)+'.')):
                panel.yview_scroll(-int(event.delta/120),'units')
                return 'break'

        self.bind_all('<MouseWheel>',scroll_quests,add='+')
        ttk.Label(f,text='Story quests for your currencies',style='Heading.TLabel').pack(anchor='w')
        ttk.Label(f,text='Enable a finite story chain for each currency and choose its length (1–100).\nChapters unlock in order, with one available chapter per currency. Progress uses the game save.',style='Muted.TLabel',wraplength=830).pack(anchor='w',pady=(6,14))
        canvas=tk.Canvas(f,height=148,bg='#eef3f5',highlightthickness=0);canvas.pack(fill='x')
        scroll=ttk.Scrollbar(f,orient='vertical',command=canvas.yview);scroll.place(in_=canvas,relx=1,rely=0,relheight=1,anchor='ne');canvas.configure(yscrollcommand=scroll.set)
        self.quest_rows=ttk.Frame(canvas);window=canvas.create_window((0,0),window=self.quest_rows,anchor='nw')
        self.quest_rows.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>',lambda e:canvas.itemconfigure(window,width=e.width-20))
        toolbar=ttk.Frame(f);toolbar.pack(fill='x',pady=(12,6))
        ttk.Label(toolbar,text='Generated chapters',style='Heading.TLabel').pack(side='left')
        ttk.Button(toolbar,text='Randomize all chapters',command=lambda:self.guarded(lambda:self.randomize_quests(True))).pack(side='right')
        ttk.Button(toolbar,text='Randomize selected',command=lambda:self.guarded(self.randomize_quests)).pack(side='right',padx=8)
        preview_frame=ttk.Frame(f);preview_frame.pack(fill='both',expand=True)
        self.quest_preview=ttk.Treeview(preview_frame,columns=('currency','task','amount','level','reward','container','delivery','chapter'),show='headings',height=4,selectmode='browse')
        for key,label,width in(('currency','Chapter / title',170),('task','Quest type',120),('amount','Required amount',110),('level','Min. level',110),('reward','Rewards',120),('container','Incoming → return',220),('delivery','Shipment generation',190),('chapter','Chain #',80)):
            self.quest_preview.heading(key,text=label);self.quest_preview.column(key,width=width,minwidth=width if key in('level','chapter')else 65,stretch=key!='chapter',anchor='center'if key=='chapter'else'w')
        self.quest_preview.pack(side='left',fill='both',expand=True)
        bar=ttk.Scrollbar(preview_frame,orient='vertical',command=self.quest_preview.yview);bar.pack(side='right',fill='y');self.quest_preview.configure(yscrollcommand=bar.set)
        horizontal=ttk.Scrollbar(f,orient='horizontal',command=self.quest_preview.xview);horizontal.pack(fill='x');self.quest_preview.configure(xscrollcommand=horizontal.set)
        self.quest_chapters={};self.quest_preview.bind('<<TreeviewSelect>>',self.select_quest_chapter)
        editor=ttk.LabelFrame(f,text='Selected chapter',padding=8);editor.pack(fill='x',pady=(10,0))
        self.quest_fields={key:tk.StringVar()for key in('kind','level','container','delivery_container','marked_percent','fake_percent','plastic_block')};self.quest_controls={}
        percentages=('Automatic',)+tuple(str(n)for n in range(16))+('20','25','50','75','100','150','200')
        definitions=(('kind','Quest type',('Random quest type',)+tuple(story_data.TASK_LABELS.values())),('level','Minimum reputation level',('Automatic',)+tuple(str(n)for n in range(101))),('container','Required return container',('Random container',)+tuple(v[0]for v in story_data.CONTAINERS.values())),('plastic_block','Additional packaging',('No extra requirement','Plastic-wrapped blocks')),('marked_percent','Extra marked bills (%)',percentages),('fake_percent','Extra counterfeit bills (%)',percentages),('delivery_container','Incoming delivery container',('Random container',)+tuple(v[0]for v in story_data.CONTAINERS.values())))
        for n,(key,label,values)in enumerate(definitions):
            row,col=divmod(n,3);row*=2
            editor.columnconfigure(col,weight=1);ttk.Label(editor,text=label).grid(row=row,column=col,sticky='w',padx=4,pady=(4,0))
            width=23
            control=ttk.Combobox(editor,textvariable=self.quest_fields[key],values=values,state='disabled',width=width)
            control.grid(row=row+1,column=col,sticky='ew',padx=4,pady=(4,2));control.bind('<<ComboboxSelected>>',lambda e:self.guarded(self.apply_quest_chapter));self.quest_controls[key]=control
        self.quest_trash=tk.BooleanVar(value=False)
        self.quest_trash_control=ttk.Checkbutton(editor,text='Include trash to remove',variable=self.quest_trash,command=lambda:self.guarded(self.apply_quest_chapter));self.quest_trash_control.grid(row=6,column=0,columnspan=3,sticky='w',padx=4,pady=(6,0))
        self.quest_title=tk.StringVar()
        ttk.Label(editor,text='Quest title').grid(row=8,column=0,sticky='w',padx=4,pady=(6,0))
        self.quest_title_entry=ttk.Entry(editor,textvariable=self.quest_title,state='disabled')
        self.quest_title_entry.grid(row=9,column=0,columnspan=2,sticky='ew',padx=4,pady=4)
        self.quest_title_entry.bind('<Return>',lambda e:self.guarded(self.apply_quest_title))
        self.quest_title_apply=ttk.Button(editor,text='Apply title',state='disabled',
                                          command=lambda:self.guarded(self.apply_quest_title))
        self.quest_title_apply.grid(row=9,column=2,sticky='w',padx=4)
        self.quest_chat_button=ttk.Button(editor,text='Add phone chat…',state='disabled',
                                          command=lambda:self.guarded(self.edit_quest_chat))
        self.quest_chat_button.grid(row=8,column=2,sticky='e',padx=4,pady=(6,0))
        from quest_requirements import RequirementsTable
        self.quest_requirements=RequirementsTable(editor,self.save_quest_requirements)
        self.quest_requirements.grid(row=10,column=0,columnspan=3,sticky='ew',padx=4,pady=(6,2))
        rewards=ttk.Frame(editor)
        rewards.grid(row=11,column=0,columnspan=3,sticky='w',padx=4,pady=(6,0))
        self.quest_reward_values={}
        self.quest_reward_entries=[]
        validate=self.register(lambda value:not value or (value.isascii() and value.isdecimal()))
        for column,(key,label) in enumerate((('crypto','Crypto reward'),('reputation','Reputation reward'))):
            variable=tk.StringVar()
            self.quest_reward_values[key]=variable
            ttk.Label(rewards,text=label).grid(row=0,column=column,sticky='w')
            entry=ttk.Entry(rewards,width=14,textvariable=variable,state='disabled',
                            validate='key',validatecommand=(validate,'%P'))
            entry.grid(row=1,column=column,sticky='w',padx=(0,8))
            entry.bind('<Return>',lambda e:self.guarded(self.apply_quest_rewards))
            self.quest_reward_entries.append(entry)
        self.quest_reward_button=ttk.Button(rewards,text='Apply rewards',state='disabled',
                                            command=lambda:self.guarded(self.apply_quest_rewards))
        self.quest_reward_button.grid(row=1,column=2,sticky='w')
        ttk.Label(rewards,text='Blank uses generated reward',style='Muted.TLabel').grid(row=1,column=3,sticky='w',padx=8)
        self.quest_range_status=tk.StringVar()
        ttk.Label(editor,textvariable=self.quest_range_status,style='Muted.TLabel',wraplength=780).grid(row=7,column=0,columnspan=3,sticky='w',padx=4,pady=(4,0))
        self.quest_status=tk.StringVar(value='Choose a base ZIP to configure story quests.')
        ttk.Label(f,textvariable=self.quest_status,style='Muted.TLabel',wraplength=830).pack(anchor='w',pady=(12,6))
        ttk.Label(f,text='Story identity and progress stay authored. The game generates delivery contents at runtime: banknotes, packs, contamination and optional trash. Incoming and required return containers are independent. Genuine money covers the goal plus 5–15%; special bills are extra. Coin quests request 200–2,000 currency units; deliveries use the game generator. Currencies with coins add a small coin filler to bill shipments. Preview quantities are estimates.',style='Muted.TLabel',wraplength=830).pack(anchor='w')

    def select_quest_chapter(self,event=None):
        selection=self.quest_preview.selection();item=self.quest_chapters.get(selection[0])if selection else None
        for control in self.quest_controls.values():control.configure(state='readonly'if item else'disabled')
        self.quest_trash_control.configure(state='normal'if item else'disabled')
        for control in (self.quest_title_entry,self.quest_title_apply,self.quest_chat_button):
            control.configure(state='normal'if item else'disabled')
        for control in (*self.quest_reward_entries,self.quest_reward_button):
            control.configure(state='normal'if item else'disabled')
        for variable in self.quest_reward_values.values():
            variable.set('')
        if not item:
            self.quest_requirements.load(None,None,{})
            for var in self.quest_fields.values():var.set('')
            self.quest_title.set('')
            self.quest_range_status.set('')
            return
        pack,chapter=item;choice=self.story_choices.get(pack['id'],{});index=chapter['chapter']-1
        coin_only=chapter['kind']=='coins'
        for key in('plastic_block','marked_percent','fake_percent'):
            self.quest_controls[key].configure(state='disabled'if coin_only else'readonly')
        overrides=choice.get('chapters',[]);override=overrides[index]if index<len(overrides)else{}
        self.quest_title.set(chapter['title'])
        for key,variable in self.quest_reward_values.items():
            variable.set(str(override[key])if key in override else'')
        self.quest_chat_button.configure(text='Edit phone chat…'if 'phone_chat'in override else'Add phone chat…')
        requirements=override.get('requirements')
        self.quest_requirements.load(pack,chapter,override)
        self.quest_fields['kind'].set(story_data.TASK_LABELS[override['kind']]if 'kind'in override else'Random quest type');self.quest_fields['level'].set(str(chapter['reputation_level'])if 'reputation_level'in override else'Automatic')
        level_hint='Entry level '+str(chapter['reputation_level'])if chapter['chapter']==1 else('Manual level '+str(chapter['reputation_level'])if chapter.get('reputation_level_required',True)else'Unlocks after the previous quest; no extra level requirement')
        self.quest_range_status.set('Automatic amount range: '+format(chapter['amount_min'],',')+'–'+format(chapter['amount_max'],',')+'. '+level_hint+'. Manual amounts override this range.')
        if coin_only:self.quest_range_status.set('Coin collection: 200–2,000 currency units in coins, plus 5–15% genuine value. '+level_hint+'. Choose any included coin or a specific coin denomination; the game selects the shipment mix.')
        if requirements:
            self.quest_range_status.set('Required: '+', '.join(f"{row['amount']:,} in {row['denomination']:,}s" for row in requirements)+'. '+level_hint+'.')
        container=override.get('container','random');self.quest_fields['container'].set('Random container'if container=='random'else story_data.CONTAINERS[container][0])
        delivery=override.get('delivery_container','random');self.quest_fields['delivery_container'].set('Random container'if delivery=='random'else story_data.CONTAINERS[delivery][0]);self.quest_trash.set(override.get('trash',False))
        for key in('marked_percent','fake_percent'):self.quest_fields[key].set(str(override[key])if key in override else'Automatic')
        self.quest_fields['plastic_block'].set('Plastic-wrapped blocks'if override.get('plastic_block')else'No extra requirement')

    def save_quest_requirements(self,fields):
        selection=self.quest_preview.selection()
        if not selection or selection[0]not in self.quest_chapters:return
        pack,chapter=self.quest_chapters[selection[0]]
        choice=copy.deepcopy(self.story_choices[pack['id']])
        index=chapter['chapter']-1;rows=choice.setdefault('chapters',[])
        while len(rows)<=index:rows.append({})
        row=rows[index]
        for key in ('requirements','amount','denomination'):row.pop(key,None)
        row.update(fields)
        updated=story_data.settings(choice)
        story_data.plan(pack,updated)
        self.story_choices[pack['id']]=updated
        self.update_quest_preview()

    def edit_quest_chat(self):
        selection=self.quest_preview.selection()
        if not selection or selection[0]not in self.quest_chapters:return
        pack,chapter=self.quest_chapters[selection[0]]
        choice=copy.deepcopy(self.story_choices[pack['id']])
        index=chapter['chapter']-1;rows=choice.setdefault('chapters',[])
        while len(rows)<=index:rows.append({})
        row=rows[index]
        def save(chat):
            if chat is None:row.pop('phone_chat',None)
            else:row['phone_chat']=chat
            self.story_choices[pack['id']]=story_data.settings(choice)
            self.update_quest_preview()
        story_data.quest_chat.edit(self,row.get('phone_chat',{}),save)

    def apply_quest_rewards(self):
        selection=self.quest_preview.selection()
        if not selection or selection[0]not in self.quest_chapters:return
        pack,chapter=self.quest_chapters[selection[0]]
        choice=copy.deepcopy(self.story_choices[pack['id']])
        index=chapter['chapter']-1;rows=choice.setdefault('chapters',[])
        while len(rows)<=index:rows.append({})
        for key,variable in self.quest_reward_values.items():
            value=variable.get()
            if value:rows[index][key]=int(value)
            else:rows[index].pop(key,None)
        self.story_choices[pack['id']]=story_data.settings(choice)
        self.update_quest_preview()

    def apply_quest_title(self):
        selected=self.quest_preview.selection()
        if not selected or selected[0]not in self.quest_chapters:return
        pack,chapter=self.quest_chapters[selected[0]]
        choice=copy.deepcopy(self.story_choices[pack['id']])
        index=chapter['chapter']-1;rows=choice.setdefault('chapters',[])
        while len(rows)<=index:rows.append({})
        rows[index]['title']=self.quest_title.get()
        self.story_choices[pack['id']]=story_data.settings(choice)
        self.update_quest_preview()

    def apply_quest_chapter(self):
        selection=self.quest_preview.selection()
        if not selection or selection[0]not in self.quest_chapters:return
        pack,chapter=self.quest_chapters[selection[0]];self.store_quests();choice=copy.deepcopy(self.story_choices[pack['id']])
        index=chapter['chapter']-1;overrides=choice.setdefault('chapters',[])
        while len(overrides)<=index:overrides.append({})
        row=overrides[index]
        kind=self.quest_fields['kind'].get()
        if kind=='Random quest type':row.pop('kind',None)
        else:row['kind']=next(k for k,v in story_data.TASK_LABELS.items()if v==kind)
        if row.get('kind',chapter['kind'])=='coins' and 'amount'in row and row['amount']not in story_data.COIN_AMOUNTS:row.pop('amount')
        if (row.get('kind')=='coins')!=(chapter['kind']=='coins'):row.pop('denomination',None)
        if self.quest_fields['level'].get()=='Automatic':row.pop('reputation_level',None)
        else:row['reputation_level']=int(self.quest_fields['level'].get())
        container=self.quest_fields['container'].get();row['container']='random'if container=='Random container'else next(k for k,v in story_data.CONTAINERS.items()if v[0]==container)
        delivery=self.quest_fields['delivery_container'].get();row['delivery_container']='random'if delivery=='Random container'else next(k for k,v in story_data.CONTAINERS.items()if v[0]==delivery);row['trash']=self.quest_trash.get()
        row['plastic_block']=self.quest_fields['plastic_block'].get()=='Plastic-wrapped blocks'
        if row.get('kind')=='coins':row['plastic_block']=False
        for key in('marked_percent','fake_percent'):
            if self.quest_fields[key].get()=='Automatic':row.pop(key,None)
            else:row[key]=int(self.quest_fields[key].get())
        choice=story_data.settings(choice)
        story_data.plan(pack,choice) # Reject impossible amounts before storing changes.
        self.story_choices[pack['id']]=choice;self.update_quest_preview()

    def randomize_quests(self,all_chapters=False):
        import secrets
        self.store_quests()
        if all_chapters:
            for choice in self.story_choices.values():
                levels=[{k:v for k,v in row.items()if k in ('reputation_level','title','phone_chat','requirements','crypto','reputation')}for row in choice.get('chapters',[])]
                choice['seed']=secrets.randbelow(2147483648)
                if any(levels):choice['chapters']=levels
                else:choice.pop('chapters',None)
        else:
            selected=self.quest_preview.selection()
            if not selected or selected[0]not in self.quest_chapters:return
            pack,chapter=self.quest_chapters[selected[0]];choice=self.story_choices[pack['id']];rows=choice.setdefault('chapters',[])
            while len(rows)<chapter['chapter']:rows.append({})
            row=rows[chapter['chapter']-1]
            rows[chapter['chapter']-1]={'seed':secrets.randbelow(2147483648),**{k:v for k,v in row.items()if k in ('reputation_level','title','phone_chat','requirements','crypto','reputation')}}
        self.update_quest_preview()

    def store_quests(self):
        known={p.get('id','')for p in(self.base['packs']if self.base else[])+self.currencies}
        self.story_choices={k:v for k,v in self.story_choices.items()if k in known}
        for id,(enabled,count)in self.story_widgets.items():
            if id not in known:continue
            try:n=int(count.get())
            except ValueError:n=0
            choice=copy.deepcopy(self.story_choices.get(id,{}));choice.update(enabled=enabled.get(),count=n);self.story_choices[id]=choice

    def refresh_quests(self):
        self.store_quests();self.story_widgets={}
        for child in self.quest_rows.winfo_children():child.destroy()
        packs=(self.base['packs']if self.base else[])+self.currencies
        known={p.get('id','')for p in packs};self.story_choices={k:v for k,v in self.story_choices.items()if k in known}
        for i,p in enumerate(packs):
            choice=self.story_choices.get(p['id'],p.get('story_quests',{'enabled':False,'count':3}))
            self.story_choices.setdefault(p['id'],copy.deepcopy(choice))
            enabled=tk.BooleanVar(value=choice.get('enabled',False));count=tk.StringVar(value=str(choice.get('count',3)))
            self.story_widgets[p['id']]=(enabled,count)
            toggle=ttk.Checkbutton(self.quest_rows,text=currency_label(p)+' · '+p.get('name',''),variable=enabled)
            toggle.grid(row=i*2,column=0,columnspan=2,sticky='w',padx=(0,12),pady=(8,0))
            client=choice.get('client')
            button=ttk.Button(self.quest_rows,text='Edit Darknet client…' if client else 'Add Darknet client…',
                              command=lambda id=p['id']:self.edit_darknet_client(id))
            button.grid(row=i*2+1,column=0,sticky='w',pady=(4,8))
            if client:
                ttk.Label(self.quest_rows,text=client['name'],wraplength=200).grid(row=i*2+1,column=1,columnspan=2,sticky='w',padx=8)
            random_client=tk.BooleanVar(value=bool(client and choice.get('random_client')))
            def select_random_client(id=p['id'],var=random_client):
                self.story_choices[id]['random_client']=var.get()
            random_button=ttk.Checkbutton(self.quest_rows,text='Use for random quests',
                                          variable=random_client,command=select_random_client)
            random_button.grid(row=i*2+1,column=3,sticky='w',padx=8)
            if not client:random_button.state(['disabled'])
            toggle.configure(command=self.update_quest_preview)
            ttk.Label(self.quest_rows,text='Story quests').grid(row=i*2,column=2,padx=(0,8),pady=(8,0))
            ttk.Spinbox(self.quest_rows,from_=1,to=story_data.MAX_STORY_QUESTS,textvariable=count,width=6,command=self.update_quest_preview).grid(row=i*2,column=3,sticky='w',pady=(8,0))
            count.trace_add('write',lambda *args:self.update_quest_preview())
        self.update_quest_preview()

    def edit_darknet_client(self,id):
        self.store_quests()
        choice=self.story_choices[id]
        def save(client):
            if client is None:
                choice.pop('client',None)
                choice.pop('random_client',None)
            else:choice['client']=client
            self.refresh_quests()
        story_data.darknet_clients.edit(self,choice.get('client'),save)

    def update_quest_preview(self):
        selection=self.quest_preview.selection();focus=selection[0]if selection else None
        self.store_quests();self.quest_preview.delete(*self.quest_preview.get_children());self.quest_chapters={}
        try:
            model={'schema_version':1,'currencies':self.currencies,'base_selection':self.base_selection,'base_edits':self.base_edits}
            packs=selected_base(model,self.base)if self.base else[]
            packs+=selected_new(model);total=0
            for p in packs:
                chapters=story_data.plan(p,self.story_choices.get(p['id']))
                for chapter in chapters:
                    iid='quest:'+p['id']+':'+str(chapter['chapter']);self.quest_chapters[iid]=(p,chapter)
                    level=chapter['reputation_level']if chapter.get('reputation_level_required',True)else'After previous'
                    amount=chapter['value']+chapter.get('sub_value',0)/100
                    amount_label=(format(amount,',.2f')+' '+p['code']+' in coins')if chapter['kind']=='coins'else format(chapter['value'],',')+' '+p['code']
                    shipment='Coins + 5–15% genuine'if chapter['kind']=='coins'else'Game generated + 5–15% genuine'+(' · '+str(chapter['coin_filler'])+' coins'if chapter.get('coin_filler')else'')
                    self.quest_preview.insert('','end',iid=iid,values=(chapter['title'],story_data.TASK_LABELS[chapter['kind']],amount_label,level,str(chapter['crypto'])+' crypto · '+str(chapter['reputation'])+' rep',chapter['delivery_container_label']+' → '+chapter['container_label'],shipment,str(chapter['chapter'])+' / '+str(len(chapters))))
                    total+=1
            supported=self.base and self.base.get('story_support',False)
            self.quest_status.set(str(total)+' story quests in this ZIP. Only included currencies, banknotes and coins are used.'if supported else'Story quests require a 0.3.0+ base. Earlier bases can still build currencies with story quests disabled.')
        except Exception as e:self.quest_status.set(str(e))
        if focus in self.quest_chapters:self.quest_preview.selection_set(focus)
        self.select_quest_chapter()

    def base_choice(self,p):
        return self.base_selection.get(p['id'],{'enabled':True,'denominations':[banknotes.key(d)for d in p['denominations']]})

    def composition_coins(self,p,source):
        edit=self.base_edits.get(p['id'],{})if source=='base'else p
        return edit.get('coins',p.get('coins',[]))

    def refresh_composition(self):
        selected=self.composition.selection();focus=selected[0]if selected else None
        self.composition.delete(*self.composition.get_children());self.composition_rows={}
        for source,packs in(('base',self.base_packs()),('new',self.currencies)):
            for i,p in enumerate(packs):
                notes=p['denominations']if source=='base'else p['notes'];choice=self.base_choice(p)if source=='base'else p
                flags=[choice.get('enabled',True)and(banknotes.key(d)in choice.get('denominations',[banknotes.key(n)for n in notes])if source=='base'else d.get('enabled',True))for d in notes]
                coins=self.composition_coins(p,source)
                coin_flags=[choice.get('enabled',True)and c.get('enabled',True)and(source!='base'or coin_data.key(c)in choice.get('coins',[coin_data.key(n)for n in coins]))for c in coins]
                count=sum(flags);coin_count=sum(coin_flags);total=len(notes)+len(coins);chosen=count+coin_count
                mark=('☑'if chosen==total else'◩')if chosen else'☐'
                root=source+':'+str(i);self.composition_rows[root]=(source,i,None)
                self.composition.insert('','end',iid=root,text=currency_label(p)+' · '+p.get('name',''),open=True,values=(mark,"From base"if source=='base'else"New",str(count)+' / '+str(len(notes))+" notes"+(' · '+str(coin_count)+' / '+str(len(coins))+' coins'if coins else'')))
                for j,d in enumerate(notes):
                    row=root+':'+str(j);self.composition_rows[row]=(source,i,j)
                    details=("Prepared artwork and UV"if source=='base'else"Images: "+("selected"if d.get('atlas')or(d.get('front')and d.get('back'))else"not selected"))+(' · Collectible'if d.get('collectible')else'')
                    self.composition.insert(root,'end',iid=row,text=str(d.get('value','?'))+' '+p.get('symbol',p.get('code','')),values=('☑'if flags[j]else'☐',"From base"if source=='base'else"New",details))
                for j,c in enumerate(coins):
                    row=root+':coin:'+str(j);self.composition_rows[row]=(source,i,('coin',j))
                    details='Coin · '+c.get('shape','')+(' · Relief'if c.get('normal')or c.get('relief',{}).get('mode','flat')!='flat'else'')
                    self.composition.insert(root,'end',iid=row,text='Coin · '+coin_data.amount(c)+' '+p.get('symbol',p.get('code','')),values=('☑'if coin_flags[j]else'☐',"From base"if source=='base'else"New",details))
        if focus in self.composition_rows:self.composition.selection_set(focus);self.composition_preview()
        else:
            self.composition_info.set('Select a banknote or coin to preview its artwork.');self.composition_photos=[]
            self.clear_composition_previews()
        if self.base:
            try:
                s=composition_summary({'currencies':self.currencies,'base_selection':self.base_selection,'base_edits':self.base_edits},self.base)
                self.counts.set('In ZIP: '+str(s['total_currencies'])+' currencies · '+str(s['slots'])+'/'+str(pile_capacity(self.base))+' banknote slots · '+str(s['coins'])+'/'+str(coin_data.MAX_COINS)+' coins  |  Base '+self.base['version'])
                self.update_build_budget(s['slots'])
            except Exception as e:self.counts.set(str(e))

    def select_all(self,enabled):
        self.store_currency()
        for p in self.base_packs():
            coins=self.composition_coins(p,'base');self.base_selection[p['id']]={'enabled':enabled,'denominations':[banknotes.key(d)for d in p['denominations']],'coins':[coin_data.key(c)for c in coins]}
            for c in self.base_edits.get(p['id'],{}).get('coins',[]):c['enabled']=enabled
        for p in self.currencies:
            p['enabled']=enabled
            for n in p['notes']:n['enabled']=enabled
            for c in p.get('coins',[]):c['enabled']=enabled
        self.refresh_composition()

    def composition_click(self,event):
        row=self.composition.identify_row(event.y)
        if row and self.composition.identify_column(event.x)=='#1':
            self.composition.selection_set(row);self.toggle_composition(row);return 'break'

    def composition_space(self,event):
        selected=self.composition.selection()
        if selected:self.toggle_composition(selected[0])
        return 'break'

    def toggle_composition(self,row):
        self.store_currency();source,i,j=self.composition_rows[row]
        is_coin=isinstance(j,tuple);index=j[1]if is_coin else j
        if source=='base':
            p=self.base_packs()[i];choice=copy.deepcopy(self.base_choice(p));tags=[banknotes.key(d)for d in p['denominations']];coins=self.composition_coins(p,'base');coin_tags=[coin_data.key(c)for c in coins];included=choice.get('denominations',tags);coin_included=choice.get('coins',coin_tags)
            if j is None:
                choice={'enabled':not(choice.get('enabled',True)and(bool(included)or bool(coin_included))),'denominations':tags,'coins':coin_tags}
                for c in self.base_edits.get(p['id'],{}).get('coins',[]):c['enabled']=True
            else:
                chosen=set(coin_included if is_coin else included)if choice.get('enabled',True)else set();tag=(coin_tags if is_coin else tags)[index]
                if is_coin and not coins[index].get('enabled',True):chosen.discard(tag)
                if tag in chosen:chosen.remove(tag)
                else:chosen.add(tag)
                keep_notes=included if choice.get('enabled',True)else[];keep_coins=coin_included if choice.get('enabled',True)else[]
                choice={'enabled':True,'denominations':keep_notes if is_coin else[t for t in tags if t in chosen],'coins':[t for t in coin_tags if t in chosen]if is_coin else keep_coins}
                if is_coin:coins[index]['enabled']=True
            self.base_selection[p['id']]=choice
        else:
            p=self.currencies[i]
            if j is None:
                enable=not(p.get('enabled',True)and any(n.get('enabled',True)for n in p['notes']+p.get('coins',[])));p['enabled']=enable
                if enable:
                    for n in p['notes']+p.get('coins',[]):n['enabled']=True
            else:
                if not p.get('enabled',True):
                    for n in p['notes']+p.get('coins',[]):n['enabled']=False
                    p['enabled']=True
                n=(p.get('coins',[])if is_coin else p['notes'])[index];n['enabled']=not n.get('enabled',True)
        self.refresh_composition()

    def resize_composition_previews(self,event):
        self.composition_canvas.itemconfigure(self._composition_window,width=event.width)
        self.composition_information.configure(wraplength=max(150,event.width-10))
        self.render_composition_previews()

    def render_composition_previews(self):
        self.composition_photos=[]
        width=max(60,min(600,self.composition_canvas.winfo_width()-16))
        for side,original in self.composition_images.items():
            image=original.copy();image.thumbnail((width,260),Image.Resampling.LANCZOS)
            photo=ImageTk.PhotoImage(image);self.composition_photos.append(photo)
            self.composition_previews[side].configure(image=photo,text='',height=image.height,cursor='hand2')

    def open_artwork(self,side,source):
        images=self.note_images if source=='editor'else self.composition_images
        image=images.get(side)
        if image is None:return
        title=next(title for key,title,row,column,box in ARTWORK_SIDES if key==side)
        return ArtworkViewer(self,image,title)

    def clear_composition_previews(self):
        self.composition_photos=[];self.composition_images={}
        for key,title,row,column,box in ARTWORK_SIDES:
            self.composition_previews[key].configure(image='',text=title+' side',height=5,cursor='')
            if row:self.composition_cards[key].grid_remove()

    def composition_preview(self,event=None):
        rows=self.composition.selection()
        if not rows or rows[0]not in self.composition_rows:return
        source,i,j=self.composition_rows[rows[0]];p=(self.base_packs()if source=='base'else self.currencies)[i]
        self.composition_info.set(p.get('name','')+' · '+currency_label(p)+" · USD per unit: "+str(p.get('usd_rate',''))+(" · From the base; included data is preserved."if source=='base'else" · Edit using the New currencies list on the left."))
        self.clear_composition_previews()
        if j is None:return
        if isinstance(j,tuple):
            import coin_artwork,coin_assets
            c=self.composition_coins(p,source)[j[1]]
            if source=='base'and'coins'not in self.base_edits.get(p['id'],{}):
                cache=workspace()/'StudioBaseCache'/self.base['sha256']/p['id']/'CoinPreview'
                with package_io.open_package(self.loaded_base_path)as z:c=coin_assets.import_sources({'id':p['id'],'coins':[c]},z,MOD,cache)[0]
            self.composition_info.set(p.get('name','')+' · Coin '+coin_data.amount(c)+' '+p.get('symbol','')+' · '+c['shape'])
            for side in('front','back'):
                try:self.composition_images[side]=coin_artwork.preview(c,side)
                except Exception:self.composition_previews[side].configure(text='No '+side+' coin artwork')
            self.render_composition_previews();self.composition_canvas.yview_moveto(0);return
        n=(p['denominations']if source=='base'else p['notes'])[j];package=self.loaded_base_path if source=='base'else None
        if source=='base'and p['id']in self.base_edits:
            n=next(x for x in self.base_edits[p['id']]['notes']if banknotes.identity(x)==banknotes.identity(n));package=None
        has_uv=bool(n.get('keep_native_uv')and not n.get('no_uv',False))
        for side,title,row,column,box in ARTWORK_SIDES:
            label=self.composition_previews[side]
            try:
                im=artwork_image(n,side,package,p['id'])
                if im is None or(row and not im.getbbox()):raise ValueError('No artwork')
                self.composition_images[side]=im
                if row:has_uv=True
            except Exception:label.configure(image='',text=('Original game UV artwork'if n.get('keep_native_uv')else'No UV artwork')if row else title+' side',height=5)
        if has_uv:
            for side in('uv_front','uv_back'):self.composition_cards[side].grid()
        self.render_composition_previews();self.composition_canvas.yview_moveto(0)

    def guarded(self,fn):
        try:return fn()
        except Exception as e:messagebox.showerror('Currency Studio',str(e),parent=self);self.status.set(str(e));return None

    def about_text(self):
        return 'Currency Studio\nVersion '+VERSION+'\n\nCreated by '+CREATOR+'\n\nCurrency authoring and ZIP builder for Cash Cleaner Simulator.\nAuthoring limits: '+str(pile_capacity(self.base or {}))+' banknote identities and '+str(coin_data.MAX_COINS)+' coin designs per package.\nComplete bill and coin pile palettes each support up to 128 positions, including game money and other mods.\nOrdinary and collectible artwork share the same denomination slot.'

    def about(self):messagebox.showinfo('About Currency Studio',self.about_text(),parent=self)

    def update_base_display(self,*args):
        value=self.base_path.get()
        if not value:self.base_display.set('');return
        path=Path(value).resolve()
        core=core_template(required=False)
        self.base_display.set('New project' if core is not None and path==core.resolve() else path.name)
    def load_base(self,silent=False):
        path=str(Path(self.base_path.get()).resolve());base=base_info(path)
        if self.loaded_base_path is not None and self.loaded_base_path!=path:
            self.base_selection={};self.story_choices={};self.story_widgets={};self.base_edits={};self.editing_base=None
        self.base=base
        if self.loaded_base_path!=path:
            self.loaded_base_path=path;self.import_frame_sets()
        self.refresh_composition();self.refresh_quests()
        if not silent:self.status.set("Project source loaded. Review which currencies and banknotes to include.")
    def import_frame_sets(self):
        with package_io.open_package(self.loaded_base_path) as package:
            cache=workspace()/'StudioBaseCache'/self.base['sha256']/'FrameSets'
            custom_frame_generation.import_sets(package, MOD, cache, self.frame_sets)
            self.frame_preview_members=custom_frame_generation.import_preview_members(package, MOD, self.base['packs'])

    def frame_member_previews(self):
        imported = {**self.frame_preview_members, **self.base_edits}
        return self.currencies + [currency for id, currency in imported.items()
                                  if self.base_selection.get(id, {}).get('enabled', True)]

    def choose_output(self):
        p=filedialog.askdirectory(title="Choose ZIP output folder")
        if p:self.output.set(p)
    def add_currency(self):
        self.store_currency();n=len(self.currencies)+1
        self.currencies.append({'id':'Currency'+str(n),'code':'NEW'+str(n),'name':"New currency",'symbol':'NEW'+str(n),'usd_rate':1.0,'notes':[],'credits':''})
        self.show_currency(len(self.currencies)-1);self.tabs.select(self.currency_tab);self.refresh_composition();self.refresh_quests()
    def remove_currency(self):
        if self.current is None:return
        self.story_choices.pop(self.currencies[self.current]['id'],None);self.story_widgets.pop(self.currencies[self.current]['id'],None)
        del self.currencies[self.current];self.current=None;self.note_index=None
        if self.currencies:self.show_currency(0)
        else:
            self.refresh_list();self.table.delete(*self.table.get_children());self.editing_enabled(False)
            self.coin_editor.load(None)
            for var in self.vars.values():var.set('')
            self.clear_note();self.tabs.select(self.composition_tab);self.status.set("Currency removed from this project.")
        self.refresh_composition();self.refresh_quests()
    def refresh_list(self):
        self.list.delete(*self.list.get_children())
        for index,p in enumerate(self.currencies):
            counts=[]
            if p['notes']or not p.get('coins'):counts.append(str(len(p['notes']))+' notes')
            if p.get('coins'):counts.append(str(len(p['coins']))+' coins')
            self.list.insert('','end',iid=str(index),text=('[Game] 'if p.get('native')else'')+currency_label(p)+'  ·  '+', '.join(counts))
        if self.current is not None:self.list.selection_set(str(self.current));self.list.see(str(self.current))
    def select_currency(self,event=None):
        selected=self.list.selection()
        if selected:
            index=int(selected[0])
            if index!=self.current:self.store_currency();self.show_currency(index)
            if self.tabs.select()not in(str(self.collection_frame_tab),str(self.coin_editor.tab)):self.tabs.select(self.currency_tab)
    def store_currency(self):
        p=self.editing_currency()
        if p is None:return
        self.store_note()
        custom_frame_generation.store(p, self.collection_frame_generation, self.frame_layout)
        for key in(('name','symbol','icon_image','credits')if self.editing_base else('id','code','series','name','symbol','icon_image','credits')):p[key]=self.vars[key].get().strip()
        try:p['usd_rate']=float(self.vars['usd_rate'].get().replace(',','.'))
        except ValueError:p['usd_rate']=0
    def show_currency(self,index):
        self.editing_base=None
        for key in('id','code','series'):self.identity_entries[key].state(['!disabled'])
        self.editing_enabled(True);self.current=index;self.note_index=None;p=self.currencies[index]
        self.coin_editor.load(p)
        custom_frame_generation.restore(p, self.collection_frame_generation, self.frame_layout)
        for key in('id','code','series','name','symbol','icon_image','usd_rate','credits'):self.vars[key].set(str(p.get(key,'')))
        self.refresh_list();self.refresh_notes()
        if p['notes']:self.show_note(0)
        else:self.clear_note()
        self.update_native_controls()
    def clear_note(self):
        self.scanner_default_hint.set('')
        self.value_entry.state(['!disabled'])
        self.collectible.set(False);self.collectible_toggle.state(['!disabled'])
        for vertical in self.is_vertical.values():vertical.set(False)
        for key in('value','front','back','uv_front','uv_back','atlas','uv_atlas','tape_color','ribbon_image','scanner_band','scanner_background'):self.vars[key].set('')
        self.vars['tape_donor'].set("Auto");self.no_uv.set(True);self.keep_native_uv.set(False);self.preview()
    def add_note(self):
        if self.editing_currency()is None:self.add_currency()
        self.store_note();p=self.editing_currency();notes=p['notes'];notes.append({'value':1 if not notes else max(n['value']for n in notes)+1,'no_uv':True})
        if self.editing_base and p['id']in self.base_selection:self.base_selection[p['id']].setdefault('denominations',[]).append(currency_tag(p)+'.'+str(notes[-1]['value']))
        self.show_note(len(notes)-1)
    def remove_note(self):
        p=self.editing_currency()
        if p is None or self.note_index is None:return
        note=p['notes'][self.note_index]
        if note.get('base_tag'):
            pack=next(x for x in self.base_packs()if x['id']==p['id']);choice=copy.deepcopy(self.base_choice(pack));choice['denominations']=[t for t in choice['denominations']if t!=banknotes.key(note)];self.base_selection[p['id']]=choice
            self.status.set('Existing banknote excluded from ZIP contents. Its identity remains in the project.');return
        if self.editing_base and p['id']in self.base_selection:
            choice=self.base_selection[p['id']];tag=banknotes.key(note,currency_tag(p));choice['denominations']=[t for t in choice.get('denominations',[])if t!=tag]
        del p['notes'][self.note_index];self.note_index=None;self.refresh_notes();self.clear_note()
    def store_note(self):
        p=self.editing_currency()
        if p is None or self.note_index is None:return
        n=p['notes'][self.note_index]
        previous=banknotes.key(n,currency_tag(p))
        for key in('front','back','uv_front','uv_back','atlas','uv_atlas','tape_color','ribbon_image'):n[key]=self.vars[key].get().strip()
        scanner_colors.store_note(n,p['notes'],self.vars['scanner_band'].get().strip(),self.vars['scanner_background'].get().strip())
        try:n['value']=n['value']if n.get('base_tag')else int(self.vars['value'].get())
        except ValueError:n['value']=0
        if not n.get('base_tag'):n['collectible']=self.collectible.get()
        for side,settings in FACE_SETTINGS.items():
            n.setdefault(settings,{})['isVertical']=self.is_vertical[side].get()
        if self.editing_base and not n.get('base_tag')and p['id']in self.base_selection:
            choice=self.base_selection[p['id']];current=banknotes.key(n,currency_tag(p))
            choice['denominations']=[current if t==previous else t for t in choice.get('denominations',[])]
        n['tape_donor']=''if self.vars['tape_donor'].get()=="Auto"else self.vars['tape_donor'].get();n['no_uv']=self.no_uv.get()
        from native_currencies import CATALOG
        n['keep_native_uv']=bool(p.get('native')and n['value']in CATALOG[p['code']]['values']and self.keep_native_uv.get()and not n['no_uv'])
    def show_note(self,index):
        self.note_index=index;n=self.editing_currency()['notes'][index]
        self.value_entry.state(['disabled']if n.get('base_tag')else['!disabled'])
        self.collectible.set(n.get('collectible',False));self.collectible_toggle.state(['disabled']if n.get('base_tag')else['!disabled'])
        for side,settings in FACE_SETTINGS.items():
            self.is_vertical[side].set(n.get(settings,{}).get('isVertical',False))
        for key in('value','front','back','uv_front','uv_back','atlas','uv_atlas','tape_color','ribbon_image'):self.vars[key].set(str(n.get(key,'')))
        colors=scanner_colors.note_colors(n,self.editing_currency()['notes'])
        self.vars['scanner_band'].set(colors.get('border',''))
        self.vars['scanner_background'].set(colors.get('background',''))
        self.scanner_default_hint.set('Shared by regular and collectible versions of this denomination. Blank uses the game default.')
        self.vars['tape_donor'].set(n.get('tape_donor')or"Auto");self.no_uv.set(n.get('no_uv',True));self.keep_native_uv.set(n.get('keep_native_uv',False));self.refresh_notes();self.table.selection_set(str(index));self.preview()
        self.update_native_controls()
    def select_note(self,event=None):
        rows=self.table.selection()
        if rows and int(rows[0])!=self.note_index:self.store_note();self.show_note(int(rows[0]))
    def refresh_notes(self):
        self.table.delete(*self.table.get_children())
        p=self.editing_currency()
        if p is None:return
        for i,n in enumerate(p['notes']):self.table.insert('','end',iid=str(i),values=(str(n['value'])+(' ★'if n.get('collectible')else''),))
        self.refresh_list()
    def apply_note(self):
        self.store_note();self.refresh_notes();self.preview();self.status.set("Banknote updated in the project.")
    def choose_image(self,key):
        p=filedialog.askopenfilename(title="Choose an image",filetypes=[("Images",'*.png *.jpg *.jpeg *.bmp *.tif *.tiff')])
        if p and key.startswith('uv_'):self.keep_native_uv.set(False);self.no_uv.set(False)
        if p:self.vars[key].set(p);self.vars['uv_atlas'if key.startswith('uv_')else'atlas'].set('');self.preview()
    def choose_icon(self):
        from currency_icons import validate_icon
        path=filedialog.askopenfilename(title='Currency icon · square PNG · recommended 128 × 128 px',filetypes=[('PNG','*.png')])
        if path:validate_icon(path);self.vars['icon_image'].set(path)
    def preview_icon(self,*args):
        from currency_icons import make_icon
        try:
            path=make_icon(self.vars['symbol'].get(),workspace()/'StudioIconPreview/CurrencyIcon.png',self.vars['icon_image'].get())
            with Image.open(path)as image:self.icon_photo=ImageTk.PhotoImage(image.resize((55,55),Image.Resampling.LANCZOS))
            self.icon_preview.configure(image=self.icon_photo,text='')
        except Exception:self.icon_preview.configure(image='',text='Icon preview')
    def choose_color(self):
        result=colorchooser.askcolor(color=self.vars['tape_color'].get()or'#65ad80',title="Ribbon stripe color",parent=self)
        if result[1]:self.vars['tape_color'].set(result[1])
    def choose_ribbon_image(self):
        path=filedialog.askopenfilename(title='Optional ribbon mask · 341 × 114 px · PNG',filetypes=[('PNG image','*.png')],parent=self)
        if path:self.vars['ribbon_image'].set(path)
    def clear_ribbon_image(self):
        self.vars['ribbon_image'].set('')
        if self.vars['front'].get()and self.vars['back'].get():self.vars['atlas'].set('')
    def update_ribbon_preview(self,*args):
        if not hasattr(self,'ribbon_preview'):return
        path=self.vars['ribbon_image'].get()
        try:
            with Image.open(path)as raw:image=ImageOps.grayscale(ImageOps.exif_transpose(raw)).convert('RGB')
            image.thumbnail((240,80));self.ribbon_photo=ImageTk.PhotoImage(image);self.ribbon_preview.configure(image=self.ribbon_photo,text='')
        except (OSError,ValueError):self.ribbon_photo=None;self.ribbon_preview.configure(image='',text='Image unavailable'if path else'No custom ribbon image')
    def open_ribbon_image(self):
        path=self.vars['ribbon_image'].get()
        if path:
            with Image.open(path)as image:ArtworkViewer(self,ImageOps.grayscale(image).convert('RGB'),'Ribbon mask')
    def import_atlases(self):
        p=filedialog.askopenfilename(title="Prepared banknote RGB atlas, 1024×1024",filetypes=[('PNG','*.png')])
        if not p:return
        self.vars['atlas'].set(p)
        uv=filedialog.askopenfilename(title="UV atlas — cancel if this banknote has no UV artwork",filetypes=[('PNG','*.png')])
        self.vars['uv_atlas'].set(uv);self.no_uv.set(not bool(uv));self.keep_native_uv.set(False);self.preview()
    def queue_preview(self,*args):
        if self._preview_job is None:self._preview_job=self.after_idle(self.preview)

    def update_note_details(self,*args):
        images='Prepared atlas'if self.vars['atlas'].get()else'Front and back'if self.vars['front'].get()and self.vars['back'].get()else'Choose images'
        ribbon=self.vars['tape_color'].get()or self.vars['tape_donor'].get()or'Auto'
        self.note_details.set('Images: '+images+' · Ribbon: '+ribbon)
        if hasattr(self,'ribbon_color_entry'):
            raw=self.vars['tape_color'].get().strip();valid=len(raw)==7 and raw.startswith('#')and all(c in'0123456789abcdefABCDEF'for c in raw[1:])
            self.ribbon_swatch.configure(bg=raw if valid else'#e3ebee');self.ribbon_swatch.itemconfigure(self.ribbon_swatch_mark,text=''if valid else'?'if raw else'A')
            if not raw and self.focus_get()is not self.ribbon_color_entry:self.ribbon_color_hint.place(x=6,rely=.5,anchor='w')
            else:self.ribbon_color_hint.place_forget()

    def preview(self):
        if self._preview_job is not None:self.after_cancel(self._preview_job);self._preview_job=None
        self.update_note_details()
        self.photos=[];self.note_images={}
        note={key:self.vars[key].get()for key in('front','back','uv_front','uv_back','atlas','uv_atlas')}
        note.update(no_uv=self.no_uv.get(),keep_native_uv=self.keep_native_uv.get()if hasattr(self,'keep_native_uv')else False)
        for side,title,row,column,box in ARTWORK_SIDES:
            label=self.note_previews[side]
            try:
                im=artwork_image(note,side)
                if im is None:raise ValueError('No artwork')
                self.note_images[side]=im.copy()
                im.thumbnail((330,96),Image.Resampling.LANCZOS);photo=ImageTk.PhotoImage(im)
                self.photos.append(photo);label.configure(image=photo,text='',height=96,cursor='hand2')
            except Exception:
                text='Original game UV artwork'if row and note['keep_native_uv']and not note['no_uv']else'No UV artwork'if row and note['no_uv']else'Image unavailable'if note.get('uv_atlas'if row else'atlas')or note.get(side)else'Choose an image'
                label.configure(image='',text=text,height=6,cursor='')
    def project(self):self.store_currency();self.store_quests();return {'schema_version':1,'project_id':self.pack_id,'build_format':self.build_format.get(),'currencies':copy.deepcopy(self.currencies),'base_selection':copy.deepcopy(self.base_selection),'base_edits':copy.deepcopy(self.base_edits),'story_quests':copy.deepcopy(self.story_choices),'frame_sets':copy.deepcopy(self.frame_sets)}
    def check(self):
        def run():
            self.store_currency();self.load_base(silent=True);p=self.project();result=validate_project(p,self.base);self.status.set('Validated: ZIP includes '+str(result['total_currencies'])+' currencies and '+str(result['slots'])+' denominations; '+str(result['slots'])+'/'+str(pile_capacity(self.base))+' pile slots used.');return p
        return self.guarded(run)
    def save_project(self):
        p=self.project();path=filedialog.asksaveasfilename(title="Save project with image copies",defaultextension='.json',filetypes=[("Currency Studio project",'*.json')])
        if not path:return
        def run():
            target=Path(path);assets=target.parent/(target.stem+'.assets');assets.mkdir(exist_ok=True)
            for currency in p['currencies']+list(p.get('base_edits',{}).values()):
                if currency.get('icon_image'):
                    src=Path(currency['icon_image']);dest=assets/(sha(src)[:20]+'.png')
                    if src.resolve()!=dest.resolve():shutil.copy2(src,dest)
                    currency['icon_image']=dest.relative_to(target.parent).as_posix()
                for note in currency['notes']:
                    for settings in FACE_SETTINGS.values():
                        note.setdefault(settings,{}).setdefault('isVertical',False)
                    for key in('front','back','uv_front','uv_back','atlas','uv_atlas','ribbon_image'):
                        if note.get(key)and Path(note[key]).is_file():
                            src=Path(note[key]);dest=assets/(sha(src)[:20]+src.suffix.lower())
                            if src.resolve()!=dest.resolve():shutil.copy2(src,dest)
                            note[key]=dest.relative_to(target.parent).as_posix()
            custom_frame_generation.copy_project_images(p, target.parent, assets)
            import coin_artwork
            coin_artwork.copy_project_images(p,target.parent,assets)
            story_data.darknet_clients.copy_project_images(p,target.parent,assets)
            base_path=self.base_path.get()
            if base_path:
                src=Path(base_path);dest=package_io.save_base(src,assets)
                base_path=dest.relative_to(target.parent).as_posix()
            p.update(base_zip=base_path,output=self.output.get(),release=self.release.get());target.write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8');self.status.set("Project, base ZIP and image copies saved: "+target.name)
        self.guarded(run)
    def open_project(self):
        name=filedialog.askopenfilename(title="Open project",filetypes=[("Currency Studio project",'*.json')])
        if not name:return
        def run():
            from project_files import load_project
            p=load_project(name)
            self.pack_id=p.get('project_id') or new_project_id()
            self.build_format.set(p.get('build_format','ZIP'))
            self.frame_sets=p.get('frame_sets',{})
            self.currencies=p['currencies'];self.base_edits=p.get('base_edits',{});self.editing_base=None;self.base_selection=p.get('base_selection',{});self.story_choices=p.get('story_quests',{});self.story_widgets={};self.current=None;self.note_index=None;self.loaded_base_path=None
            self.base_path.set(p.get('base_zip') or str(core_template()))
            if p.get('output'):self.output.set(p['output'])
            self.release.set(p.get('release') or 'CurrencyFramework-Custom')
            self.refresh_list();self.table.delete(*self.table.get_children())
            if self.currencies:self.show_currency(0)
            else:self.editing_enabled(False);self.coin_editor.load(None)
            self.load_base(silent=True);self.tabs.select(self.composition_tab)
            self.status.set("Project opened: "+Path(name).name)
        self.guarded(run)
    def open_package_source(self, source, identifier=None, name=None):
        self.new_package()
        self.base_path.set(str(source))
        self.load_base()
        if identifier:
            self.pack_id=identifier
        if name:
            self.release.set(name)

    def choose_import_version(self, existing, incoming, source):
        answer=messagebox.askyesnocancel('Currency conflict',
            f'{currency_label(existing)} ({existing["id"]}) conflicts with '
            f'{currency_label(incoming)} ({incoming["id"]}) from {source.name}.\n\n'
            'Yes replaces the current version. No keeps the current version.',parent=self)
        return 'cancel' if answer is None else 'replace' if answer else 'keep'

    def import_pack_archives(self):
        import modular_game
        sources=filedialog.askopenfilenames(parent=self,title='Import combined or Project Pack ZIPs',filetypes=[('Mod ZIP','*.zip')])
        if not sources:
            return
        bases=[modular_game.archive_base(source,self.game_cache)[0] for source in sources]
        self.import_package_bases(bases)

    def import_package_bases(self, bases, *, new_workspace=False):
        import zip_import
        self.store_currency()
        self.store_quests()
        result=zip_import.merge(core_template() if new_workspace else self.base_path.get(), bases,
            self.game_cache/'StudioImportCache', self.choose_import_version,
            reserved=() if new_workspace else self.currencies, allow_identity_replacement=True)
        if result is None:
            return
        if new_workspace:
            self.open_package_source(result['zip'])
            return
        self.currencies=[row for row in self.currencies if row['id'] not in result['replaced_drafts']]
        for identifier in (*result['replaced'], *result['replaced_drafts']):
            for settings in (self.base_selection,self.base_edits,self.story_choices,self.story_widgets):
                settings.pop(identifier,None)
        self.current=None;self.editing_base=None;self.note_index=None;self.loaded_base_path=None
        self.base_path.set(result['zip'])
        self.refresh_list();self.table.delete(*self.table.get_children());self.clear_note();self.editing_enabled(False)
        self.load_base();self.tabs.select(self.composition_tab)
    def build_zip(self):
        if self._game_busy:return
        p=self.check()
        if p is None:return
        from modular_exports import build_modular
        import modular_game
        auto=self.auto_install.get();game=self.game_path.get()
        if auto:
            try:self.require_game();game_install.require_closed()
            except Exception as e:messagebox.showerror('Installation',str(e),parent=self);return
        archive=self.base_path.get();output=self.output.get();release=self.release.get();self.tabs.select(self.build_tab);self.build_button.state(['disabled']);self.progress.start(12);self.log.delete('1.0','end')
        def worker():
            try:
                progress=lambda s:self.events.put(('progress',s))
                result=build_modular(p,archive,output,release,progress,output_format=p['build_format'])
                if auto:
                    try:result['installation']=modular_game.deploy(game,(result['core_zip'],result['zip']),self.game_cache,progress)
                    except modular_game.PackConflict as e:result['install_conflict']=e
                    except Exception as e:result['install_error']=str(e)
                self.events.put(('done',result))
            except Exception as e:self.events.put(('error',str(e)))
        self.set_game_busy(True)
        threading.Thread(target=worker,daemon=True).start()
    def _events(self):
        try:
            while True:
                kind,data=self.events.get_nowait()
                if kind=='progress':self.log.insert('end',data+'\n');self.log.see('end');self.status.set(data)
                else:
                    self.progress.stop();self.set_game_busy(False)
                    if kind=='done':self.finished_build(data)
                    elif kind=='game-done':self.finished_game(data)
                    elif kind=='pack-conflict':self.resolve_install_conflict(*data)
                    else:self.status.set(data);self.log.insert('end',"Error: "+data+'\n');messagebox.showerror("Build failed",data,parent=self)
        except queue.Empty:pass
        self.after(100,self._events)

if __name__=='__main__':
    if any(arg in sys.argv for arg in('--build-project','--install-package','--clean-mod','--export-coin','--coin-template','--roll-template')):
        import studio_cli
        raise SystemExit(studio_cli.main())
    Studio().mainloop()
