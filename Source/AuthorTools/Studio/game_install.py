"""Transactional whole-mod deployment; backups live outside game-loaded folders."""
import csv,hashlib,json,os,shutil,subprocess,tempfile
from datetime import datetime
from pathlib import Path,PurePosixPath
from currency_data import DataError,load_lua
from package_io import MOD,MANIFEST,owned,linked,open_package
STATE='studio-installation.json'
def game_folder(path):
 if not str(path).strip():raise DataError('Choose the game folder in Settings first.')
 p=Path(path).expanduser().resolve()
 if not(p/'Binaries/Win64/CashCleanerSim-Win64-Shipping.exe').is_file():p=p/'CashCleanerSimulator'
 if not(p/'Binaries/Win64/CashCleanerSim-Win64-Shipping.exe').is_file():raise DataError('Choose the CashCleanerSimulator game folder.')
 for parent in(p,p/'Binaries',p/'Binaries/Win64',p/'Binaries/Win64/ue4ss',p/'Binaries/Win64/ue4ss/Mods',p/'Content',p/'Content/Paks'):
  if linked(parent):raise DataError('Linked game folders are not supported for installation.')
 return p
def require_closed():
 if os.name!='nt':return
 result=subprocess.run(['tasklist','/FI','IMAGENAME eq CashCleanerSim-Win64-Shipping.exe','/FO','CSV','/NH'],capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
 if result.returncode:raise DataError('Cannot check whether the game is closed.')
 if b'cashcleanersim-win64-shipping.exe'in result.stdout.lower():raise DataError('Close the game before installing or cleaning the mod.')
def native_files(game):
 root=game/'Content/Paks'
 return sorted(p for p in root.rglob('CurrencyFramework*')if p.is_file()and p.suffix.lower()in('.pak','.utoc','.ucas'))
def installed_files(game):
 mod=game/MOD;paths=list(mod.rglob('*'))if mod.is_dir()else[]
 if linked(mod):raise DataError('The installed mod is a link; installation was stopped.')
 paths+=native_files(game)
 marker=game/MANIFEST
 if marker.is_file()and not linked(marker):
  try:
   if json.loads(marker.read_text(encoding='utf-8')).get('kind')=='currency-framework-core':paths.append(marker)
  except (OSError,ValueError,AttributeError):pass
 for p in paths:
  if linked(p)or any(linked(a)for a in p.parents if a!=game and a.is_relative_to(game)):raise DataError('The installed mod contains a linked path.')
 return {p.relative_to(game).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()for p in paths if p.is_file()}
def inspect(game):
 game=game_folder(game);mod=game/MOD;files=installed_files(game);currencies=[];warnings=[]
 definition=mod/'CurrencyPacks/packs.lua'
 if definition.is_file():
  try:
   ids=load_lua(definition.read_text(encoding='utf-8-sig'))
   for id in ids:
    if not isinstance(id,str)or Path(id).name!=id or id in('.','..'):raise DataError('Invalid installed pack ID.')
    pack=load_lua((mod/'CurrencyPacks'/id/'currency.lua').read_text(encoding='utf-8-sig'))
    currencies.append({'id':id,'code':pack['code'],'name':pack['name'],'denominations':[d['value']for d in pack['denominations']],'coins':[d['minor_units']for d in pack.get('coins',[])],'story_quests':pack.get('story_quests',{})})
  except Exception as e:warnings.append('Incomplete currency definitions: '+str(e))
 state=mod/STATE;version='Unknown / manual installation'
 if state.is_file():
  try:
   record=json.loads(state.read_text());version=record['manifest']['version']
   changed=[n for n,h in record['files'].items()if files.get(n)!=h]
   if changed:warnings.append('Changed or missing files: '+str(len(changed)))
  except Exception:warnings.append('Installation record could not be read.')
 stems={}
 for p in native_files(game):stems.setdefault(p.name.casefold(),[]).append(p)
 if any(len(v)>1 for v in stems.values()):warnings.append('Duplicate Currency Framework containers found. A clean deployment will replace them.')
 return {'game':str(game),'version':version,'currencies':currencies,'files':files,'containers':[str(p.relative_to(game))for p in native_files(game)],'warnings':warnings,'installed':bool(files)}
def payload(source):
 from builder import base_info
 base=base_info(source)
 if Path(source).is_dir():
  folder=Path(source);marker=folder/MANIFEST
  if marker.is_file():
   manifest=json.loads(marker.read_text(encoding='utf-8'))
   for row in manifest['files']:
    path=PurePosixPath(row['path'])
    if path.is_absolute()or '..'in path.parts or '\\'in row['path']or ':'in row['path']:raise DataError('Unsafe folder manifest path.')
    file=folder/row['path']
    if not file.is_file()or hashlib.sha256(file.read_bytes()).hexdigest()!=row['sha256']:raise DataError('Package folder is incomplete or changed: '+row['path'])
 with open_package(source)as z:
  manifest=json.loads(z.read(MANIFEST));items={};seen=set()
  for name in z.namelist():
   if name.endswith('/'):continue
   p=PurePosixPath(name)
   if p.is_absolute()or '..'in p.parts or '\\'in name or ':'in name or name.casefold()in seen:raise DataError('Unsafe or duplicate package path.')
   seen.add(name.casefold())
   if owned(name):items[name]=z.read(name)
   elif name not in(MANIFEST,'README-CurrencyFramework.md'):raise DataError('The package contains files outside Currency Framework: '+name)
  required=[MOD+'/enabled.txt',MOD+'/Scripts/main.lua',MOD+'/CurrencyPacks/packs.lua','Content/Paks/~mods/CurrencyFrameworkTags_999_P.pak']
  required+=['Content/Paks/~mods/CurrencyFrameworkVisuals_1000_P.'+s for s in('pak','utoc','ucas')]
  if any(n not in items for n in required):raise DataError('Use a complete mod package, not an update-only ZIP.')
  if not base['packs']:raise DataError('There are no enabled currencies to install.')
  return manifest,items
def _remove_owned(game,files):
 mod=(game/MOD).resolve();assert mod==game.joinpath(*Path(MOD).parts)and mod.is_relative_to(game/'Binaries/Win64/ue4ss/Mods')
 if mod.is_dir():shutil.rmtree(mod)
 for name in files:
  dest=game/name
  if not name.startswith(MOD+'/'):
   if name==MANIFEST:
    dest.unlink(missing_ok=True);continue
   assert dest.resolve().is_relative_to(game/'Content/Paks')and dest.name.startswith('CurrencyFramework')and dest.suffix.lower()in('.pak','.utoc','.ucas')
   if dest.is_file():dest.unlink()
def deploy(game,source,cache,progress=lambda s:None):
 game=game_folder(game);require_closed();manifest,items=payload(source);return _transaction(game,items,manifest,cache,progress)
def clean(game,cache,progress=lambda s:None):
 game=game_folder(game);require_closed();return _transaction(game,{},None,cache,progress)
def _transaction(game,items,manifest,cache,progress):
 cache=Path(cache).resolve()
 if cache.is_relative_to(game/'Content/Paks')or cache.is_relative_to(game/'Binaries/Win64/ue4ss/Mods'):raise DataError('The backup folder must be outside game-loaded mod folders.')
 before=installed_files(game);backup=cache/'Backups'/(datetime.now().strftime('%Y%m%d-%H%M%S-%f')+('-install'if items else'-clean'));backup.mkdir(parents=True)
 progress('Backing up the installed Currency Framework')
 for name,digest in before.items():
  dest=backup/'Files'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(game/name,dest)
  if hashlib.sha256(dest.read_bytes()).hexdigest()!=digest:raise DataError('Backup verification failed; installation was not changed.')
 (backup/'before.json').write_text(json.dumps(before,indent=2))
 # Validate/write the complete new payload before removing a single old file.
 with tempfile.TemporaryDirectory(prefix='deploy-',dir=cache)as tmp:
  stage=Path(tmp)
  for name,raw in items.items():
   dest=stage/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
  require_closed()
  try:
   progress('Replacing the complete mod and its native containers')
   _remove_owned(game,before)
   for name,raw in items.items():
    dest=game/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(stage/name,dest)
    if hashlib.sha256(dest.read_bytes()).digest()!=hashlib.sha256(raw).digest():raise DataError('Installed file verification failed: '+name)
   if manifest:
    state={'manifest':manifest,'files':{n:hashlib.sha256(raw).hexdigest()for n,raw in items.items()},'backup':str(backup)}
    (game/MOD/STATE).write_text(json.dumps(state,indent=2))
   actual=installed_files(game);expected=set(items)|({MOD+'/'+STATE}if manifest else set())
   if set(actual)!=expected:raise DataError('Unexpected files remained after deployment.')
  except Exception:
   _remove_owned(game,installed_files(game))
   for name in before:
    dest=game/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(backup/'Files'/name,dest)
   if installed_files(game)!=before:raise DataError('Rollback needs attention. Backup: '+str(backup))
   raise
 result={'result':'PASS','operation':'install'if manifest else'clean','backup':str(backup),'currencies':inspect(game)['currencies'],'files':installed_files(game)}
 (backup/'result.json').write_text(json.dumps(result,indent=2));progress('Installed successfully'if manifest else'Currency Framework removed');return result
