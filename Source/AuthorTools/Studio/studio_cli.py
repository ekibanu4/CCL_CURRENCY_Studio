"""Optional project builds using the same compiled application as the GUI."""
import argparse,json,traceback,tempfile
from pathlib import Path
from project_files import load_project
from builder import build
from currency_data import DataError
from studio_version import VERSION

def main():
 p=argparse.ArgumentParser(description='Build a saved Currency Studio project')
 action=p.add_mutually_exclusive_group(required=True);action.add_argument('--build-project');action.add_argument('--install-package');action.add_argument('--clean-mod',action='store_true');action.add_argument('--export-coin');action.add_argument('--coin-template');action.add_argument('--roll-template',choices=('guide','blank'))
 p.add_argument('--currency');p.add_argument('--coin-index',type=int,default=0);p.add_argument('--template-image',default='atlas-contours.png')
 p.add_argument('--game-folder');p.add_argument('--folder-only',action='store_true');p.add_argument('--output');p.add_argument('--release-name');p.add_argument('--report',required=True)
 p.add_argument('--legacy-combined',action='store_true',help='Build the previous combined package format explicitly')
 p.add_argument('--project-id',help='Stable ID for an older JSON project without project_id')
 p.add_argument('--output-format',choices=('ZIP','Folder','Both'))
 args=p.parse_args();report=Path(args.report).resolve();report.parent.mkdir(parents=True,exist_ok=True)
 try:
  if args.roll_template:
   import coin_roll_artwork
   if not args.output:raise ValueError('Specify --output PNG file.')
   output=Path(args.output);output.parent.mkdir(parents=True,exist_ok=True);coin_roll_artwork.guide(blank=args.roll_template=='blank').save(output)
   report.write_text(json.dumps(dict(result='PASS',compiled='__compiled__'in globals(),studio_version=VERSION,template=args.roll_template,output=str(output)),indent=2));return 0
  if args.export_coin or args.coin_template:
   import coin_artwork,shutil
   if not args.output:raise ValueError('Specify --output PNG file.')
   if args.coin_template:
    if args.template_image not in coin_artwork.EXAMPLES.values():raise ValueError('Unknown template image.')
    source=coin_artwork.template(args.coin_template)/args.template_image
    output=Path(args.output);output.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,output)
    details={'shape':args.coin_template,'template_image':args.template_image}
   else:
    project=load_project(args.export_coin);currencies=project['currencies']+list(project.get('base_edits',{}).values())
    selected=[c for c in currencies if not args.currency or args.currency in(c.get('id'),c.get('code'))]
    if len(selected)!=1:raise ValueError('Select one currency with --currency CODE.')
    if args.coin_index<0:raise ValueError('Coin index must be zero or greater.')
    coin=coin_artwork.rows(selected[0])[args.coin_index];coin_artwork.compose(coin,args.output);details={'shape':coin['shape']}
   report.write_text(json.dumps(dict(result='PASS',compiled='__compiled__'in globals(),studio_version=VERSION,output=args.output,**details),indent=2));return 0
  if args.install_package or args.clean_mod:
   import game_install
   if not args.game_folder:raise ValueError('Specify --game-folder.')
   cache=Path(tempfile.gettempdir()).parent
   if args.clean_mod:result=game_install.clean(args.game_folder,cache)
   else:
    import modular_game
    try:modular_game._archive_payload(args.install_package)
    except DataError:result=game_install.deploy(args.game_folder,args.install_package,cache)
    else:result=modular_game.deploy(args.game_folder,[args.install_package],cache)
   result.update(result='PASS',compiled='__compiled__'in globals(),studio_version=VERSION)
   report.write_text(json.dumps(result,indent=2),encoding='utf-8');return 0
  model=load_project(args.build_project)
  if not model.get('base_zip'):
   from build_tools import core_template
   core=core_template()
   model['base_zip']=str(core)
  output=args.output or model.get('output')or str(Path(args.build_project).resolve().parent/'Builds')
  name=args.release_name or model.get('release')or'CurrencyFramework-Custom'
  if args.legacy_combined:
   result=build(model,model['base_zip'],output,name,export_zip=not args.folder_only)
  else:
   from modular_exports import build_modular,project_id
   identity=args.project_id or model.get('project_id')
   if not identity:raise ValueError('Save the project in Studio 2.0 first, or supply a stable --project-id. Use --legacy-combined for the previous format.')
   model['project_id']=project_id(identity)
   mode='Folder'if args.folder_only else args.output_format or model.get('build_format','ZIP')
   result=build_modular(model,model['base_zip'],output,name,output_format=mode)
   result['project_id']=model['project_id']
  result.update(result='PASS',studio_version=VERSION,compiled='__compiled__'in globals(),temporary_directory=tempfile.gettempdir())
  report.write_text(json.dumps(result,indent=2),encoding='utf-8');return 0
 except Exception:
  report.write_text(json.dumps({'result':'FAIL','error':traceback.format_exc()},indent=2),encoding='utf-8');return 1

if __name__=='__main__':
 import sys;sys.exit(main())
