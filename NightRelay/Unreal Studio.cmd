@echo off
setlocal
set "NIGHT_RELAY_STUDIO=%~dp0"
cd /d "%~dp0"
if not exist launch.cjs (
 node -e "const fs=require('fs'),path=require('path'); process.chdir(path.dirname(fs.realpathSync.native('D:/NightRelaySetup/NightRelay'))); process.argv.push('--studio');require(path.resolve('launch.cjs'))"
 if errorlevel 1 pause
 exit /b
)
if not exist node_modules\@mediapipe\tasks-vision\vision_bundle.mjs (
 call npm.cmd ci --ignore-scripts --no-audit --no-fund
 if errorlevel 1 goto failed
)
node launch.cjs --studio
exit /b
:failed
pause
exit /b 1
