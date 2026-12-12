"""Focused PR #3 regression fixtures; never installs a mod or touches saves.

python Tools/test_pr3_custom_frames.py
Keep fixtures/results in Build/Tests and reuse for source/compiled/native checks.
"""
import copy,hashlib,json,shutil,sys,traceback
from datetime import datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'Source/AuthorTools/Studio'),str(ROOT/'Tools')]
from PIL import Image
import builder,custom_frame_generation as frames,custom_frame_layout as layout,package_io
from build_tools import core_template
from project_files import load_project

def main():
 run=ROOT/'Build/Tests'/(datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'-pr3');run.mkdir(parents=True);shutil.copy2(__file__,run/Path(__file__).name)
 results={};failures=[];core=core_template()
 for name,color,size in [('normal','#b0aa88',(1008,430)),('uv','#007f99',(1008,430)),('frame','#264357',(2048,2048))]:Image.new('RGB',size,color).save(run/f'{name}.png')
 def currency(id,code,rare=True):
  notes=[dict(value=v,front=str(run/'normal.png'),back=str(run/'normal.png'),no_uv=True)for v in [10,20]]
  if rare:notes.append(dict(notes[0],collectible=True))
  return dict(id=id,code=code,name='PR3 '+code,symbol=code,usd_rate=1,notes=notes)
 regular={'schema_version':1,'currencies':[currency('PR3Alpha','PRA'),currency('PR3Beta','PRB',False)]}
 key='FS0123456789ABCD'
 custom=copy.deepcopy(regular);custom['frame_sets']={key:dict(name='PR3 Shared Frame',regular=str(run/'frame.png'),collectible=str(run/'frame.png'))}
 for p in custom['currencies']:
  p['collection_frame']=dict(mode='custom',set_id=key,positions={'10':{'front':{'x':'100','y':'200'},'back':{'x':'800','y':'200'}}})
 custom['currencies'][0]['notes'][0]['front_settings']={'isVertical':True}
 def check(name,callback):
  try:results[name]=callback()or{'result':'PASS'}
  except Exception as e:
   failures.append(name);results[name]=dict(result='FAIL',error=str(e),traceback=traceback.format_exc());print(name,'FAIL',str(e),flush=True)
  else:print(name,'PASS',flush=True)
 def buildcase(name,p,base=core):
  path=run/(name+'.json');path.write_text(json.dumps(p,indent=2));r=builder.build(p,base,run/name,'PR3-'+name)
  results[name+'-fixture']=dict(project=str(path),**r)
  with package_io.open_package(r['folder'])as z:
   assert z.testzip()is None
   for s in ['CFFrames.lua','CFStory.lua','CFSpawn.lua']:assert z.read(builder.MOD+'/Scripts/'+s)==(ROOT/'Source/Scripts'/s).read_bytes()
  return r
 def unchanged():
  r=buildcase('Existing',regular)
  with package_io.open_package(r['folder'])as z:
   assert not any(n.endswith('/regular.png')for n in z.namelist())
  return dict(result='PASS',folder=str(r['folder']))
 check('existing_generation',unchanged)
 def disabled_frames():
  draft=copy.deepcopy(regular)
  draft['currencies'][0]['collection_frame']={'mode':'none'}
  mixed=buildcase('NoFramesMixed',draft)
  rows=json.loads((Path(mixed['history'])/'FrameAssets/frames.json').read_text())
  assert [(row['id'],row['collectible']) for row in rows]==[('PR3Beta',False)]
  assert load_project(run/'NoFramesMixed.json')['currencies'][0]['collection_frame']['mode']=='none'
  packs=builder.base_info(mixed['zip'])['packs']
  assert packs[0]['frames_disabled'] and 'frames_disabled' not in packs[1]
  assert any(note.get('collectible') for note in packs[0]['denominations'])

  rebuild={'schema_version':1,'currencies':[],'collection_frame':{'mode':'none'}}
  disabled=buildcase('NoFramesAll',rebuild,mixed['zip'])
  rebuilt=buildcase('NoFramesSaved',{'schema_version':1,'currencies':[]},disabled['zip'])
  for result in (disabled,rebuilt):
   assert all(pack['frames_disabled'] for pack in builder.base_info(result['zip'])['packs'])
   with package_io.open_package(result['zip']) as archive:
    assert not any('CurrencyFrameworkFrames_1003_P' in name for name in archive.namelist())
 check('no_collection_frames',disabled_frames)
 def shared():
  r=buildcase('Shared',custom)
  with package_io.open_package(r['folder'])as z:
   names=z.namelist();prefix=builder.MOD+'/CollectionFrames/'+key
   for s in ['regular.png','collectible.png','regular-icon.png','collectible-icon.png','name.lua']:assert prefix+'/'+s in names,s
   assert z.read(builder.MOD+'/Scripts/CFCustomFrames.lua')==(ROOT/'Source/Scripts/CFCustomFrames.lua').read_bytes()
   for p in custom['currencies']:
    directory=builder.MOD+'/CurrencyPacks/'+p['id']+'/CollectionFrames'
    assert frames.SET_LINK in str(names)
    assert b'x=100,y=200' in z.read(directory+'/layout.lua')
   sets={};frames.import_sets(z,builder.MOD,run/'ImportCache',sets);assert key in sets
  return dict(result='PASS',folder=str(r['folder']))
 check('shared_custom_generation',shared)
 def rebuild():
  base=results['Shared-fixture']['folder'];r=buildcase('Rebuilt',{'schema_version':1,'currencies':[]},base)
  with package_io.open_package(base)as before,package_io.open_package(r['folder'])as after:
   for n in before.namelist():
    if '/CollectionFrames/'in n:assert before.read(n)==after.read(n),n
  return dict(result='PASS',folder=str(r['folder']))
 check('rebuild_preserves_custom_artwork',rebuild)
 def copied():
  p=copy.deepcopy(custom);dest=run/'Saved';dest.mkdir();assets=dest/'assets';assets.mkdir();frames.copy_project_images(p,dest,assets)
  f=dest/'project.json';f.write_text(json.dumps(p));loaded=load_project(f)
  assert Path(loaded['frame_sets'][key]['regular']).is_file();assert loaded['currencies'][0]['collection_frame']==custom['currencies'][0]['collection_frame']
  return {'result':'PASS'}
 check('portable_project_save_load',copied)
 def bounds():
  for vertical in [False,True]:
   w,h=layout.footprint(vertical);assert layout.top_left({'x':2048-w,'y':2048-h},vertical)
   for entry in [{'x':-1,'y':98},{'x':0,'y':97},{'x':2049-w,'y':98}]:
    try:layout.top_left(entry,vertical)
    except builder.DataError:pass
    else:raise AssertionError('Out-of-range slot accepted')
  return {'result':'PASS'}
 check('slot_boundaries',bounds)
 def base_edit_defaults():
  # This is exactly what Studio.store_currency writes after opening a base currency.
  base=results['Shared-fixture']['folder'];info=builder.base_info(base);p=info['packs'][0]
  draft={k:p[k]for k in ['id','code','name','symbol','usd_rate']};draft['notes']=[]
  with package_io.open_package(base)as z:
   frames.import_artwork(draft,z,builder.MOD,run/'EditCache');layout.import_layouts(draft,z,builder.MOD+'/CurrencyPacks/'+p['id']+'/CollectionFrames')
  assert draft['collection_frame']['set_id']==key
  return {'result':'PASS'}
 check('open_installed_base_settings',base_edit_defaults)
 def ordinary_only_custom():
  p=copy.deepcopy(custom);p['currencies']=p['currencies'][1:];p['frame_sets'][key].pop('collectible')
  return dict(result='PASS',folder=str(buildcase('OrdinaryOnly',p)['folder']))
 check('no_collectibles_no_collectible_artwork_needed',ordinary_only_custom)
 def native_fixture():
  p=copy.deepcopy(custom);p['currencies'].append(currency('PR3Gamma','PRG',False))
  return dict(result='PASS',folder=str(buildcase('Native',p)['folder']))
 check('mixed_native_fixture',native_fixture)
 report=dict(result='FAIL'if failures else'PASS',failures=failures,run=str(run),results=results,real_game_modified=False,reviewed_pr_head='9c0f09efd8371980500e332ebe5c6eb737b55ffa')
 (run/'result.json').write_text(json.dumps(report,indent=2,default=str));(ROOT/'Build/latest-pr3-test.json').write_text(json.dumps(report,indent=2,default=str));print(json.dumps(dict(result=report['result'],failures=failures,run=str(run)),indent=2));return bool(failures)
if __name__=='__main__':raise SystemExit(main())
