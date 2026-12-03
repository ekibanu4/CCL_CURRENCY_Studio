import package_io
"""Merge verified currency-pack ZIPs into an immutable authoring base.

Shared runtime/tools come only from the selected base. Imported pack files are
copied byte-for-byte; the normal builder later regenerates shared story assets.
Conflict resolution completes before creating a combined archive.
"""
import copy,hashlib,json,re,subprocess,zipfile
from datetime import datetime
from pathlib import Path
from builder import base_info,MOD,TAGPAK,VIRTUAL,sha,read_tags,tag_entries,tags_file
from currency_data import DataError,quote
from build_tools import tool,authoring_path

MANIFEST='CurrencyFramework-manifest.json'

def _source(path):
 path=Path(path).resolve()
 try:
  info=base_info(path)
  with package_io.open_package(path)as z:
   names=[n for n in z.namelist()if not n.endswith('/')]
   if len({n.casefold()for n in names})!=len(names):raise DataError('Duplicate file paths in ZIP')
   manifest=json.loads(z.read(MANIFEST));entries={r['path']:r for r in manifest['files']}
   if len(entries)!=len(manifest['files']):raise DataError('Duplicate manifest entries')
   packs=[];seen={k:set()for k in('id','code','tag')}
   for pack in info['packs']:
    for key,values in seen.items():
     if pack[key].casefold()in values:raise DataError('Duplicate currency '+key+' in this ZIP')
     values.add(pack[key].casefold())
    prefix=MOD+'/CurrencyPacks/'+pack['id']+'/'
    files={n:entries[n]['sha256']for n in names if n.startswith(prefix)}
    if any(part in('Diagnostics','TestScripts','History','__pycache__')for name in files for part in Path(name).parts):raise DataError('Diagnostic files found inside a currency pack')
    packs.append({'pack':pack,'files':files,'source':path})
   return {'path':path,'info':info,'manifest':manifest,'packs':packs}
 except (DataError,KeyError,ValueError,OSError,zipfile.BadZipFile)as e:raise DataError(path.name+': '+str(e))from e

def merge(base_zip,archives,output,resolve=None,reserved=(),progress=lambda text:None):
 """Resolve differing variants with callback -> keep/replace/cancel; None aborts.

 Duplicate identical packs are skipped. Incompatible IDs/codes/tags are errors.
 The caller's project and source archives are never changed.
 """
 sources=[_source(base_zip)]+[_source(p)for p in archives]
 if len(sources)<2:raise DataError('Choose at least one mod ZIP to import')
 base=sources[0];chosen=[];duplicates=[];kept=[];replaced=[];added=[]
 for source in sources:
  progress('Reading currencies: '+source['path'].name)
  for incoming in source['packs']:
   p=incoming['pack']
   if source is not base:
    for draft in reserved:
     if p['id'].casefold()==draft.get('id','').casefold()or p['code'].casefold()==draft.get('code','').casefold():raise DataError(p['code']+': ID or code is already used by a new currency in this project. Rename that new currency or import into a new package.')
   matches=[(i,row)for i,row in enumerate(chosen)if any(row['pack'][key].casefold()==p[key].casefold()for key in('id','code','tag'))]
   if not matches:
    chosen.append(incoming)
    if source is not base:added.append(p['id'])
    continue
   i,existing=matches[0];old=existing['pack']
   if len(matches)>1 or any(old[k]!=p[k]for k in('id','code','tag')):raise DataError(p['code']+': conflicting currency ID, code or tag in '+source['path'].name+'. Existing: '+old['id']+' / '+old['code']+'. Import stopped; identities were not renamed.')
   if existing['files']==incoming['files']:
    duplicates.append(p['id']);continue
   if resolve is None:raise DataError(p['code']+': different versions of the same currency. Choose which version to keep.')
   action=resolve(copy.deepcopy(old),copy.deepcopy(p),source['path'])
   if action=='cancel':return None
   if action=='keep':kept.append(p['id']);continue
   if action!='replace':raise DataError('Invalid import conflict choice')
   chosen[i]=incoming;replaced.append(p['id'])
 identities={r['pack']['id']for r in chosen}
 if len(identities)!=len(chosen):raise DataError('Duplicate currency identities')
 # Do not promote an old runtime to capabilities provided only by an imported ZIP.
 if not base['info']['story_support']and any(r['pack'].get('story_quests',{}).get('enabled',False)for r in chosen):raise DataError('These currencies have story quests. Start New package or choose a 0.3.0+ base before importing.')
 work=Path(output)/(datetime.now().strftime('%Y%m%d-%H%M%S-%f'));work.mkdir(parents=True)
 try:
  with package_io.open_package(base['path'])as z:
   prefix=MOD+'/CurrencyPacks/'
   files={n:z.read(n)for n in z.namelist()if not n.endswith('/')and n!=MANIFEST and not n.startswith(prefix)and not authoring_path(n)}
  for row in chosen:
   with package_io.open_package(row['source'])as z:
    for name,digest in row['files'].items():
     raw=z.read(name)
     if hashlib.sha256(raw).hexdigest()!=digest:raise DataError('An import ZIP changed while it was being read: '+row['source'].name)
     files[name]=raw
  files[prefix+'packs.lua']=('return {'+','.join(quote(r['pack']['id'])for r in chosen)+'}\n').encode()
  # Merge tag declarations, including historical chapter tags and unrelated tags.
  repak=tool('repak.exe')
  entries=[];declared=set()
  for i,source in enumerate(sources):
   with package_io.open_package(source['path'])as z:(work/(str(i)+'.pak')).write_bytes(z.read(TAGPAK))
   try:config=read_tags(repak,work/(str(i)+'.pak'))
   except DataError:raise DataError('Cannot read currency tags from '+source['path'].name)
   for tag,line in tag_entries(config):
    key=tag.casefold()
    if key in declared:continue
    declared.add(key);entries.append((tag,line))
  target=work/'Tags'/VIRTUAL;target.parent.mkdir(parents=True);target.write_text(tags_file(entries),encoding='utf-8')
  r=subprocess.run([str(repak),'pack',str(work/'Tags'),str(work/'MergedTags.pak')],capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  if r.returncode:raise DataError('Cannot build merged currency tags')
  files[TAGPAK]=(work/'MergedTags.pak').read_bytes()
  manifest=copy.deepcopy(base['manifest']);manifest['authoring_merged']=True
  if chosen:manifest.pop('clean_core',None)
  manifest['merged_sources']=[{'file':s['path'].name,'sha256':s['info']['sha256']}for s in sources]
  manifest['files']=[{'path':name,'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}for name,raw in sorted(files.items())]
  dest=work/'Combined-Base.zip'
  with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=6)as z:
   for name,raw in files.items():z.writestr(name,raw)
   z.writestr(MANIFEST,json.dumps(manifest,ensure_ascii=False,indent=2))
  info=base_info(dest)
  result={'zip':str(dest),'sha256':sha(dest),'added':added,'replaced':sorted(set(replaced)),'duplicates':duplicates,'kept':kept,'currencies':len(info['packs']),'slots':info['slots'],'sources':manifest['merged_sources']}
  (work/'import-result.json').write_text(json.dumps(result,indent=2));return result
 except Exception as e:
  (work/'failure.txt').write_text(str(e),encoding='utf-8');raise
