"""Currency Studio build service: literal data, atlases, native tags and ZIP.

Never installs or starts the game. Builds are retained in the selected output
directory. A failed build leaves the existing ZIP and installed mod untouched.
"""
import copy,hashlib,json,math,re,shutil,subprocess,zipfile
from datetime import datetime
from pathlib import Path,PurePosixPath
from PIL import Image,ImageOps,ImageDraw
from currency_data import DataError,load_lua,validate_pack,dump_pack,quote,safe_relative,currency_tag,validate_series,validate_currency_identities
from studio_version import VERSION,PILE_CAPACITY
import story_data,story_assets,base_edit,frame_assets,native_currencies
import custom_frame_generation
import package_io
import banknotes,pile_assets
import coin_data,coin_assets,scanner_colors
from currency_icons import make_icon,validate_icon,FILENAME
from build_tools import tool,authoring_path

MOD='Binaries/Win64/ue4ss/Mods/CurrencyFramework'
TAGPAK='Content/Paks/~mods/CurrencyFrameworkTags_999_P.pak'
# Startup tags have their own file in Config/Tags, which the game reads together with the tag files of every other
# mod. The platform WindowsGameplayTags.ini written before replaced the same file of other mods (New Banknotes keeps
# its tags there); it is still read from older packages and from the core resources.
VIRTUAL='CashCleanerSimulator/Config/Tags/CurrencyFramework.ini'
LEGACY_VIRTUAL='CashCleanerSimulator/Config/Windows/WindowsGameplayTags.ini'
TAGS_HEADER='[/Script/GameplayTags.GameplayTagsList]'
SLOTS=PILE_CAPACITY
FRONT=(8,6,1016,436);BACK=(8,446,1016,876)
# SM_MoneyPack LOD0 ribbon UVs: wrapped U 627.25..967.5625, V 891..1004.
RIBBON=(627,891,968,1005)
LONG_PAPER_EDGE=(8,960,584,1020)
DEFAULT_RIBBON_BASE='#F6EDBB'
DEFAULT_STOCK_STRAP=Path(__file__).resolve().parent/'RibbonTemplate/BaseGameStrap.png'
DONORS={5:'GBP.5',10:'USD.10',20:'USD.20',50:'USD.50',100:'USD.100'}
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def read_tags(repak,pak):
    """The tag declarations of a tags pak: the Config/Tags file, else the platform file of older packages."""
    for name in(VIRTUAL,LEGACY_VIRTUAL):
        r=subprocess.run([str(repak),'get',str(pak),name],capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if r.returncode==0:return r.stdout.decode('utf-16')if r.stdout.startswith((b'\xff\xfe',b'\xfe\xff'))else r.stdout.decode('utf-8-sig')
    raise DataError('Cannot read currency tags from '+Path(pak).name)

def tag_entries(config):
    """(tag, declaration line) of each declared tag, in file order."""
    out=[]
    for line in config.splitlines():
        m=re.search(r'\bTag\s*=\s*"([^"]+)"',line)
        if m and line.lstrip().startswith(('+GameplayTagList','GameplayTagList')):out.append((m[1],line))
    return out

def tags_file(entries):
    """A Config/Tags file declaring these tags (their comments kept)."""
    rows=[TAGS_HEADER]
    for tag,line in entries:
        comment=re.search(r'DevComment\s*=\s*"([^"]*)"',line)
        rows.append('GameplayTagList=(Tag="'+tag+'",DevComment="'+(comment[1]if comment else'Currency Framework')+'")')
    return '\n'.join(rows)+'\n'

def base_info(archive):
    with package_io.open_package(archive)as z:
        if z.testzip():raise DataError("The base ZIP is damaged")
        if MOD+'/Scripts/CFQuests.lua'not in z.namelist():raise DataError("Choose a base version 0.2.0 or later with quest generation support")
        manifest=json.loads(z.read('CurrencyFramework-manifest.json'))
        entries={r['path']:r for r in manifest['files']}
        for name in z.namelist():
            p=PurePosixPath(name)
            if p.is_absolute()or '..'in p.parts or '\\'in name or ':'in name:raise DataError("Unsafe path in ZIP")
            if name.endswith('/'):continue
            if name=='CurrencyFramework-manifest.json':continue
            row=entries.get(name)
            if row is None or hashlib.sha256(z.read(name)).hexdigest()!=row['sha256']:raise DataError("Base contents do not match the manifest: "+name)
        if any(n not in z.namelist()for n in entries):raise DataError("The base ZIP is missing files listed in its manifest")
        ids=load_lua(z.read(MOD+'/CurrencyPacks/packs.lua').decode('utf-8-sig'))
        if ids=={}:ids=[]
        if not isinstance(ids,list):raise DataError("Invalid base currency list")
        packs=[]
        for id in ids:
            if not re.fullmatch(r'[A-Za-z0-9_\-]+',str(id)):raise DataError("Invalid ID in the base ZIP")
            p=validate_pack(load_lua(z.read(MOD+'/CurrencyPacks/'+id+'/currency.lua').decode('utf-8-sig')))
            scanner_colors.migrate(p)
            if p['id']!=id:raise DataError("Folder ID does not match the currency definition")
            for note in p['denominations']:
                for key in('texture','uv'):z.getinfo(MOD+'/CurrencyPacks/'+id+'/'+safe_relative(note[key]))
            for coin in p.get('coins',[]):
                for key in('texture','roll_markings','source_front','source_back','source_rim','normal','normal_preview','height_preview','source_height_map','source_normal_map','source_height_front','source_height_back'):
                    if coin.get(key):z.getinfo(MOD+'/CurrencyPacks/'+id+'/'+safe_relative(coin[key]))
            z.getinfo(MOD+'/CurrencyPacks/'+id+'/'+p['fake_uv']);packs.append(p)
            if p.get('icon'):z.getinfo(MOD+'/CurrencyPacks/'+id+'/'+safe_relative(p['icon']))
    validate_currency_identities(packs)
    capacity=manifest.get('pile_capacity',32)
    if isinstance(capacity,bool)or not isinstance(capacity,int)or capacity<1:raise DataError('Invalid pile capacity in the base manifest')
    return {'version':manifest['version'],'packs':packs,'slots':sum(banknotes.slot_count(p['denominations'])for p in packs),'pile_capacity':capacity,'pile_capacity_limit':manifest.get('pile_capacity_limit',capacity),'pile_reserve_mode':manifest.get('pile_reserve_mode','fixed'),'story_support':manifest.get('story_support',False)and MOD+'/Scripts/CFStory.lua'in entries,'sha256':package_io.fingerprint(archive)}

def pile_capacity(base):
    # Authoring limit is independent of the complete startup palette coverage.
    return SLOTS

def _image(path,label):
    p=Path(path or'')
    if not path or not p.is_file():raise DataError("Choose an image: "+label)
    try:
        with Image.open(p)as im:im.verify()
    except Exception as e:raise DataError("Cannot read image "+label+': '+str(e))
    return p

def selected_base(project,base):
    selections=project.get('base_selection',{})
    if not isinstance(selections,dict):raise DataError("Invalid base contents selection")
    known={p['id']for p in base['packs']}
    edits=project.get('base_edits',{})
    if not isinstance(edits,dict)or set(edits)-known:raise DataError('Currency edits belong to another base ZIP')
    if set(selections)-known:raise DataError("This selection belongs to another base ZIP. Review the ZIP contents.")
    result=[]
    for original in base['packs']:
        pack=base_edit.expanded(original,edits.get(original['id']))
        choice=selections.get(original['id'],{})
        if not isinstance(choice,dict)or not isinstance(choice.get('enabled',True),bool):raise DataError("Invalid base currency selection")
        tags=[banknotes.key(d)for d in pack['denominations']]
        selected=choice.get('denominations',tags)
        if not isinstance(selected,list)or any(not isinstance(t,str)for t in selected)or len(set(selected))!=len(selected)or set(selected)-set(tags):raise DataError("Invalid denomination selection for "+original['code'])
        if not choice.get('enabled',True):continue
        pack['denominations']=[d for d in pack['denominations']if banknotes.key(d)in selected]
        edit=edits.get(original['id'])
        if edit:
            enabled={banknotes.key(n,pack['tag'])for n in edit['notes']if n.get('enabled',True)}
            pack['denominations']=[d for d in pack['denominations']if banknotes.key(d)in enabled]
        coin_rows=edit['coins']if edit is not None and 'coins'in edit else pack.get('coins',[])
        coin_rows=coin_data.selected(coin_rows,choice.get('coins'))
        if edit is not None and 'coins'in edit:pack['_coin_drafts']=coin_rows
        else:pack['coins']=coin_rows
        if not pack['denominations']and not coin_rows:continue
        values={d['value']for d in pack['denominations']}
        pack['pack_tapes']={n:t for n,t in pack.get('pack_tapes',{}).items()if n in values}
        result.append(pack)
    return result

def selected_new(project):
    currencies=project.get('currencies',[])
    if not isinstance(currencies,list):raise DataError("Invalid new currency list")
    result=[]
    for original in currencies:
        if not isinstance(original,dict)or not isinstance(original.get('enabled',True),bool):raise DataError("Invalid new currency selection")
        notes=original.get('notes',[])
        if not isinstance(notes,list):raise DataError("Invalid banknote list")
        if any(not isinstance(n,dict)or not isinstance(n.get('enabled',True),bool)for n in notes):raise DataError("Invalid banknote selection")
        if not original.get('enabled',True):continue
        pack=copy.deepcopy(original);pack['notes']=[copy.deepcopy(n)for n in notes if n.get('enabled',True)]
        scanner_colors.normalize_notes(pack['notes'])
        if pack['notes']or any(c.get('enabled',True)for c in pack.get('coins',[])):result.append(pack)
    return result

def composition_summary(project,base):
    kept=selected_base(project,base);new=selected_new(project)
    base_notes=sum(len(p['denominations'])for p in kept);new_notes=sum(len(p['notes'])for p in new)
    return {'currencies':len(new),'denominations':new_notes,'base_currencies':len(kept),'base_denominations':base_notes,
            'coins':sum(len(p.get('_coin_drafts',p.get('coins',[])))for p in kept)+sum(len([c for c in p.get('coins',[])if c.get('enabled',True)])for p in new),
            'total_currencies':len(kept)+len(new),'slots':sum(banknotes.slot_count(p['denominations'])for p in kept)+sum(banknotes.slot_count(p['notes'])for p in new)}

def strap_image(note):
    if not isinstance(note.get('use_base_game_strap',False),bool):
        raise DataError('Use base-game strap texture must be a boolean')
    if note.get('use_base_game_strap'):
        path=note.get('base_game_strap_image') or str(DEFAULT_STOCK_STRAP)
        if not Path(path).is_file():raise DataError('The bundled stock strap is missing. Extract the complete Studio distribution.')
        return path
    return note.get('ribbon_image')

def validate_art(note):
    strap=strap_image(note)
    if strap:
        path=_image(strap,'ribbon artwork')
        if note.get('use_base_game_strap'):
            with Image.open(path)as mask:
                if mask.format!='PNG' or mask.size!=(341,114):
                    raise DataError('The base-game strap PNG must be 341 × 114 pixels.')
    if note.get('atlas'):
        with Image.open(_image(note['atlas'],'prepared atlas'))as im:
            if im.size!=(1024,1024)or im.mode!='RGB':raise DataError('A prepared atlas must be a 1024×1024 RGB PNG')
    else:_image(note.get('front'),'front');_image(note.get('back'),'back')
    if not note.get('no_uv',True)and not note.get('keep_native_uv',False):
        if note.get('uv_atlas'):
            with Image.open(_image(note['uv_atlas'],'prepared UV atlas'))as im:
                if im.size!=(1024,1024)or im.mode!='RGB':raise DataError('A prepared UV atlas must be a 1024×1024 RGB PNG')
        else:_image(note.get('uv_front'),'Front UV');_image(note.get('uv_back'),'Back UV')

def validate_project(project,base):
    if project.get('schema_version')!=1:raise DataError("Unsupported project version")
    currencies=selected_new(project);summary=composition_summary(project,base)
    included={p['id']:p for p in selected_base(project,base)}
    validate_currency_identities(list(included.values())+currencies)
    for id,edit in project.get('base_edits',{}).items():
        if id not in included:continue
        if edit.get('coin_roll_image')and included[id].get('_coin_drafts',included[id].get('coins',[])):
            import coin_roll_artwork
            coin_roll_artwork.load(edit['coin_roll_image'])
        validate_icon(edit.get('icon_image'))
        if 'coins'in edit:coin_data.validate(included[id]['_coin_drafts'],included[id]['code'])
        tags={banknotes.key(d)for d in included[id]['denominations']}
        for note in edit['notes']:
            if banknotes.key(note,included[id]['tag'])not in tags:continue
            if note.get('keep_native_uv')and(not included[id].get('native')or note['value']not in native_currencies.CATALOG[included[id]['code']]['values']):raise DataError('Native UV can only be kept for existing game banknotes')
            validate_art(note)
    if not summary['slots']and not summary['coins']:raise DataError('Include at least one banknote or coin.')
    if summary['coins']>coin_data.MAX_COINS:raise DataError(f'A package supports at most {coin_data.MAX_COINS} authored coin designs.')
    choices=project.get('story_quests',{})
    if not isinstance(choices,dict):raise DataError('Invalid story quest settings')
    known={p['id']for p in base['packs']}|{p.get('id','')for p in project.get('currencies',[])}
    if set(choices)-known:raise DataError('Story quest settings refer to another base/project')
    for choice in choices.values():story_data.settings(choice)
    story_total=0
    for p in selected_base(project,base)+currencies:story_total+=len(story_data.plan(p,choices.get(p['id'])))
    summary['story_quests']=story_total
    if story_total and not base.get('story_support',False):raise DataError('Story quests require a Currency Framework 0.3.0 or newer base')
    ids={p['id'].casefold()for p in base['packs']}
    for p in currencies:
        validate_icon(p.get('icon_image'))
        scanner_colors.background(p)
        if p.get('coin_roll_image')and any(c.get('enabled',True)for c in p.get('coins',[])):
            import coin_roll_artwork
            coin_roll_artwork.load(p['coin_roll_image'])
        coins=coin_data.validate([c for c in p.get('coins',[])if c.get('enabled',True)],p.get('code',''))
        if p.get('id','').casefold()in ids:raise DataError("Pack ID already exists in the base/project: "+p.get('id',''))
        ids.add(p.get('id','').casefold());validate_series(p)
        ds=sorted(p.get('notes',[]),key=banknotes.identity);rows=[]
        tapes={}
        for n in ds:
            if n.get('keep_native_uv')and(not p.get('native')or n.get('value')not in native_currencies.CATALOG[p['code']]['values']):raise DataError('Provide UV images for new denominations; native UV only exists for game banknotes')
            value=n.get('value');rows.append({'value':value,'tag':currency_tag(p)+'.'+str(value),'collectible':n.get('collectible',False),'texture':'Textures/B.png','uv':'Textures/U.png'})
            scanner_colors.copy(n,rows[-1])
            validate_art(n)
            donor=n.get('tape_donor')or DONORS.get(value,'USD.10')
            entry=tape_settings(n,donor)
            tapes[value]=entry
        pack={'schema_version':1,'id':p.get('id',''),'code':p.get('code',''),'native':p.get('native',False),'name':p.get('name',''),'symbol':p.get('symbol',''),'usd_rate':p.get('usd_rate',0),'tag':currency_tag(p),'denominations':rows,'pack_tapes':tapes,'fake_uv':'Textures/Fake.png'}
        if not rows and coins:
            c=coins[0];n=coin_data.minor(c)
            import coin_artwork
            pack['coins']=[dict(c,mesh=coin_artwork.catalogue()[c['shape']]['asset'],tag=coin_data.tag(p.get('code',''),c,pack['tag']),minor_units=n,value=n//100,sub_value=n%100,texture='CoinTextures/A.png',roll_markings='CoinTextures/R.png',source_front='CoinTextures/F.png',source_back='CoinTextures/B.png')]
        validate_pack(pack)
    limit=pile_capacity(base)
    if summary['slots']>limit:raise DataError('A package supports at most '+str(limit)+' enabled denomination slots; selected '+str(summary['slots'])+'. Exclude currencies or banknotes.')
    summary.update(pile_capacity=128,coin_pile_capacity=128,pile_capacity_limit=limit,pile_reserve_mode='runtime-library')
    return summary

def linear_color(color):
    if not re.fullmatch(r'#[0-9a-fA-F]{6}',str(color)):raise DataError("Ribbon color must use #RRGGBB")
    result={}
    for i,key in enumerate(('R','G','B')):
        v=int(color[1+i*2:3+i*2],16)/255
        result[key]=v/12.92 if v<=.04045 else((v+.055)/1.055)**2.4
    return {**result,'A':1.0}

def tape_settings(note, donor):
    tape={'tag':'Object.Property.Denomination.'+donor}
    for field,key in (('tape_color','color'),('tape_base_color','base_color')):
        if note.get(field):
            tape[key]=linear_color(note[field])
    return tape

def _paste(atlas,path,box):
    with Image.open(path)as im:
        im=ImageOps.exif_transpose(im).convert('RGB').resize((box[2]-box[0],box[3]-box[1]),Image.Resampling.LANCZOS)
        atlas.paste(im,box[:2])

def make_atlases(note,bc,uv):
    if note.get('atlas'):shutil.copy2(note['atlas'],bc)
    else:
        atlas=Image.new('RGB',(1024,1024),'#fffdf8');_paste(atlas,note['front'],FRONT);_paste(atlas,note['back'],BACK)
        # Paper edges come from the supplied banknote artwork.
        with Image.open(note['front'])as raw:
            raw=ImageOps.exif_transpose(raw).convert('RGB');edge=raw.crop((0,0,raw.width,min(raw.height,7)))
            for box in((8,884,296,954),LONG_PAPER_EDGE,(586,928,1018,972)):
                # The stack mesh reads the long edge in the opposite U direction from the face.
                sample=ImageOps.mirror(edge) if box==LONG_PAPER_EDGE else edge
                tile=sample.resize((box[2]-box[0],box[3]-box[1]),Image.Resampling.LANCZOS);draw=ImageDraw.Draw(tile)
                for y in range(1,tile.height,4):draw.line((0,y,tile.width,y),fill='#9e9b8e')
                atlas.paste(tile,box[:2])
        atlas.save(bc)
    strap=strap_image(note)
    if strap:
        with Image.open(bc)as source:atlas=source.convert('RGB')
        with Image.open(strap)as source:
            if note.get('use_base_game_strap'):
                mask=source.convert('RGB')
                if mask.size!=(341,114):raise DataError('The base-game strap PNG must be 341 × 114 pixels.')
            else:
                image=ImageOps.exif_transpose(source).convert('RGBA')
                paper=Image.new('RGBA',image.size,'white');paper.alpha_composite(image)
                mask=ImageOps.grayscale(paper).convert('RGB').resize((RIBBON[2]-RIBBON[0],RIBBON[3]-RIBBON[1]),Image.Resampling.LANCZOS)
        atlas.paste(mask,RIBBON[:2]);atlas.save(bc)
    if note.get('no_uv',True)or note.get('keep_native_uv',False):Image.new('RGB',(1024,1024),'black').save(uv)
    elif note.get('uv_atlas'):shutil.copy2(note['uv_atlas'],uv)
    else:
        atlas=Image.new('RGB',(1024,1024),'black');_paste(atlas,note['uv_front'],FRONT);_paste(atlas,note['uv_back'],BACK);atlas.save(uv)

def build(project,base_zip,output,release_name='CurrencyFramework-Custom',progress=lambda s:None,export_zip=True,*,project_pack_id=None):
    drafts=project.get('currencies',[])+list(project.get('base_edits',{}).values())
    if any('scanner_background' in draft for draft in drafts):
        project=copy.deepcopy(project)
        for draft in project.get('currencies',[])+list(project.get('base_edits',{}).values()):
            scanner_colors.migrate(draft)
    base=base_info(base_zip);summary=validate_project(project,base)
    name_pattern=r'[A-Za-z0-9_. \-]+' if project_pack_id is not None else r'[A-Za-z0-9_.\-]+'
    if not re.fullmatch(name_pattern,release_name):raise DataError("Invalid build name.")
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=True)
    work=output/'BuildHistory'/(datetime.now().strftime('%Y%m%d-%H%M%S-%f'));stage=work/'Package';stage.mkdir(parents=True)
    (work/'project.json').write_text(json.dumps(project,ensure_ascii=False,indent=2),encoding='utf-8')
    try:
        progress("Checking the base and preparing files")
        with package_io.open_package(base_zip)as z:
            for entry in z.infolist():
                if not authoring_path(entry.filename):z.extract(entry,stage)
        # Stage the runtime as a unit. The base archive may contain older scripts
        # with the same names or lack newer modules entirely.
        from build_tools import runtime_scripts
        runtime=stage/MOD/'Scripts';runtime.mkdir(parents=True,exist_ok=True)
        for obsolete in ('CFMeshArrayConfig.lua','mesh-array-materials.lua'):
            (runtime/obsolete).unlink(missing_ok=True)
            (stage/MOD/obsolete).unlink(missing_ok=True)
        for script in runtime_scripts():
            shutil.copy2(script,runtime/script.name)
        # Only the final enabled denomination identities consume a renderer slot.
        # The same tag's ordinary/collectible artwork shares that slot. Bake once
        # here; runtime CF code and native composition processing stay unchanged.
        for old in (stage/'Content/Paks/~mods').glob('CurrencyFramework*'):
            if old.is_file()and old.name.startswith(('CurrencyFrameworkVisuals_','CurrencyFrameworkCoins_'))and old.suffix in('.pak','.utoc','.ucas'):old.unlink()
        for asset in pile_assets.build(summary['pile_capacity'],work/'PileAssets',tool('retoc.exe'),progress):
            shutil.copy2(asset,stage/'Content/Paks/~mods'/asset.name)
        root=stage/MOD/'CurrencyPacks';all_packs=selected_base(project,base);ids=[p['id']for p in all_packs]
        selected_by_id={p['id']:p for p in all_packs}
        for original in base['packs']:
            dest=(root/original['id']).resolve()
            if dest.parent!=root.resolve():raise DataError("Unsafe base pack path")
            kept=selected_by_id.get(original['id'])
            if kept is None:
                # Remove only the copy inside THIS build's generated Package.
                if not dest.is_relative_to(stage.resolve()):raise DataError("Path is outside this build")
                shutil.rmtree(dest);continue
            edit=project.get('base_edits',{}).get(original['id'])
            if edit:
                rows={banknotes.key(d):d for d in kept['denominations']}
                for note in edit['notes']:
                    row=rows.get(banknotes.key(note,kept['tag']))
                    if row:
                        bc=dest/row['texture'];uv=dest/row['uv'];bc.parent.mkdir(parents=True,exist_ok=True);uv.parent.mkdir(parents=True,exist_ok=True)
                        make_atlases(note,bc,uv)
                (dest/'currency.lua').write_text(dump_pack(kept),encoding='utf-8')
                if edit.get('credits'):(dest/'SOURCES.txt').write_text(edit['credits'],encoding='utf-8')
            if kept['denominations']!=original['denominations']:
                (dest/'currency.lua').write_text(dump_pack(kept),encoding='utf-8')
                def references(p):return {p['fake_uv']}|{d[k]for d in p['denominations']for k in('texture','uv')}
                for name in references(original)-references(kept):
                    path=(dest/safe_relative(name)).resolve()
                    if not path.is_relative_to(dest):raise DataError("Image path is outside the pack")
                    path.unlink()
            coin_edit={**edit,'coins':kept.pop('_coin_drafts')}if '_coin_drafts'in kept else edit
            kept['coins']=coin_assets.stage(kept,coin_edit,dest)
            import coin_roll_artwork
            coin_roll_artwork.stage_currency(kept,edit,dest)
            def coin_refs(pack):return {v for c in pack.get('coins',[])for k,v in c.items()if isinstance(v,str)and(k.startswith('source_')or k in('texture','normal','normal_preview','height_preview','roll_markings'))}|{pack[k]for k in('coin_roll_markings','source_coin_roll_image')if pack.get('coins')and pack.get(k)}
            for name in coin_refs(original)-coin_refs(kept):
                path=(dest/safe_relative(name)).resolve()
                if not path.is_relative_to(dest):raise DataError('Coin image path is outside the pack')
                if path.is_file():path.unlink()
            (dest/'currency.lua').write_text(dump_pack(kept),encoding='utf-8')
        for p in selected_new(project):
            progress("Preparing banknotes: "+p['code']);dest=root/p['id'];textures=dest/'Textures';textures.mkdir(parents=True)
            pack={'schema_version':1,**{k:p[k]for k in('id','code','name','symbol','usd_rate')},'tag':currency_tag(p),'denominations':[],'pack_tapes':{},'fake_uv':'Textures/Fake_NoUV.png'}
            if p.get('native'):pack['native']=True
            for note in sorted(p['notes'],key=banknotes.identity):
                n=note['value'];name=p['code']+'_'+banknotes.stem(n,note.get('collectible',False));bc=textures/(name+'_BC.png');uv=textures/(name+'_UV.png')
                make_atlases(note,bc,uv)
                row={'value':n,'tag':pack['tag']+'.'+str(n),'texture':'Textures/'+bc.name,'uv':'Textures/'+uv.name}
                if note.get('collectible'):row['collectible']=True
                if note.get('use_base_game_strap'):row['use_base_game_strap']=True
                elif note.get('ribbon_image')or note.get('custom_ribbon'):row['custom_ribbon']=True
                if pack.get('native')and note.get('keep_native_uv'):row['keep_native_uv']=True
                scanner_colors.copy(note,row)
                pack['denominations'].append(row)
                native_donor=p['code']+'.'+str(n) if (pack.get('native') and note.get('tape_base_color')
                    and not note.get('tape_color') and n in native_currencies.CATALOG[p['code']]['values']) else None
                tape=tape_settings(note,note.get('tape_donor')or native_donor or DONORS.get(n,'USD.10'))
                if note.get('collectible'):row['tape']=tape
                elif not pack.get('native')or note.get('tape_donor')or 'color' in tape or 'base_color' in tape:pack['pack_tapes'][n]=tape
            Image.new('RGB',(1024,1024),'black').save(textures/'Fake_NoUV.png')
            pack['coins']=coin_assets.stage(pack,p,dest)
            import coin_roll_artwork
            coin_roll_artwork.stage_currency(pack,p,dest)
            (dest/'currency.lua').write_text(dump_pack(pack),encoding='utf-8')
            (dest/'SOURCES.txt').write_text(p.get('credits',"Image sources are provided by the pack author."),encoding='utf-8')
            ids.append(p['id']);all_packs.append(pack)
        for old in(stage/'Content/Paks/~mods').glob('CurrencyFrameworkCoins_*'):
            if old.is_file()and old.name.startswith(('CurrencyFrameworkVisuals_','CurrencyFrameworkCoins_'))and old.suffix in('.pak','.utoc','.ucas'):old.unlink()
        for resource in coin_assets.build(all_packs,work/'CoinAssets',tool('retoc.exe'),progress):shutil.copy2(resource,stage/'Content/Paks/~mods'/resource.name)
        custom_regular_frames, custom_groups = custom_frame_generation.stage_artwork(stage/MOD, project, all_packs, selected_by_id)
        for p in all_packs:
            dest=root/p['id']
            draft=project.get('base_edits',{}).get(p['id'])
            if draft is None:draft=next((c for c in project.get('currencies',[])if c['id']==p['id']),None)
            # Existing custom icons survive imports. A blank edited field means auto.
            if draft is not None or not p.get('icon'):
                make_icon(p['symbol'],dest/FILENAME,(draft or{}).get('icon_image',''))
                p['icon']=FILENAME
            choice=story_data.settings(project.get('story_quests',{}).get(p['id'],p.get('story_quests')))
            p['story_quests']=story_data.darknet_clients.stage(choice,dest)
            (dest/'currency.lua').write_text(dump_pack(p),encoding='utf-8')
            rows=story_data.plan(p)
            if rows:(dest/'story.lua').write_text(story_data.dump_plan(rows),encoding='utf-8')
            elif (dest/'story.lua').exists():(dest/'story.lua').unlink()
        (root/'packs.lua').write_text('return {'+','.join(map(quote,ids))+'}\n',encoding='utf-8')
        for folder in root.iterdir():
            if folder.is_dir()and folder.name not in ids:
                assert folder.resolve().parent==root.resolve()
                shutil.rmtree(folder)
        for suffix in('.pak','.utoc','.ucas'):
            old=stage/'Content/Paks/~mods'/(frame_assets.PREFIX+suffix)
            if old.exists():old.unlink()
        framed_packs = [pack for pack in all_packs if not pack.get('frames_disabled')]
        for resource in frame_assets.build(framed_packs,work/'FrameAssets',tool('retoc.exe'),progress,custom_regular_frames=custom_regular_frames,custom_groups=custom_groups):shutil.copy2(resource,stage/'Content/Paks/~mods'/resource.name)
        for suffix in('.pak','.utoc','.ucas'):
            old=stage/'Content/Paks/~mods'/(story_assets.PREFIX+suffix)
            if old.exists():old.unlink()
        for resource in story_assets.build(all_packs,work/'StoryAssets',tool('retoc.exe'),progress):shutil.copy2(resource,stage/'Content/Paks/~mods'/resource.name)
        progress("Registering currency tags for game startup")
        repak=tool('repak.exe')
        config=read_tags(repak,stage/TAGPAK)
        original_tags={p['tag']for p in base['packs']}|{d['tag']for p in base['packs']for d in p['denominations']+p.get('coins',[])}
        included_tags={p['tag']for p in all_packs}|{d['tag']for p in all_packs for d in p['denominations']+p.get('coins',[])}
        removed_tags=original_tags-included_tags
        # Keep historical chapter tags for included currencies so saves retain
        # their identities when a chain is shortened or disabled.
        entries=[]
        for tag,line in tag_entries(config):
            owned_story=tag.startswith('Quest.Specific.Side.CurrencyFramework.')
            removed_story=owned_story and not any(tag.startswith('Quest.Specific.Side.CurrencyFramework.P'+hashlib.sha256(p['id'].casefold().encode()).hexdigest()[:32]+'.')for p in all_packs)
            if tag in removed_tags or removed_story:continue
            entries.append((tag,line))
        declared={tag for tag,_ in entries}
        for p in all_packs:
            for tag in[p['tag']]+[d['tag']for d in p['denominations']+p.get('coins',[])]+[s['tag']for s in story_data.plan(p)]:
                if tag not in declared:entries.append((tag,'DevComment="Currency Framework"'));declared.add(tag)
        # The new pak has only the Config/Tags file: the platform file of an older base is not carried over.
        tagstage=work/'TagsInput';target=tagstage/VIRTUAL;target.parent.mkdir(parents=True);target.write_text(tags_file(entries),encoding='utf-8')
        subprocess.run([str(repak),'pack',str(tagstage),str(stage/TAGPAK)],capture_output=True,check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        progress("Checking atlases and building ZIP")
        manifest=stage/'CurrencyFramework-manifest.json'
        files=[p for p in stage.rglob('*')if p.is_file()and p!=manifest]
        for p in files:
            if authoring_path(p.relative_to(stage)):raise DataError('Authoring tools must not be included in a mod ZIP')
            if any(x in p.relative_to(stage).parts for x in('Diagnostics','TestScripts','History','__pycache__')):raise DataError("Diagnostic files were included in the build")
        report={'version':base['version']+'-custom','built_with':'Currency Studio '+VERSION,'pile_capacity':summary['pile_capacity'],'pile_capacity_limit':summary['pile_capacity_limit'],'pile_reserve_mode':'runtime-library','pile_library_step':4,'pile_library_maximum':128,'story_support':base.get('story_support',False),'collection_frames':True,'story_quests':summary['story_quests'],'composition':[{'id':p['id'],'code':p['code'],'denominations':[d['value']for d in p['denominations']],'story_quests':len(story_data.plan(p))}for p in all_packs],
                'validation':'Data, image layout, tags and ZIP integrity; not an in-game test','files':[{'path':p.relative_to(stage).as_posix(),'sha256':sha(p),'bytes':p.stat().st_size}for p in sorted(files)]}
        report.update(coin_support=True,coin_pile_capacity=128)
        for row,p in zip(report['composition'],all_packs):row['coins']=[d['minor_units']for d in p.get('coins',[])]
        manifest.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        if project_pack_id is not None:
            from modular_exports import export_project
            archive=export_project(stage,output/(release_name+'.zip'),project_pack_id,progress,display_name=release_name)
            result={'zip':str(archive),'sha256':sha(archive),'base_sha256':base['sha256'],**summary,'game_tested':False,'history':str(work)}
            (work/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
            progress('Done: '+archive.name)
            return result
        folder=(output/release_name).resolve()
        if folder.parent!=output or package_io.linked(folder):raise DataError('Unsafe output package folder')
        if folder.exists():
            if not(folder/package_io.MANIFEST).is_file():raise DataError('The output folder exists and is not a Currency Studio package. Choose another build name.')
            shutil.move(str(folder),str(work/'previous-release-folder'))
        shutil.copytree(stage,folder)
        for row in report['files']:
            if sha(folder/row['path'])!=row['sha256']:raise DataError('Published folder verification failed: '+row['path'])
        if not export_zip:
            result={'folder':str(folder),'zip':None,'sha256':package_io.fingerprint(folder),'base_sha256':base['sha256'],**summary,'game_tested':False,'history':str(work)}
            (work/'result.json').write_text(json.dumps(result,indent=2));progress('Done: '+str(folder));return result
        pending=work/(release_name+'.zip')
        with zipfile.ZipFile(pending,'w',zipfile.ZIP_DEFLATED,compresslevel=6)as z:
            for p in files+[manifest]:z.write(p,p.relative_to(stage).as_posix())
        with zipfile.ZipFile(pending)as z:
            if z.testzip():raise DataError("ZIP integrity check failed")
            for row in report['files']:
                if hashlib.sha256(z.read(row['path'])).hexdigest()!=row['sha256']:raise DataError("Checksum mismatch: "+row['path'])
        archive=output/(release_name+'.zip')
        if archive.exists():shutil.copy2(archive,work/'previous-release.zip')
        shutil.copy2(pending,archive)
        result={'folder':str(folder),'zip':str(archive),'sha256':sha(archive),'base_sha256':base['sha256'],**summary,'game_tested':False,'history':str(work)}
        (work/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');progress("Done: "+archive.name);return result
    except Exception as e:
        (work/'failure.txt').write_text(str(e),encoding='utf-8');raise
