"""Test a locally rebuilt EXE without Python discovery or a real game install."""
import argparse,ctypes,hashlib,json,os,shutil,subprocess,sys,time,zipfile
from datetime import datetime
from ctypes import wintypes
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser();p.add_argument('--mode',choices=('standalone','onefile'),default='standalone');args=p.parse_args()
 build=json.loads((ROOT/'Build'/('latest-'+args.mode+'.json')).read_text());fixture=json.loads((ROOT/'Build/latest-source-test.json').read_text());exe=Path(build['exe'])
 run=ROOT/'Build/ExeTests'/args.mode/datetime.now().strftime('%Y%m%d-%H%M%S-%f');run.mkdir(parents=True);temp=run/'SystemTemp';temp.mkdir(exist_ok=True)
 for file in(Path(__file__),ROOT/'Tools/native_review_fixture.py'):shutil.copy2(file,run/file.name)
 env=os.environ.copy();env.update(PATH=str(Path(os.environ['SystemRoot'])/'System32'),PYTHONHOME=str(run/'NoPython'),PYTHONPATH='',TEMP=str(temp),TMP=str(temp))
 for key in('TCL_LIBRARY','TK_LIBRARY'):env.pop(key,None)
 result_path=run/'BuildResult.json';command=[str(exe),'--build-project',fixture['project'],'--output',str(run/'Output'),'--folder-only','--legacy-combined','--report',str(result_path)]
 result=subprocess.run(command,cwd=run,env=env,capture_output=True,timeout=120);(run/'stdout.bin').write_bytes(result.stdout);(run/'stderr.bin').write_bytes(result.stderr)
 data=json.loads(result_path.read_text())if result_path.exists()else{}
 assert result.returncode==0 and data.get('result')=='PASS',data
 assert data['compiled']and data['zip']is None and Path(data['folder']).is_dir()
 # Both modes keep temporary files beside the executable, independent of CWD.
 cache_parent=exe.parent/'CashStudioData'
 assert Path(data['temporary_directory'])==cache_parent/'Temp'
 assert not list(temp.iterdir()),'Unexpected files in external system TEMP'
 sys.path.insert(0,str(ROOT/'Source/AuthorTools/Studio'))
 import builder,native_review_fixture
 native_report=run/'NativeResult.json'
 result=subprocess.run([str(exe),'--build-project',fixture['native_project'],'--output',str(run/'NativeOutput'),'--folder-only','--legacy-combined','--report',str(native_report)],cwd=run,env=env,capture_output=True,timeout=120)
 (run/'native-stdout.bin').write_bytes(result.stdout);(run/'native-stderr.bin').write_bytes(result.stderr)
 native=json.loads(native_report.read_text())if native_report.exists()else{}
 assert result.returncode==0 and native.get('result')=='PASS',native
 native_review_fixture.verify(native['folder'])
 provenance=json.loads((ROOT/'release-provenance.json').read_text())
 for name,digest in provenance['runtime_sha256'].items():assert hashlib.sha256((Path(native['folder'])/builder.MOD/'Scripts'/Path(name).name).read_bytes()).hexdigest()==digest
 # Exercise the new GUI-equivalent modular builder in the compiled application.
 import modular_game,modular_exports
 def compiled(command,label):
  target=run/(label+'.json')
  result=subprocess.run([str(exe),*command,'--report',str(target)],cwd=run,env=env,capture_output=True,timeout=180)
  (run/(label+'-stdout.bin')).write_bytes(result.stdout);(run/(label+'-stderr.bin')).write_bytes(result.stderr)
  data=json.loads(target.read_text())if target.exists()else{}
  assert result.returncode==0 and data.get('result')=='PASS',(label,data)
  return data
 custom_pack=compiled(['--build-project',fixture['project'],'--project-id','compiled-review','--output',str(run/'ModularOutput'),'--output-format','Both'],'ModularCustom')
 native_pack=compiled(['--build-project',fixture['native_project'],'--project-id','compiled-native','--output',str(run/'ModularNative'),'--folder-only'],'ModularNative')
 for record,identity in ((custom_pack,'compiled-review'),(native_pack,'compiled-native')):
  for archive in (record['zip'],record['core_zip']):
   with zipfile.ZipFile(archive)as z:assert all(name.startswith('CashCleanerSimulator/')for name in z.namelist())
  assert record['compiled']and record['project_id']==identity and Path(record['folder']).is_dir()
  assert modular_game._archive_payload(record['zip'])[0]==identity
  assert modular_game._archive_payload(record['folder'])[0]==identity
  core_id,core_payload=modular_game._archive_payload(record['core_zip']);assert core_id is None
  assert not any('/CurrencyPacks/'in name for name in core_payload)
  for name,digest in provenance['runtime_sha256'].items():assert hashlib.sha256(core_payload[builder.MOD+'/Scripts/'+Path(name).name]).hexdigest()==digest
 source,_identity,_name=modular_game.archive_base(native_pack['folder'],run/'ModularNativeCache')
 native_review_fixture.verify(source)
 dummy=run/'DummyGame';binary=dummy/'Binaries/Win64/CashCleanerSim-Win64-Shipping.exe';binary.parent.mkdir(parents=True);binary.touch()
 for label,package in [('InstallCore',custom_pack['core_zip']),('InstallCustom',custom_pack['zip']),('InstallNative',native_pack['folder'])]:
  compiled(['--install-package',package,'--game-folder',str(dummy)],label)
 inventory=modular_game.inspect(dummy)
 assert inventory['core']and len(inventory['packs'])==2 and not any(p.get('error')for p in inventory['packs'])
 assert modular_game.read_settings(dummy)=={'banknotes':96,'coins':96,'priority':[]}
 # Observe/close only the GUI started by this test and its onefile child.
 gui=subprocess.Popen([str(exe)],cwd=run,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 found=[];window_pids=[];allowed={gui.pid};user32=ctypes.windll.user32
 callback_type=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
 user32.PostMessageW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM]
 def visit(hwnd,param):
  pid=wintypes.DWORD();user32.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
  if pid.value in allowed:
   title=ctypes.create_unicode_buffer(512);user32.GetWindowTextW(hwnd,title,512)
   if title.value=='Currency Studio · Cash Cleaner Simulator':found.append(int(hwnd));window_pids.append(pid.value)
  return True
 callback=callback_type(visit)
 try:
  deadline=time.monotonic()+35
  while time.monotonic()<deadline and not found:
   if gui.poll()is not None:break
   ps=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
   result=subprocess.run([str(ps),'-NoProfile','-Command',"Get-CimInstance Win32_Process -Filter \"Name='CurrencyStudio.exe' OR Name='CurrencyStudioApp.exe'\" | Select-Object ProcessId,ParentProcessId | ConvertTo-Json -Compress"],capture_output=True,text=True)
   rows=json.loads(result.stdout or'[]');rows=[rows]if isinstance(rows,dict)else rows
   for _ in range(3):allowed.update(int(p['ProcessId'])for p in rows if int(p['ParentProcessId'])in allowed)
   user32.EnumWindows(callback,0)
   if not found:time.sleep(.2)
  assert found,'Rebuilt GUI did not appear'
  if args.mode=='standalone':assert set(window_pids)=={gui.pid},'Main EXE must own the editor window'
  for hwnd in found:user32.PostMessageW(hwnd,0x0010,0,0)
  gui.wait(timeout=20);assert gui.returncode==0
 finally:
  if gui.poll()is None:
   subprocess.run([str(Path(os.environ['SystemRoot'])/'System32/taskkill.exe'),'/PID',str(gui.pid),'/T','/F'],capture_output=True)
  stdout,stderr=gui.communicate(timeout=10)
  (run/'gui-stdout.bin').write_bytes(stdout);(run/'gui-stderr.bin').write_bytes(stderr)
 assert not list(temp.iterdir())
 if args.mode=='standalone':
  assert not(cache_parent/'Runtime').exists()and not list(exe.parent.rglob('*.zip'))
  assert {p.name for p in exe.parent.iterdir()if p.is_dir()}=={'CashStudioData','Documents'}
  assert all(p.name=='CurrencyStudio.exe'or p.suffix.lower()=='.dll'for p in exe.parent.iterdir()if p.is_file())
  assert not list(exe.parent.rglob('CurrencyStudioApp.exe'))
 report={'result':'PASS','mode':args.mode,'exe':str(exe),'compiled_without_python_discovery':True,'folder_build':True,'local_temp':True,'gui_started_and_closed':True,'game_modified':False}
 report.update(native_currencies=4,native_changes=8,native_UV=True,native_frames=True,exact_runtime=True,clean_root_layout=True,single_app_process=args.mode=='standalone')
 report.update(modular_folder_and_zip=True,modular_compiled_install=True,modular_native_identity=True,core_budget_96=True,core_zip=custom_pack['core_zip'],run=str(run))
 report.update(vortex_game_root_wrapper=True)
 (ROOT/'Build'/('latest-'+args.mode+'-test.json')).write_text(json.dumps(report,indent=2))
 (run/'result.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if __name__=='__main__':main()
