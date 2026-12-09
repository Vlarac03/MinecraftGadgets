# Builds Pesca.exe (one file, no console) with the bobber icon.
python -m PyInstaller --onefile --noconsole --name Pesca --icon icona.ico --add-data "icona.ico;." --distpath . --workpath build --specpath build diners.py
