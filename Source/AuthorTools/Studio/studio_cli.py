"""Optional project builds using the same compiled application as the GUI."""
import argparse,json,traceback,tempfile
from pathlib import Path
from project_files import load_project
from builder import build
from studio_version import VERSION

def main():
 p=argparse.ArgumentParser(description='Build a saved Currency Studio project')
 action=p.add_mutually_exclusive_group(required=True);action.add_argument('--build-project');action.add_argument('--install-package');action.add_argument('--clean-mod',action='store_true')
 p.add_argument('--game-folder');p.add_argument('--folder-only',action='store_true');p.add_argument('--output');p.add_argument('--release-name');p.add_argument('--report',required=True)
 args=p.parse_args();report=Path(args.report).resolve();report.parent.mkdir(parents=True,exist_ok=True)
 try:
  if args.install_package or args.clean_mod:
   import game_install
   if not args.game_folder:raise ValueError('Specify --game-folder.')
   cache=Path(tempfile.gettempdir()).parent
   result=game_install.clean(args.game_folder,cache)if args.clean_mod else game_install.deploy(args.game_folder,args.install_package,cache)
   result.update(compiled='__compiled__'in globals(),studio_version=VERSION)
   report.write_text(json.dumps(result,indent=2),encoding='utf-8');return 0
  model=load_project(args.build_project)
  if not model.get('base_zip'):
   from build_tools import core_template
   core=core_template()
   model['base_zip']=str(core)
  result=build(model,model['base_zip'],args.output or model.get('output')or str(Path(args.build_project).resolve().parent/'Builds'),args.release_name or model.get('release')or'CurrencyFramework-Custom',export_zip=not args.folder_only)
  result.update(result='PASS',studio_version=VERSION,compiled='__compiled__'in globals(),temporary_directory=tempfile.gettempdir())
  report.write_text(json.dumps(result,indent=2),encoding='utf-8');return 0
 except Exception:
  report.write_text(json.dumps({'result':'FAIL','error':traceback.format_exc()},indent=2),encoding='utf-8');return 1

if __name__=='__main__':
 import sys;sys.exit(main())
