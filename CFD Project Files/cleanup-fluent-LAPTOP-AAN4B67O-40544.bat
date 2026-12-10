echo off
set LOCALHOST=%COMPUTERNAME%
set KILL_CMD="D:\PROGRA~1\ANSYSI~1\ANSYSS~1\v261\fluent/ntbin/win64/winkill.exe"

start "tell.exe" /B "D:\PROGRA~1\ANSYSI~1\ANSYSS~1\v261\fluent\ntbin\win64\tell.exe" LAPTOP-AAN4B67O 54264 CLEANUP_EXITING
timeout /t 1
"D:\PROGRA~1\ANSYSI~1\ANSYSS~1\v261\fluent\ntbin\win64\kill.exe" tell.exe
if /i "%LOCALHOST%"=="LAPTOP-AAN4B67O" (%KILL_CMD% 40128) 
if /i "%LOCALHOST%"=="LAPTOP-AAN4B67O" (%KILL_CMD% 40544) 
if /i "%LOCALHOST%"=="LAPTOP-AAN4B67O" (%KILL_CMD% 40068)
del "D:\jerem\CFD Project FIles\cleanup-fluent-LAPTOP-AAN4B67O-40544.bat"
