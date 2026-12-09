# Builds MinecraftGadgets.exe (one file, no console) with the bobber icon.
# Absolute paths: with --specpath, PyInstaller resolves relative ones from the build folder.
$ico = Join-Path $PSScriptRoot "icona.ico"
python -m PyInstaller --onefile --noconsole --name MinecraftGadgets --icon $ico --add-data "$ico;." --distpath $PSScriptRoot --workpath (Join-Path $PSScriptRoot build) --specpath (Join-Path $PSScriptRoot build) (Join-Path $PSScriptRoot diners.py)
