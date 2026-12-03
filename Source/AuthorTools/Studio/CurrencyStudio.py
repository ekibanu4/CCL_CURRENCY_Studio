"""Windows desktop currency editor. Run with Python 3.10+ and Pillow."""
import copy,json,os,queue,shutil,sys,threading,tempfile,hashlib,io,zipfile
from pathlib import Path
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
from builder import base_info,validate_project,composition_summary,pile_capacity,selected_base,selected_new,build,sha,MOD,FRONT,BACK,RIBBON
from studio_version import VERSION,CREATOR
import story_data,zip_import,banknotes
import package_io,game_install
from build_tools import core_template
from game_ui import GameStudioMixin
from native_ui import NativeCurrencyMixin

HERE=Path(__file__).resolve().parent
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
    def __init__(self,parent,image,title):
        super().__init__(parent)
        self.title(title+' · Image viewer');self.transient(parent);self.geometry('1000x680');self.minsize(500,360)
        self.original=image.copy();self.zoom=1.0;self.fitted=True;self.offset=(0,0)
        self.max_zoom=min(8.0,8192/max(image.size),(16000000/(image.width*image.height))**.5)
        bar=ttk.Frame(self,padding=8);bar.pack(fill='x');self.zoom_text=tk.StringVar()
        for text,command in(('-',lambda:self.set_zoom(self.zoom/1.25)),('+',lambda:self.set_zoom(self.zoom*1.25)),('Fit',self.fit),('100%',lambda:self.set_zoom(1.0))):ttk.Button(bar,text=text,command=command,width=7).pack(side='left',padx=(0,6))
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
        self.vars={k:tk.StringVar()for k in('id','code','name','symbol','icon_image','usd_rate','value','front','back','uv_front','uv_back','atlas','uv_atlas','tape_donor','tape_color','ribbon_image','credits')}
        self.base_edits={};self.editing_base=None;self.identity_entries={}
        self.collectible=tk.BooleanVar(value=False)
        self.no_uv=tk.BooleanVar(value=True);self.base_path=tk.StringVar();self.output=tk.StringVar(value=str(workspace()/'StudioBuilds'));self.release=tk.StringVar(value='CurrencyFramework-Custom');self.status=tk.StringVar(value="Choose your ZIP contents. Use the button on the left to add currencies.");self.counts=tk.StringVar(value='')
        self.base_display=tk.StringVar();self.base_path.trace_add('write',self.update_base_display)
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

    def _layout(self):
        top=ttk.Frame(self,padding=(24,18));top.pack(fill='x');self.top_bar=top
        ttk.Label(top,text='Currency Studio',style='Title.TLabel').pack(side='left')
        ttk.Label(top,text="Custom currencies for Cash Cleaner Simulator",style='Muted.TLabel').pack(side='left',padx=22)
        ttk.Button(top,text='About',command=self.about).pack(side='right',padx=(8,0))
        ttk.Button(top,text="Open project",command=self.open_project).pack(side='right')
        ttk.Button(top,text="Save project",command=self.save_project).pack(side='right',padx=8)
        ttk.Button(top,text='New package',command=lambda:self.guarded(self.new_package)).pack(side='right',padx=8)
        paths=ttk.Frame(self,padding=(24,0,24,14));paths.pack(fill='x');paths.columnconfigure(1,weight=1);self.paths_frame=paths
        ttk.Label(paths,text="Base mod").grid(row=0,column=0,sticky='w',padx=(0,12))
        self.base_entry=ttk.Entry(paths,textvariable=self.base_display,state='readonly');self.base_entry.grid(row=0,column=1,sticky='ew');ttk.Button(paths,text="Choose ZIP…",command=self.choose_base).grid(row=0,column=2,padx=(10,0))
        self.import_zips_button=ttk.Button(paths,text='Import ZIPs…',command=lambda:self.guarded(self.import_zips));self.import_zips_button.grid(row=0,column=3,padx=(8,0))
        ttk.Label(paths,textvariable=self.counts,style='Muted.TLabel').grid(row=1,column=1,sticky='w',pady=(5,0))
        body=ttk.Panedwindow(self,orient='horizontal');body.pack(fill='both',expand=True,padx=24)
        sidebar=ttk.Frame(body,padding=12);body.add(sidebar,weight=1);self.currency_sidebar=sidebar
        self.currency_list_heading=ttk.Label(sidebar,text="New currencies",font=('Segoe UI Semibold',13));self.currency_list_heading.pack(anchor='w',pady=(0,10))
        currency_rows=ttk.Frame(sidebar);currency_rows.pack(fill='both',expand=True)
        self.list=ttk.Treeview(currency_rows,show='tree',selectmode='browse',style='Currency.Treeview');self.list.column('#0',width=170,minwidth=100,stretch=True)
        self.list.pack(side='left',fill='both',expand=True)
        currency_scroll=ttk.Scrollbar(currency_rows,orient='vertical',command=self.list.yview);currency_scroll.pack(side='right',fill='y');self.list.configure(yscrollcommand=currency_scroll.set)
        self.list.bind('<ButtonRelease-1>',self.select_currency)
        self.list.bind('<KeyRelease>',lambda event:self.select_currency()if event.keysym in('Up','Down','Home','End','Prior','Next','space','Return')else None)
        ttk.Button(sidebar,text="+ Add currency",command=self.add_currency,style='Accent.TButton').pack(fill='x',pady=(12,6))
        ttk.Button(sidebar,text="Remove from project",command=self.remove_currency).pack(fill='x')
        self.tabs=ttk.Notebook(body);body.add(self.tabs,weight=5)
        self.composition_tab=ttk.Frame(self.tabs,padding=18);self.currency_tab=ttk.Frame(self.tabs,padding=24);self.notes_tab=ttk.Frame(self.tabs,padding=18);self.quests_tab=ttk.Frame(self.tabs,padding=18);self.build_tab=ttk.Frame(self.tabs,padding=24)
        for frame,title in((self.composition_tab,"  Package contents  "),(self.currency_tab,"  Currency  "),(self.notes_tab,"  Banknotes & ribbons  "),(self.quests_tab,'  Quests  '),(self.build_tab,"  Build folder  ")):self.tabs.add(frame,text=title)
        self.currency_tab.columnconfigure(1,weight=1)
        ttk.Label(self.currency_tab,text="Currency details",style='Heading.TLabel').grid(row=0,column=0,columnspan=2,sticky='w',pady=(0,18))
        fields=[('id',"Pack ID","For example, PLN2026. Keep this ID stable after installation."),('code',"Currency code","For example, PLN; registered as a separate game currency."),('name',"Name","Full name of this banknote set."),('symbol',"Symbol","In-game label, such as PLN, zł or ₴."),('usd_rate',"USD per unit","Game balance: enter 1 for parity with USD. Bundled UAH uses 1 UAH = 1 USD.")]
        for row,(key,title,hint)in enumerate(fields,1):
            ttk.Label(self.currency_tab,text=title).grid(row=row*2-1,column=0,sticky='w',padx=(0,18),pady=(9,0))
            entry=ttk.Entry(self.currency_tab,textvariable=self.vars[key]);entry.grid(row=row*2-1,column=1,sticky='ew',pady=(9,0));self.identity_entries[key]=entry
            ttk.Label(self.currency_tab,text=hint,style='Muted.TLabel',wraplength=650).grid(row=row*2,column=1,sticky='w',pady=(4,8))
        ttk.Label(self.currency_tab,text="Sources / license").grid(row=11,column=0,sticky='w',pady=12)
        ttk.Entry(self.currency_tab,textvariable=self.vars['credits']).grid(row=11,column=1,sticky='ew')
        ttk.Label(self.currency_tab,text='T3 screen icon').grid(row=12,column=0,sticky='w',pady=(10,0))
        icon_row=ttk.Frame(self.currency_tab);icon_row.grid(row=12,column=1,sticky='ew',pady=(10,0));icon_row.columnconfigure(0,weight=1)
        ttk.Entry(icon_row,textvariable=self.vars['icon_image'],state='readonly').grid(row=0,column=0,sticky='ew')
        ttk.Button(icon_row,text='Choose PNG…',command=lambda:self.guarded(self.choose_icon)).grid(row=0,column=1,padx=6)
        ttk.Button(icon_row,text='Auto from symbol',command=lambda:self.vars['icon_image'].set('')).grid(row=0,column=2)
        ttk.Label(self.currency_tab,text='Square PNG · 1:1 · recommended 128 × 128 px · transparent background.\nLeave empty to generate from Symbol. Native screen size: 55 × 55.',style='Muted.TLabel',wraplength=650).grid(row=13,column=1,sticky='w',pady=4)
        self.icon_preview=ttk.Label(self.currency_tab,background='#243a50');self.icon_preview.grid(row=14,column=1,sticky='w',pady=4)
        for key in('symbol','icon_image'):self.vars[key].trace_add('write',self.preview_icon)
        ttk.Label(self.currency_tab,text="Currencies automatically join quests, T3, the scanner, packs and piles.",style='Muted.TLabel',wraplength=720).grid(row=15,column=0,columnspan=2,sticky='w',pady=12)
        self._notes_layout();self._build_layout();self._composition_layout();self._quests_layout()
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
            widget=self.winfo_containing(event.x_root,event.y_root)
            if widget is not None and str(widget).startswith(str(content)):
                canvas.yview_scroll(-int(event.delta/120),'units');return 'break'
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
        self.front_preview=self.note_previews['front'];self.back_preview=self.note_previews['back']
        self._preview_job=None
        for key in('front','back','uv_front','uv_back','atlas','uv_atlas'):self.vars[key].trace_add('write',self.queue_preview)
        self.no_uv.trace_add('write',self.queue_preview)
        ttk.Checkbutton(editor,text="This banknote has no UV artwork",variable=self.no_uv).grid(row=5,column=0,columnspan=4,sticky='w',pady=5)
        ttk.Button(editor,text="Apply banknote",command=self.apply_note,style='Accent.TButton').grid(row=8,column=1,sticky='w',pady=10)
        ttk.Button(editor,text="Import prepared 1024×1024 atlases…",command=self.import_atlases).grid(row=10,column=0,columnspan=3,sticky='w')
        ttk.Label(editor,text='1024 × 1024 px · 1:1',style='Muted.TLabel').grid(row=10,column=3,sticky='w',padx=8)

    def _build_layout(self):
        f=self.build_tab;f.columnconfigure(1,weight=1)
        ttk.Label(f,text="Build your mod",style='Heading.TLabel').grid(row=0,column=0,columnspan=3,sticky='w',pady=(0,16))
        ttk.Label(f,text="Output folder").grid(row=1,column=0,sticky='w',padx=(0,12));ttk.Entry(f,textvariable=self.output).grid(row=1,column=1,sticky='ew')
        ttk.Button(f,text="Choose…",command=self.choose_output).grid(row=1,column=2,padx=8)
        ttk.Label(f,text="Package name").grid(row=2,column=0,sticky='w',pady=12);ttk.Entry(f,textvariable=self.release).grid(row=2,column=1,sticky='ew')
        ttk.Label(f,text="Build a complete package folder from the enabled currencies and banknotes.\nZIP export is optional. Choose the game folder in Settings for deployment.\nEnable automatic installation below to deploy after a successful build.\nInstallation requires the game to be closed.",style='Muted.TLabel',wraplength=720).grid(row=3,column=0,columnspan=3,sticky='w',pady=16)
        buttons=ttk.Frame(f);buttons.grid(row=4,column=0,columnspan=3,sticky='w')
        ttk.Button(buttons,text="Validate data",command=self.check).pack(side='left')
        self.build_button=ttk.Button(buttons,text="Build folder",command=self.build_zip,style='Accent.TButton');self.build_button.pack(side='left',padx=10)
        self.progress=ttk.Progressbar(f,mode='indeterminate');self.progress.grid(row=5,column=0,columnspan=3,sticky='ew',pady=18)
        self.log=tk.Text(f,height=11,wrap='word',font=('Segoe UI',10),bg='white',fg='#294452',borderwidth=0,padx=14,pady=12);self.log.grid(row=6,column=0,columnspan=3,sticky='nsew');f.rowconfigure(6,weight=1)
        ttk.Label(f,text="Build checks cover data, images, tags and ZIP integrity.\nCheck new artwork and game balance after launching the game.",style='Muted.TLabel').grid(row=7,column=0,columnspan=3,sticky='w',pady=(12,0))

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
            widget=self.winfo_containing(event.x_root,event.y_root)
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
        for tab in(self.currency_tab,self.notes_tab):self.tabs.tab(tab,state='normal'if enabled else'disabled')

    def editing_currency(self):
        return self.base_edits[self.editing_base]if self.editing_base else self.currencies[self.current]if self.current is not None else None

    def base_packs(self):
        import base_edit
        return [base_edit.expanded(p,self.base_edits.get(p['id']))for p in self.base['packs']]if self.base else[]

    def new_package(self):
        core=core_template()
        self.currencies=[];self.base_edits={};self.editing_base=None;self.current=None;self.note_index=None
        self.base_selection={};self.story_choices={};self.story_widgets={};self.loaded_base_path=None
        self.base_path.set(str(core));self.refresh_list();self.table.delete(*self.table.get_children());self.clear_note();self.editing_enabled(False)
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
            p={k:original[k]for k in('id','code','name','symbol','usd_rate')};p['native']=original.get('native',False);p['notes']=[]
            with package_io.open_package(self.loaded_base_path)as z:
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
                    note['tape_donor']=tape.get('tag','').split('Denomination.')[-1]
                    note['tape_color']=base_edit.ribbon_hex(tape['color'])if'color'in tape else'';p['notes'].append(note)
            self.base_edits[id]=p
        self.current=None;self.editing_base=id;self.note_index=None;p=self.base_edits[id];self.editing_enabled(True)
        for key in('id','code','name','symbol','icon_image','usd_rate','credits'):self.vars[key].set(str(p.get(key,'')))
        for key in('id','code'):self.identity_entries[key].state(['disabled'])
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
        if self.tabs.select()==str(self.composition_tab):self.store_currency();self.refresh_composition()
        if self.tabs.select()==str(self.quests_tab):self.store_currency();self.refresh_quests()

    def _quests_layout(self):
        f=self.quests_tab
        ttk.Label(f,text='Story quests for your currencies',style='Heading.TLabel').pack(anchor='w')
        ttk.Label(f,text='Enable a finite story chain for each currency and choose its length (1–100).\nChapters unlock in order, with one available chapter per currency. Progress uses the game save.',style='Muted.TLabel',wraplength=830).pack(anchor='w',pady=(6,14))
        canvas=tk.Canvas(f,height=100,bg='#eef3f5',highlightthickness=0);canvas.pack(fill='x')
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
        self.quest_fields={key:tk.StringVar()for key in('amount','kind','level','denomination','container','delivery_container','marked_percent','fake_percent','plastic_block')};self.quest_controls={}
        percentages=('Automatic',)+tuple(str(n)for n in range(16))+('20','25','50','75','100','150','200')
        definitions=(('amount','Amount (currency units)',('Automatic amount',)+tuple(format(n,',')for n in story_data.AMOUNTS)),('kind','Quest type',('Random quest type',)+tuple(story_data.TASK_LABELS.values())),('level','Minimum reputation level',('Automatic',)+tuple(str(n)for n in range(101))),('denomination','Required denomination',('Random requirement','Any included denomination')),('container','Required return container',('Random container',)+tuple(v[0]for v in story_data.CONTAINERS.values())),('plastic_block','Additional packaging',('No extra requirement','Plastic-wrapped blocks')),('marked_percent','Extra marked bills (%)',percentages),('fake_percent','Extra counterfeit bills (%)',percentages),('delivery_container','Incoming delivery container',('Random container',)+tuple(v[0]for v in story_data.CONTAINERS.values())))
        for n,(key,label,values)in enumerate(definitions):
            row,col=divmod(n,3);row*=2
            editor.columnconfigure(col,weight=1);ttk.Label(editor,text=label).grid(row=row,column=col,sticky='w',padx=4,pady=(4,0))
            width=23
            control=ttk.Combobox(editor,textvariable=self.quest_fields[key],values=values,state='disabled',width=width)
            control.grid(row=row+1,column=col,sticky='ew',padx=4,pady=(4,2));control.bind('<<ComboboxSelected>>',lambda e:self.guarded(self.apply_quest_chapter));self.quest_controls[key]=control
        self.quest_trash=tk.BooleanVar(value=False)
        self.quest_trash_control=ttk.Checkbutton(editor,text='Include trash to remove',variable=self.quest_trash,command=lambda:self.guarded(self.apply_quest_chapter));self.quest_trash_control.grid(row=6,column=0,columnspan=3,sticky='w',padx=4,pady=(6,0))
        self.quest_range_status=tk.StringVar()
        ttk.Label(editor,textvariable=self.quest_range_status,style='Muted.TLabel',wraplength=780).grid(row=7,column=0,columnspan=3,sticky='w',padx=4,pady=(4,0))
        self.quest_status=tk.StringVar(value='Choose a base ZIP to configure story quests.')
        ttk.Label(f,textvariable=self.quest_status,style='Muted.TLabel',wraplength=830).pack(anchor='w',pady=(12,6))
        ttk.Label(f,text='Story identity and progress stay authored. The game generates delivery contents at runtime: banknotes, packs, contamination and optional trash. Incoming and required return containers are independent. Genuine money covers the goal plus 5–15%; special bills are extra. Preview quantities are estimates.',style='Muted.TLabel',wraplength=830).pack(anchor='w')

    def select_quest_chapter(self,event=None):
        selection=self.quest_preview.selection();item=self.quest_chapters.get(selection[0])if selection else None
        for control in self.quest_controls.values():control.configure(state='readonly'if item else'disabled')
        self.quest_trash_control.configure(state='normal'if item else'disabled')
        if not item:
            for var in self.quest_fields.values():var.set('')
            self.quest_range_status.set('')
            return
        pack,chapter=item;choice=self.story_choices.get(pack['id'],{});index=chapter['chapter']-1
        overrides=choice.get('chapters',[]);override=overrides[index]if index<len(overrides)else{}
        self.quest_fields['amount'].set(format(override['amount'],',')if 'amount'in override else'Automatic amount')
        self.quest_fields['kind'].set(story_data.TASK_LABELS[override['kind']]if 'kind'in override else'Random quest type');self.quest_fields['level'].set(str(chapter['reputation_level'])if 'reputation_level'in override else'Automatic')
        level_hint='Entry level '+str(chapter['reputation_level'])if chapter['chapter']==1 else('Manual level '+str(chapter['reputation_level'])if chapter.get('reputation_level_required',True)else'Unlocks after the previous quest; no extra level requirement')
        self.quest_range_status.set('Automatic amount range: '+format(chapter['amount_min'],',')+'–'+format(chapter['amount_max'],',')+'. '+level_hint+'. Manual amounts override this range.')
        self.quest_controls['denomination'].configure(values=('Random requirement','Any included denomination')+tuple(format(d['value'],',')for d in pack.get('denominations',pack.get('notes',[]))))
        mode=override.get('denomination','random');self.quest_fields['denomination'].set('Random requirement'if mode=='random'else'Any included denomination'if mode=='any'else format(mode,','))
        container=override.get('container','random');self.quest_fields['container'].set('Random container'if container=='random'else story_data.CONTAINERS[container][0])
        delivery=override.get('delivery_container','random');self.quest_fields['delivery_container'].set('Random container'if delivery=='random'else story_data.CONTAINERS[delivery][0]);self.quest_trash.set(override.get('trash',False))
        for key in('marked_percent','fake_percent'):self.quest_fields[key].set(str(override[key])if key in override else'Automatic')
        self.quest_fields['plastic_block'].set('Plastic-wrapped blocks'if override.get('plastic_block')else'No extra requirement')

    def apply_quest_chapter(self):
        selection=self.quest_preview.selection()
        if not selection or selection[0]not in self.quest_chapters:return
        pack,chapter=self.quest_chapters[selection[0]];self.store_quests();choice=copy.deepcopy(self.story_choices[pack['id']])
        index=chapter['chapter']-1;overrides=choice.setdefault('chapters',[])
        while len(overrides)<=index:overrides.append({})
        row=overrides[index];amount=self.quest_fields['amount'].get()
        if amount=='Automatic amount':row.pop('amount',None)
        else:row['amount']=int(amount.replace(',',''))
        kind=self.quest_fields['kind'].get()
        if kind=='Random quest type':row.pop('kind',None)
        else:row['kind']=next(k for k,v in story_data.TASK_LABELS.items()if v==kind)
        if self.quest_fields['level'].get()=='Automatic':row.pop('reputation_level',None)
        else:row['reputation_level']=int(self.quest_fields['level'].get())
        mode=self.quest_fields['denomination'].get();row['denomination']='random'if mode=='Random requirement'else'any'if mode=='Any included denomination'else int(mode.replace(',',''))
        container=self.quest_fields['container'].get();row['container']='random'if container=='Random container'else next(k for k,v in story_data.CONTAINERS.items()if v[0]==container)
        delivery=self.quest_fields['delivery_container'].get();row['delivery_container']='random'if delivery=='Random container'else next(k for k,v in story_data.CONTAINERS.items()if v[0]==delivery);row['trash']=self.quest_trash.get()
        row['plastic_block']=self.quest_fields['plastic_block'].get()=='Plastic-wrapped blocks'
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
                levels=[{k:v for k,v in row.items()if k=='reputation_level'}for row in choice.get('chapters',[])]
                choice['seed']=secrets.randbelow(2147483648)
                if any(levels):choice['chapters']=levels
                else:choice.pop('chapters',None)
        else:
            selected=self.quest_preview.selection()
            if not selected or selected[0]not in self.quest_chapters:return
            pack,chapter=self.quest_chapters[selected[0]];choice=self.story_choices[pack['id']];rows=choice.setdefault('chapters',[])
            while len(rows)<chapter['chapter']:rows.append({})
            row=rows[chapter['chapter']-1]
            rows[chapter['chapter']-1]={'seed':secrets.randbelow(2147483648),**{k:v for k,v in row.items()if k=='reputation_level'}}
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
            ttk.Checkbutton(self.quest_rows,text=p.get('code','')+' · '+p.get('name',''),variable=enabled,command=self.update_quest_preview).grid(row=i,column=0,sticky='w',padx=(0,18),pady=9)
            ttk.Label(self.quest_rows,text='Story quests').grid(row=i,column=1,padx=(0,8))
            ttk.Spinbox(self.quest_rows,from_=1,to=story_data.MAX_STORY_QUESTS,textvariable=count,width=6,command=self.update_quest_preview).grid(row=i,column=2)
            count.trace_add('write',lambda *args:self.update_quest_preview())
        self.update_quest_preview()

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
                    self.quest_preview.insert('','end',iid=iid,values=(chapter['title'],story_data.TASK_LABELS[chapter['kind']],format(chapter['value'],',')+' '+p['code'],level,str(chapter['crypto'])+' crypto · '+str(chapter['reputation'])+' rep',chapter['delivery_container_label']+' → '+chapter['container_label'],'Game generated + 5–15% genuine',str(chapter['chapter'])+' / '+str(len(chapters))))
                    total+=1
            supported=self.base and self.base.get('story_support',False)
            self.quest_status.set(str(total)+' story quests in this ZIP. Only included currencies and banknotes are used.'if supported else'Story quests require a 0.3.0+ base. Earlier bases can still build currencies with story quests disabled.')
        except Exception as e:self.quest_status.set(str(e))
        if focus in self.quest_chapters:self.quest_preview.selection_set(focus)
        self.select_quest_chapter()

    def base_choice(self,p):
        return self.base_selection.get(p['id'],{'enabled':True,'denominations':[banknotes.key(d)for d in p['denominations']]})

    def refresh_composition(self):
        selected=self.composition.selection();focus=selected[0]if selected else None
        self.composition.delete(*self.composition.get_children());self.composition_rows={}
        for source,packs in(('base',self.base_packs()),('new',self.currencies)):
            for i,p in enumerate(packs):
                notes=p['denominations']if source=='base'else p['notes'];choice=self.base_choice(p)if source=='base'else p
                flags=[choice.get('enabled',True)and(banknotes.key(d)in choice.get('denominations',[banknotes.key(n)for n in notes])if source=='base'else d.get('enabled',True))for d in notes]
                count=sum(flags);mark='☑'if notes and count==len(notes)else'◩'if count else'☐'
                root=source+':'+str(i);self.composition_rows[root]=(source,i,None)
                self.composition.insert('','end',iid=root,text=p.get('code','')+' · '+p.get('name',''),open=True,values=(mark,"From base"if source=='base'else"New",str(count)+' / '+str(len(notes))+" notes"))
                for j,d in enumerate(notes):
                    row=root+':'+str(j);self.composition_rows[row]=(source,i,j)
                    details=("Prepared artwork and UV"if source=='base'else"Images: "+("selected"if d.get('atlas')or(d.get('front')and d.get('back'))else"not selected"))+(' · Collectible'if d.get('collectible')else'')
                    self.composition.insert(root,'end',iid=row,text=str(d.get('value','?'))+' '+p.get('symbol',p.get('code','')),values=('☑'if flags[j]else'☐',"From base"if source=='base'else"New",details))
        if focus in self.composition_rows:self.composition.selection_set(focus);self.composition_preview()
        else:
            self.composition_info.set('Select a banknote to preview its artwork.');self.composition_photos=[]
            self.clear_composition_previews()
        if self.base:
            try:
                s=composition_summary({'currencies':self.currencies,'base_selection':self.base_selection,'base_edits':self.base_edits},self.base)
                self.counts.set('In ZIP: '+str(s['total_currencies'])+' currencies · '+str(s['slots'])+'/'+str(pile_capacity(self.base))+' denominations  |  Base '+self.base['version'])
            except Exception as e:self.counts.set(str(e))

    def select_all(self,enabled):
        self.store_currency()
        for p in self.base_packs():self.base_selection[p['id']]={'enabled':enabled,'denominations':[banknotes.key(d)for d in p['denominations']]}
        for p in self.currencies:
            p['enabled']=enabled
            for n in p['notes']:n['enabled']=enabled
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
        if source=='base':
            p=self.base_packs()[i];choice=copy.deepcopy(self.base_choice(p));tags=[banknotes.key(d)for d in p['denominations']];included=choice.get('denominations',tags)
            if j is None:choice={'enabled':not(choice.get('enabled',True)and bool(included)),'denominations':tags}
            else:
                chosen=set(included)if choice.get('enabled',True)else set();tag=tags[j]
                if tag in chosen:chosen.remove(tag)
                else:chosen.add(tag)
                choice={'enabled':True,'denominations':[t for t in tags if t in chosen]}
            self.base_selection[p['id']]=choice
        else:
            p=self.currencies[i]
            if j is None:
                enable=not(p.get('enabled',True)and any(n.get('enabled',True)for n in p['notes']));p['enabled']=enable
                if enable:
                    for n in p['notes']:n['enabled']=True
            else:
                if not p.get('enabled',True):
                    for n in p['notes']:n['enabled']=False
                    p['enabled']=True
                n=p['notes'][j];n['enabled']=not n.get('enabled',True)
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
        self.composition_info.set(p.get('name','')+' · '+p.get('code','')+" · USD per unit: "+str(p.get('usd_rate',''))+(" · From the base; included data is preserved."if source=='base'else" · Edit using the New currencies list on the left."))
        self.clear_composition_previews()
        if j is None:return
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
        return 'Currency Studio\nVersion '+VERSION+'\n\nCreated by '+CREATOR+'\n\nCurrency authoring and ZIP builder for Cash Cleaner Simulator.\nShared pile reserve: up to 64 custom denominations.\nThe selected base ZIP determines the available capacity.'

    def about(self):messagebox.showinfo('About Currency Studio',self.about_text(),parent=self)

    def choose_base(self):
        p=filedialog.askopenfilename(title="Currency Framework base, 0.2.0+",filetypes=[("Currency Framework mod",'*.zip')])
        if p:self.base_path.set(p);self.guarded(self.load_base)
    def update_base_display(self,*args):
        value=self.base_path.get()
        if not value:self.base_display.set('');return
        path=Path(value).resolve()
        core=core_template(required=False)
        if core is not None and path==core.resolve():caption='Built-in core'
        elif path.is_relative_to((workspace()/'StudioImportCache').resolve()):caption='Combined ZIPs'
        else:caption=value
        self.base_display.set(caption)
    def resolve_import_conflict(self,existing,incoming,source):
        answer=messagebox.askyesnocancel('Choose currency version',existing['code']+' already has a different version in this project.\n\nUse the version from '+source.name+'?\n\nYes: use imported currency and reset its project edits and quest overrides.\nNo: keep the version and edits already in the project.\nCancel: stop this entire import.',parent=self)
        return 'cancel'if answer is None else'replace'if answer else'keep'
    def import_zips(self,paths=None):
        if paths is None:paths=filedialog.askopenfilenames(title='Import Currency Framework mod ZIPs',filetypes=[('Currency Framework mod','*.zip')])
        if not paths:return None
        self.store_currency();self.store_quests();base_path=self.base_path.get()
        if not base_path:
            core=core_template()
            base_path=str(core)
        def progress(text):self.status.set(text);self.update_idletasks()
        result=zip_import.merge(base_path,paths,workspace()/'StudioImportCache',self.resolve_import_conflict,reserved=self.currencies,progress=progress)
        if result is None:self.status.set('Import cancelled. Project contents kept.');return None
        base=base_info(result['zip'])
        for id in result['replaced']:
            self.base_selection.pop(id,None);self.base_edits.pop(id,None);self.story_choices.pop(id,None)
        # Commit once after every ZIP and conflict choice has succeeded.
        self.story_widgets={};self.editing_base=None;self.current=None;self.note_index=None
        self.base=base;self.base_path.set(result['zip']);self.loaded_base_path=str(Path(result['zip']).resolve())
        self.table.delete(*self.table.get_children());self.clear_note();self.editing_enabled(False)
        self.refresh_list();self.refresh_composition();self.refresh_quests();self.tabs.select(self.composition_tab)
        self.status.set('ZIPs imported: '+str(result['currencies'])+' base currencies, '+str(result['slots'])+' banknotes. Identical duplicates skipped: '+str(len(result['duplicates']))+'. Review ZIP contents, then Save project or Build ZIP.')
        return result
    def load_base(self,silent=False):
        path=str(Path(self.base_path.get()).resolve());base=base_info(path)
        if self.loaded_base_path is not None and self.loaded_base_path!=path:
            self.base_selection={};self.story_choices={};self.story_widgets={};self.base_edits={};self.editing_base=None
        self.base=base;self.loaded_base_path=path;self.refresh_composition();self.refresh_quests()
        if not silent:self.status.set("Base verified. Choose the currencies and banknotes in ZIP contents.")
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
            for var in self.vars.values():var.set('')
            self.clear_note();self.tabs.select(self.composition_tab);self.status.set("Currency removed from this project.")
        self.refresh_composition();self.refresh_quests()
    def refresh_list(self):
        self.list.delete(*self.list.get_children())
        for index,p in enumerate(self.currencies):self.list.insert('','end',iid=str(index),text=('[Game] 'if p.get('native')else'')+p['code']+'  ·  '+str(len(p['notes']))+" notes")
        if self.current is not None:self.list.selection_set(str(self.current));self.list.see(str(self.current))
    def select_currency(self,event=None):
        selected=self.list.selection()
        if selected:
            index=int(selected[0])
            if index!=self.current:self.store_currency();self.show_currency(index)
            self.tabs.select(self.currency_tab)
    def store_currency(self):
        p=self.editing_currency()
        if p is None:return
        self.store_note()
        for key in(('name','symbol','icon_image','credits')if self.editing_base else('id','code','name','symbol','icon_image','credits')):p[key]=self.vars[key].get().strip()
        try:p['usd_rate']=float(self.vars['usd_rate'].get().replace(',','.'))
        except ValueError:p['usd_rate']=0
    def show_currency(self,index):
        self.editing_base=None
        for key in('id','code'):self.identity_entries[key].state(['!disabled'])
        self.editing_enabled(True);self.current=index;self.note_index=None;p=self.currencies[index]
        for key in('id','code','name','symbol','icon_image','usd_rate','credits'):self.vars[key].set(str(p.get(key,'')))
        self.refresh_list();self.refresh_notes()
        if p['notes']:self.show_note(0)
        else:self.clear_note()
        self.update_native_controls()
    def clear_note(self):
        self.value_entry.state(['!disabled'])
        self.collectible.set(False);self.collectible_toggle.state(['!disabled'])
        for key in('value','front','back','uv_front','uv_back','atlas','uv_atlas','tape_color','ribbon_image'):self.vars[key].set('')
        self.vars['tape_donor'].set("Auto");self.no_uv.set(True);self.keep_native_uv.set(False);self.preview()
    def add_note(self):
        if self.editing_currency()is None:self.add_currency()
        self.store_note();p=self.editing_currency();notes=p['notes'];notes.append({'value':1 if not notes else max(n['value']for n in notes)+1,'no_uv':True})
        if self.editing_base and p['id']in self.base_selection:self.base_selection[p['id']].setdefault('denominations',[]).append('Object.Property.Denomination.'+p['code']+'.'+str(notes[-1]['value']))
        self.show_note(len(notes)-1)
    def remove_note(self):
        p=self.editing_currency()
        if p is None or self.note_index is None:return
        note=p['notes'][self.note_index]
        if note.get('base_tag'):
            pack=next(x for x in self.base_packs()if x['id']==p['id']);choice=copy.deepcopy(self.base_choice(pack));choice['denominations']=[t for t in choice['denominations']if t!=banknotes.key(note)];self.base_selection[p['id']]=choice
            self.status.set('Existing banknote excluded from ZIP contents. Its identity remains in the project.');return
        if self.editing_base and p['id']in self.base_selection:
            choice=self.base_selection[p['id']];tag=banknotes.key(note,'Object.Property.Denomination.'+p['code']);choice['denominations']=[t for t in choice.get('denominations',[])if t!=tag]
        del p['notes'][self.note_index];self.note_index=None;self.refresh_notes();self.clear_note()
    def store_note(self):
        p=self.editing_currency()
        if p is None or self.note_index is None:return
        n=p['notes'][self.note_index]
        previous=banknotes.key(n,'Object.Property.Denomination.'+p['code'])
        for key in('front','back','uv_front','uv_back','atlas','uv_atlas','tape_color','ribbon_image'):n[key]=self.vars[key].get().strip()
        try:n['value']=n['value']if n.get('base_tag')else int(self.vars['value'].get())
        except ValueError:n['value']=0
        if not n.get('base_tag'):n['collectible']=self.collectible.get()
        if self.editing_base and not n.get('base_tag')and p['id']in self.base_selection:
            choice=self.base_selection[p['id']];current=banknotes.key(n,'Object.Property.Denomination.'+p['code'])
            choice['denominations']=[current if t==previous else t for t in choice.get('denominations',[])]
        n['tape_donor']=''if self.vars['tape_donor'].get()=="Auto"else self.vars['tape_donor'].get();n['no_uv']=self.no_uv.get()
        from native_currencies import CATALOG
        n['keep_native_uv']=bool(p.get('native')and n['value']in CATALOG[p['code']]['values']and self.keep_native_uv.get()and not n['no_uv'])
    def show_note(self,index):
        self.note_index=index;n=self.editing_currency()['notes'][index]
        self.value_entry.state(['disabled']if n.get('base_tag')else['!disabled'])
        self.collectible.set(n.get('collectible',False));self.collectible_toggle.state(['disabled']if n.get('base_tag')else['!disabled'])
        for key in('value','front','back','uv_front','uv_back','atlas','uv_atlas','tape_color','ribbon_image'):self.vars[key].set(str(n.get(key,'')))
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
    def project(self):self.store_currency();self.store_quests();return {'schema_version':1,'currencies':copy.deepcopy(self.currencies),'base_selection':copy.deepcopy(self.base_selection),'base_edits':copy.deepcopy(self.base_edits),'story_quests':copy.deepcopy(self.story_choices)}
    def check(self):
        def run():
            self.store_currency();self.load_base(silent=True);p=self.project();result=validate_project(p,self.base);self.status.set('Validated: ZIP includes '+str(result['total_currencies'])+' currencies and '+str(result['slots'])+' denominations; '+str(result['slots'])+'/'+str(pile_capacity(self.base))+' pile slots used'+(' (over the reserve: alone, notes past the '+str(pile_capacity(self.base))+'th are not drawn in heaps; with NewCurrencyCore installed there is no limit)'if result.get('pile_overflow')else'')+'.');return p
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
                    for key in('front','back','uv_front','uv_back','atlas','uv_atlas','ribbon_image'):
                        if note.get(key)and Path(note[key]).is_file():
                            src=Path(note[key]);dest=assets/(sha(src)[:20]+src.suffix.lower())
                            if src.resolve()!=dest.resolve():shutil.copy2(src,dest)
                            note[key]=dest.relative_to(target.parent).as_posix()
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
            p=json.loads(Path(name).read_text(encoding='utf-8-sig'))
            if p.get('schema_version')!=1 or not isinstance(p.get('currencies'),list):raise ValueError("Invalid project format")
            if p.get('base_zip')and not Path(p['base_zip']).is_absolute():p['base_zip']=str((Path(name).parent/p['base_zip']).resolve())
            for currency in p['currencies']+list(p.get('base_edits',{}).values()):
                if currency.get('icon_image')and not Path(currency['icon_image']).is_absolute():currency['icon_image']=str((Path(name).parent/currency['icon_image']).resolve())
                for note in currency['notes']:
                    for key in('front','back','uv_front','uv_back','atlas','uv_atlas','ribbon_image'):
                        if note.get(key)and not Path(note[key]).is_absolute():note[key]=str((Path(name).parent/note[key]).resolve())
            self.currencies=p['currencies'];self.base_edits=p.get('base_edits',{});self.editing_base=None;self.base_selection=p.get('base_selection',{});self.story_choices=p.get('story_quests',{});self.story_widgets={};self.current=None;self.note_index=None;self.loaded_base_path=None
            for var,key in((self.base_path,'base_zip'),(self.output,'output'),(self.release,'release')):
                if p.get(key):var.set(p[key])
            self.refresh_list();self.table.delete(*self.table.get_children())
            if self.currencies:self.show_currency(0)
            else:self.editing_enabled(False)
            self.load_base(silent=True);self.tabs.select(self.composition_tab)
            self.status.set("Project opened: "+Path(name).name)
        self.guarded(run)
    def build_zip(self):
        if self._game_busy:return
        p=self.check()
        if p is None:return
        auto=self.auto_install.get();game=self.game_path.get();export=self.export_zip.get()
        if auto:
            try:self.require_game();game_install.require_closed()
            except Exception as e:messagebox.showerror('Installation',str(e),parent=self);return
        archive=self.base_path.get();output=self.output.get();release=self.release.get();self.tabs.select(self.build_tab);self.build_button.state(['disabled']);self.progress.start(12);self.log.delete('1.0','end')
        def worker():
            try:
                progress=lambda s:self.events.put(('progress',s))
                result=build(p,archive,output,release,progress,export_zip=export)
                if auto:
                    try:result['installation']=game_install.deploy(game,result['folder'],self.game_cache,progress)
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
                    else:self.status.set(data);self.log.insert('end',"Error: "+data+'\n');messagebox.showerror("Build failed",data,parent=self)
        except queue.Empty:pass
        self.after(100,self._events)

if __name__=='__main__':
    if any(arg in sys.argv for arg in('--build-project','--install-package','--clean-mod')):
        import studio_cli
        raise SystemExit(studio_cli.main())
    Studio().mainloop()
