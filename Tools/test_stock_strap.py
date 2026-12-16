"""Verify the stock strap survives an editor save and a package build."""
import io
import sys
import tempfile
from pathlib import Path

from PIL import Image

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'Source/AuthorTools/Studio'))
import CurrencyStudio as ui
import builder
from build_tools import core_template
from package_io import open_package
from project_files import load_project


def main():
    (root / 'Build/Tests').mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root / 'Build/Tests') as tmp:
        work = Path(tmp)
        ui.workspace = lambda: work
        cache = work / 'StudioBaseCache'
        cache.mkdir()
        stock = builder.DEFAULT_STOCK_STRAP
        assert stock.is_file()
        assert builder.strap_image({'use_base_game_strap':True}) == str(stock)
        custom = work / 'custom.png'
        Image.new('RGB', (341, 114), 'black').save(custom)
        art = work / 'bill.png'
        face=Image.new('RGB', (1008, 430), 'blue')
        face.paste((255,0,0), (0,0,504,430))
        face.save(art)
        app = ui.Studio()
        try:
            app.add_currency()
            app.add_note()
            for side in ('front', 'back'):
                app.vars[side].set(str(art))
            app.vars['ribbon_image'].set(str(custom))
            app.vars['tape_color'].set('#E889B3')
            app.use_base_game_strap.set(True)
            app.toggle_stock_strap()
            assert app.effective_strap_path() == str(stock)
            project_path = work / 'Project.json'
            ui.filedialog.asksaveasfilename = lambda **kwargs: str(project_path)
            app.save_project()
            project = load_project(project_path)
            note = project['currencies'][0]['notes'][0]
            assert note['use_base_game_strap'] and Path(note['base_game_strap_image']).is_file()
            assert note['ribbon_image']
            result = builder.build(project, core_template(), work / 'Output', 'Stock-Strap-Test')
            pack, = builder.base_info(result['zip'])['packs']
            denomination, = pack['denominations']
            assert denomination['use_base_game_strap'] and not denomination.get('custom_ribbon')
            assert pack['pack_tapes'][1]['color'] == builder.linear_color('#E889B3')
            name = f"{builder.MOD}/CurrencyPacks/{pack['id']}/{denomination['texture']}"
            with open_package(result['zip']) as archive, Image.open(stock) as source:
                with Image.open(io.BytesIO(archive.read(name))) as atlas:
                    assert atlas.crop(builder.RIBBON).tobytes() == source.convert('RGB').tobytes()
                    top=atlas.crop(builder.FRONT)
                    edge=atlas.crop(builder.LONG_PAPER_EDGE)
                    assert top.getpixel((40,0)) == edge.getpixel((edge.width-41,0)) == (255,0,0)
                    assert top.getpixel((top.width-41,0)) == edge.getpixel((40,0)) == (0,0,255)
            app.open_package_source(result['zip'])
            app.composition.selection_set('base:0')
            app.edit_base_currency()
            assert app.use_base_game_strap.get()
            assert Path(app.effective_strap_path()).is_file()
        finally:
            app.destroy()
    print('Stock strap selection, saved project, atlas pixels, stripe color and package reopen passed.')


if __name__ == '__main__':
    main()
