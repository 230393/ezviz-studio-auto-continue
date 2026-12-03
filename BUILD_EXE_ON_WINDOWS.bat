@echo off
REM Builds dist\EZVIZ_Auto_Continue_V4.exe (normal user exe - NO admin manifest)
py -3 -m pip install -r requirements.txt || goto :err
py -3 -m PyInstaller --noconfirm --onefile --noconsole --icon assets\icon.ico --add-data "assets\icon.ico;." --add-data "assets\icon.png;." --name EZVIZ_Auto_Continue_V4 ^
  --collect-all uiautomation --hidden-import comtypes.stream ezviz_auto_continue.py || goto :err
echo.
echo Done: dist\EZVIZ_Auto_Continue_V4.exe
pause & exit /b 0
:err
echo BUILD FAILED - make sure Python 3.10+ is installed with "Add to PATH".
pause
