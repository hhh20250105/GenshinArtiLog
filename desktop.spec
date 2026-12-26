from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

assets = [(f'static/{f}', 'static') for f in ('sets.json','desktop-icons.json','lucide-license.txt')]
assets += [('static/icons','static/icons'),('static/sounds','static/sounds')] + collect_data_files('rapidocr_onnxruntime')
a = Analysis(['desktop.py'], datas=assets, binaries=collect_dynamic_libs('onnxruntime'),
             hiddenimports=['PySide6.QtSvg','windows_capture','winsound'],
             excludes=['flask','waitress','pystray','tkinter','matplotlib','pytest','sympy','IPython'])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name='圣遗物手记', console=False,
          icon='static/icons/15002-0.png', upx=False)
