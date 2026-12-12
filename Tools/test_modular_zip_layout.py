"""Focused game-root ZIP export/import tests; never access a real game."""
from pathlib import Path
from datetime import datetime
import sys,argparse,json,shutil,zipfile,io
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Source/AuthorTools/Studio'))
import modular_exports as E,modular_game as M,game_install,builder,package_io
from currency_data import DataError

def main():
 p=argparse.ArgumentParser();p.add_argument('--combined',required=True);p.add_argument('--legacy-core',required=True);p.add_argument('--legacy-pack',required=True);a=p.parse_args()
 run=ROOT/'Build/Tests'/(datetime.now().strftime('%Y%m%d-%H%M%S')+'-modular-zip-layout');run.mkdir(parents=True)
 shutil.copy2(__file__,run/Path(__file__).name)
 expected=builder.base_info(a.combined)['packs'];assert len(expected)==1
 core=E.export_core(run/'Core.zip');pack=E.export_project(a.combined,run/'Pack.zip','layout-smoke',display_name='Layout smoke')
 for source in(core,pack):
  with zipfile.ZipFile(source)as z:
   assert all(n.startswith(E.GAME_ROOT)for n in z.namelist())
   assert z.testzip()is None
   assert all('CashCleanerSimulator/CashCleanerSimulator/'not in n for n in z.namelist())
  M._archive_payload(source)
 stamp=core.stat().st_mtime_ns;E.export_core(core,reuse_current=True);assert core.stat().st_mtime_ns==stamp
 assert M._archive_payload(a.legacy_core)[0]is None
 old_id,old_payload=M._archive_payload(a.legacy_pack);assert old_id!='layout-smoke'
 folder=E._export_folder(pack,run/'FolderPack')
 assert (folder/'CashCleanerSimulator/Binaries').is_dir()
 assert M._archive_payload(folder)[0]=='layout-smoke'
 assert M._archive_payload(folder/'CashCleanerSimulator')[0]=='layout-smoke'
 for source in(pack,folder):
  editable,identifier,_=M.archive_base(source,run/'Cache');assert identifier=='layout-smoke'
  assert [p['id']for p in builder.base_info(editable)['packs']]==[p['id']for p in expected]
  with zipfile.ZipFile(editable)as z:assert package_io.MANIFEST in z.namelist(),'Internal editor bases must remain game-relative'
 dummy=run/'DummyGame';binary=dummy/'Binaries/Win64/CashCleanerSim-Win64-Shipping.exe';binary.parent.mkdir(parents=True);binary.touch()
 game_install.require_closed=lambda:None # This fixture contains only a zero-byte fake game binary.
 M.deploy(dummy,[core,folder,a.legacy_pack],run/'InstallCache')
 inventory=M.inspect(dummy);assert inventory['core']and len(inventory['packs'])==2
 assert not(dummy/'CashCleanerSimulator').exists(),'Installer duplicated the game directory'
 assert not any(p.get('error')for p in inventory['packs'])
 bad_cases=[{'CashCleanerSimulator/Content/a':b'a','Binaries/b':b'b'},
            {'CashCleanerSimulator/../bad':b'a'},
            {'CashCleanerSimulator/Content/a':b'a','CashCleanerSimulator/content/A':b'b'}]
 for files in bad_cases:
  stream=io.BytesIO()
  with zipfile.ZipFile(stream,'w')as z:
   for name,raw in files.items():z.writestr(name,raw)
  stream.seek(0)
  try:
   with zipfile.ZipFile(stream)as z:E.archive_paths(z)
  except DataError:pass
  else:raise AssertionError('Unsafe/mixed archive accepted')
 report=dict(result='PASS',wrapped_core_and_project_exports=True,core_reuse=True,legacy_flat_read=True,wrapped_zip_and_folder_open=True,internal_editor_bases_unchanged=True,mixed_flat_wrapped_dummy_install=True,no_duplicate_game_root=True,unsafe_mixed_duplicate_paths_rejected=True,game_modified=False,run=str(run))
 (run/'result.json').write_text(json.dumps(report,indent=2))
 (ROOT/'Build/latest-modular-zip-layout-test.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
if __name__=='__main__':main()
