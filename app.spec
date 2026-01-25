# -*- mode: python ; coding: utf-8 -*-


block_cipher = None


a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=[],
    datas=[('templates', 'templates'), ('static', 'static'), ('build', 'build'), ('favicons', 'favicons'), ('import_template.xlsx', '.')],
    hiddenimports=['flask', 'flask_caching', 'flask_cors', 'sqlalchemy', 'pandas', 'openpyxl', 'webview', 'waitress', 'appdirs', 'pytz', 'greenlet', 'dateutil.relativedelta', 'logging.handlers', 'threading', 'time', 'sys', 'os', 'webbrowser', 'models', 'pythonnet'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='app',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['favicons\\logo.ico'],
)
