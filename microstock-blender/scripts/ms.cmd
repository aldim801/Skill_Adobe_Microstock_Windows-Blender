@echo off
rem Menjalankan mstock.py dengan Python milik Blender. Tidak perlu memasang Python.
rem Pemakaian: ms.cmd status
setlocal
if defined BLENDER_EXE goto jalan
for /d %%D in ("%ProgramFiles%\Blender Foundation\Blender*") do if exist "%%~D\blender.exe" set "BLENDER_EXE=%%~D\blender.exe"
if exist "%ProgramFiles%\Blender Foundation\Blender 4.5\blender.exe" set "BLENDER_EXE=%ProgramFiles%\Blender Foundation\Blender 4.5\blender.exe"
if defined BLENDER_EXE goto jalan
if exist "%ProgramFiles(x86)%\Steam\steamapps\common\Blender\blender.exe" set "BLENDER_EXE=%ProgramFiles(x86)%\Steam\steamapps\common\Blender\blender.exe"
if defined BLENDER_EXE goto jalan
for /d %%D in ("%USERPROFILE%\blender*" "%LOCALAPPDATA%\Programs\Blender*" "%SystemDrive%\blender*") do if exist "%%~D\blender.exe" set "BLENDER_EXE=%%~D\blender.exe"
if defined BLENDER_EXE goto jalan
for /f "delims=" %%B in ('where blender.exe 2^>nul') do set "BLENDER_EXE=%%B"
if defined BLENDER_EXE goto jalan
echo Blender tidak ditemukan. Pasang Blender 4.5 LTS dari blender.org, atau isi variabel BLENDER_EXE dengan lokasi blender.exe.
exit /b 2
:jalan
"%BLENDER_EXE%" -b --factory-startup --python-exit-code 1 -P "%~dp0mstock.py" -- %*
exit /b %ERRORLEVEL%
