"""Resolve portable project references for GUI and compiled command-line builds."""
import json
from pathlib import Path
from currency_data import DataError
from custom_frame_generation import resolve_paths
import darknet_clients,scanner_colors

def load_project(name):
 path=Path(name).resolve();p=json.loads(path.read_text(encoding='utf-8-sig'))
 if p.get('schema_version')!=1 or not isinstance(p.get('currencies'),list):raise DataError('Invalid project format')
 if 'project_id' in p:
  from modular_exports import project_id
  if project_id(p['project_id'])!=p['project_id']:raise DataError('Invalid project ID')
 if p.get('build_format','ZIP') not in ('ZIP','Folder','Both'):raise DataError('Invalid build format')
 if p.get('base_zip')and not Path(p['base_zip']).is_absolute():p['base_zip']=str((path.parent/p['base_zip']).resolve())
 for currency in p['currencies']+list(p.get('base_edits',{}).values()):
  scanner_colors.migrate(currency)
  if currency.get('icon_image')and not Path(currency['icon_image']).is_absolute():currency['icon_image']=str((path.parent/currency['icon_image']).resolve())
  for note in currency['notes']:
   for key in('front','back','uv_front','uv_back','atlas','uv_atlas','ribbon_image'):
    if note.get(key)and not Path(note[key]).is_absolute():note[key]=str((path.parent/note[key]).resolve())
 resolve_paths(p,path.parent)
 import coin_artwork
 coin_artwork.resolve_paths(p,path.parent)
 darknet_clients.resolve_paths(p,path.parent)
 return p
