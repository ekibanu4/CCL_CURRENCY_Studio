"""Build the empty runtime template from source Lua and non-executable UE assets."""
import argparse,hashlib,json,shutil,subprocess,sys,zipfile
from datetime import datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
MOD='Binaries/Win64/ue4ss/Mods/CurrencyFramework'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def prepare(tools):
 tools=Path(tools).resolve();source=ROOT/'Source/AuthorTools/Studio';bins=source.parent/'Bin';bins.mkdir(parents=True,exist_ok=True)
 for name in('repak.exe','retoc.exe'):
  path=tools/name
  if not path.is_file():raise FileNotFoundError('Build/provide '+name+' in --tools-dir. See README.md.')
  if path.resolve()!=(bins/name).resolve():shutil.copy2(path,bins/name)
 for license in(ROOT/'Licenses').glob('*LICENSE*'):shutil.copy2(license,bins/license.name)
 provenance=json.loads((ROOT/'release-provenance.json').read_text())
 for name,digest in provenance['resource_inputs'].items():
  if sha(ROOT/name)!=digest:raise RuntimeError('Resource input changed: '+name)
 sys.path.insert(0,str(source))
 import pile_assets
 pile_assets.library()
 work=ROOT/'Build/Resources';work.mkdir(parents=True,exist_ok=True)
 native=work/'Native';native.mkdir(exist_ok=True)
 adaptive=pile_assets.prepare_inputs(work/'AdaptiveInputs')
 commands=[[str(bins/'repak.exe'),'pack',str(ROOT/'Resources/Tags'),str(native/'CurrencyFrameworkTags_999_P.pak')],
  [str(bins/'retoc.exe'),'to-zen',str(adaptive),str(native/'CurrencyFrameworkVisuals_1000_P.utoc'),'--version','UE5_4'],
  [str(bins/'retoc.exe'),'verify',str(native/'CurrencyFrameworkVisuals_1000_P.utoc')]]
 for i,command in enumerate(commands):
  result=subprocess.run(command,capture_output=True)
  (work/f'command-{i}.json').write_text(json.dumps(command,indent=2))
  (work/f'command-{i}.log').write_bytes(result.stdout+result.stderr)
  if result.returncode:raise RuntimeError('Resource build failed; see '+str(work/f'command-{i}.log'))
 payload={MOD+'/enabled.txt':b'',MOD+'/CurrencyPacks/packs.lua':b'return {}\n'}
 for file in(ROOT/'Source/Scripts').glob('*.lua'):payload[MOD+'/Scripts/'+file.name]=file.read_bytes()
 for file in native.iterdir():
  if file.suffix in('.pak','.utoc','.ucas'):payload['Content/Paks/~mods/'+file.name]=file.read_bytes()
 from studio_version import RUNTIME_VERSION, PILE_CAPACITY, COIN_CAPACITY
 manifest={'version':RUNTIME_VERSION,'pile_capacity':128,'coin_pile_capacity':128,'pile_capacity_limit':PILE_CAPACITY,'coin_design_limit':COIN_CAPACITY,'pile_reserve_mode':'runtime-library','pile_library_step':4,'pile_library_maximum':128,'story_support':True,'currency_icons':True,'collection_frames':True,'clean_core':True,'files':[{'path':n,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}for n,raw in sorted(payload.items())]}
 template=source/'Template';template.mkdir(exist_ok=True);core=template/'CurrencyFramework-Core';core.mkdir(exist_ok=True)
 previous=template/'CurrencyFramework-Core.zip'
 if previous.exists():
  history=ROOT/'Build/History';history.mkdir(exist_ok=True);shutil.move(str(previous),str(history/('previous-core-'+sha(previous)[:16]+'.zip')))
 for name,raw in payload.items():
  target=core/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
 (core/'CurrencyFramework-manifest.json').write_text(json.dumps(manifest,indent=2))
 sys.path.insert(0,str(source));import package_io
 with package_io.open_package(core)as z:
  assert z.testzip()is None and not any('/UAH1992/'in n for n in z.namelist())
 report={'result':'PASS','core_sha256':package_io.fingerprint(core),'core_format':'folder','tools':{n:sha(bins/n)for n in('repak.exe','retoc.exe')},'native':{p.name:sha(p)for p in native.iterdir()if p.is_file()}}
 report['matches_original_native_payload']=report['native']==provenance.get('native_payload_sha256',{})
 raw=work/'VisualChunks'/datetime.now().strftime('%Y%m%d-%H%M%S-%f');raw.parent.mkdir(parents=True,exist_ok=True)
 result=subprocess.run([str(bins/'retoc.exe'),'unpack-raw',str(native/'CurrencyFrameworkVisuals_1000_P.utoc'),str(raw)],capture_output=True)
 (work/'unpack-raw.log').write_bytes(result.stdout+result.stderr)
 if result.returncode:raise RuntimeError('Could not verify native chunks')
 report['visual_chunk_sha256']={p.relative_to(raw).as_posix():sha(p)for p in(raw/'chunks').rglob('*')if p.is_file()}
 report['matches_original_visual_chunks']=report['visual_chunk_sha256']==provenance.get('native_visual_chunk_sha256',{})
 (work/'result.json').write_text(json.dumps(report,indent=2));print(json.dumps({k:v for k,v in report.items()if k!='visual_chunk_sha256'},indent=2));return core
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--tools-dir',type=Path,required=True);args=p.parse_args();prepare(args.tools_dir)
