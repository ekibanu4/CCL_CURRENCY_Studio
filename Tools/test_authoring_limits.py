"""Focused 96/96 boundary validation, live Tk text and native frame packaging.

Run after prepare_resources: python -B Tools/test_authoring_limits.py
Uses generated artwork and temporary output only; never touches a game or save.
"""
from pathlib import Path
from datetime import datetime
import copy,json,shutil,sys,ast
ROOT=Path(__file__).resolve().parents[1];S=ROOT/'Source/AuthorTools/Studio'
sys.path.insert(0,str(S));sys.dont_write_bytecode=True
from PIL import Image
import builder,coin_artwork,coin_assets,coin_data,frame_assets,pile_budget
from build_tools import core_template,tool
from studio_version import PILE_CAPACITY,COIN_CAPACITY
from currency_data import DataError

def main():
 run=ROOT/'Build/Tests'/(datetime.now().strftime('%Y%m%d-%H%M%S')+'-authoring-limits');run.mkdir(parents=True)
 shutil.copy2(__file__,run/Path(__file__).name)
 for p in [S/'studio_version.py',S/'builder.py',S/'coin_data.py',S/'coin_assets.py',S/'CurrencyStudio.py',S/'frame_assets.py',S/'pile_budget.py']:ast.parse(p.read_text(encoding='utf-8-sig'))
 assert PILE_CAPACITY==COIN_CAPACITY==coin_data.MAX_COINS==96
 note=run/'note.png';coin=run/'coin.png'
 Image.new('RGB',(1008,430),'#849a9b').save(note);Image.new('RGB',(512,512),'#b4b6ba').save(coin)
 shape=next(iter(coin_artwork.catalogue()))
 notes=[dict(value=n,front=str(note),back=str(note),no_uv=True)for n in range(1,98)]
 coins=[dict(value=f'0.{n:02d}',shape=shape,front=str(coin),back=str(coin))for n in range(1,98)]
 def model(b,c):return dict(schema_version=1,currencies=[dict(id='Limits',code='LIM',name='Limits fixture',symbol='L',usd_rate=1,notes=copy.deepcopy(notes[:b]),coins=copy.deepcopy(coins[:c]))])
 base=builder.base_info(core_template());report={}
 for b,c in [(96,0),(0,96),(96,96)]:
  data=builder.validate_project(model(b,c),base);assert data['slots']==b and data['coins']==c
  report[f'accepted_{b}_bills_{c}_coins']=True
 for b,c in [(97,0),(0,97),(96,97),(97,96)]:
  try:builder.validate_project(model(b,c),base)
  except DataError as e:assert '96'in str(e);report[f'rejected_{b}_bills_{c}_coins']=str(e)
  else:raise AssertionError(f'Over-limit project accepted: {b}/{c}')
 # Total package budget, not merely a per-currency check.
 many=model(0,48);other=copy.deepcopy(many['currencies'][0]);other.update(id='OtherLimits',code='LMO')
 many['currencies'].append(other);assert builder.validate_project(many,base)['coins']==96
 other['coins'].append(copy.deepcopy(coins[48]))
 try:builder.validate_project(many,base)
 except DataError:report['cross_currency_coin_budget']=True
 else:raise AssertionError('97 coins across currencies accepted')
 assert coin_assets.build([{'coins':coins[:96]}],run/'CoinAssets',None)==[]
 try:coin_assets.build([{'coins':coins}],run/'InvalidCoinAssets',None)
 except DataError:report['coin_export_guard']=True
 else:raise AssertionError('Coin asset export accepted97')
 assert pile_budget.preview(96)[0].startswith('Automatic')and 'maximum 96'in pile_budget.preview(97)[0]
 estimate=pile_budget.estimate(96);assert estimate['frame_ms']==(19.891+31.761)/2 if 'frame_ms'in estimate else 31.5<estimate['fps']<50.3
 # A single96-note currency must not hit an obsolete64-note frame guard.
 pack=dict(id='Limits',code='LIM',tag='Object.Property.Denomination.LIM',denominations=[dict(value=n,tag=f'Object.Property.Denomination.LIM.{n}')for n in range(1,97)])
 resources=frame_assets.build([pack],run/'Frames',tool('retoc.exe'));assert len(resources)==3 and all(p.is_file()for p in resources)
 report['native_96_note_frame_container']=True
 import modular_game,modular_exports,game_install
 dummy=run/'SettingsGame';exe=dummy/'Binaries/Win64/CashCleanerSim-Win64-Shipping.exe';exe.parent.mkdir(parents=True);exe.touch()
 config=dummy/modular_exports.CORE_CONFIG;config.parent.mkdir(parents=True,exist_ok=True);config.write_text(modular_exports.CONFIG)
 assert modular_game.read_settings(dummy)=={'banknotes':96,'coins':96,'priority':[]}
 previous=game_install.require_closed;game_install.require_closed=lambda:None
 try:
  modular_game.save_settings(dummy,96,96,[]);before=config.read_bytes()
  for b,c in [(97,96),(96,97)]:
   try:modular_game.save_settings(dummy,b,c,[])
   except DataError:assert config.read_bytes()==before
   else:raise AssertionError('Core settings accepted97')
 finally:game_install.require_closed=previous
 report['modular_core_settings_96_97']=True
 import CurrencyStudio
 app=CurrencyStudio.Studio();errors=[];app.report_callback_exception=lambda t,v,tb:errors.append(str(v))
 try:
  app.withdraw();app.currencies=model(96,96)['currencies'];app.refresh_list();app.refresh_composition();app.update()
  assert '/96 banknote slots'in app.counts.get()and '/96 coins'in app.counts.get(),app.counts.get()
  assert '96 banknote identities and 96 coin designs'in app.about_text()
  assert not errors,errors;report['tk_counts_and_about']=True
 finally:app.destroy()
 report.update(result='PASS',game_modified=False,run=str(run))
 (run/'result.json').write_text(json.dumps(report,indent=2)+'\n');(ROOT/'Build/latest-authoring-limits-test.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps(report,indent=2))
if __name__=='__main__':main()
