# Build the font plugin (x86) with MSVC Build Tools into build\plugin.
#   powershell -ExecutionPolicy Bypass -File tools/build-plugin.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$out = Join-Path $root "build\plugin"
New-Item -ItemType Directory -Force -Path $out | Out-Null
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
$vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $vs) { throw "MSVC x86 build tools not found" }
$cmd = @"
@echo off
call "$(Join-Path $vs 'VC\Auxiliary\Build\vcvars32.bat')" >nul
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /W4 /WX /O2 /MT /LD /utf-8 /Brepro "$root\plugin\zhcn.cpp" /Fo"$out\\" /link /OUT:"$out\zhcn.dll" /IMPLIB:"$out\zhcn.lib" /INCREMENTAL:NO /Brepro
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /W4 /WX /O2 /MT /EHsc /utf-8 /Brepro "$root\tests\plugin_test.cpp" /I"$root\plugin" /Fo"$out\\" /link /OUT:"$out\plugin_test.exe" /INCREMENTAL:NO /Brepro /BASE:0x20000000 /FIXED
exit /b %errorlevel%
"@
$bat = Join-Path $out 'compile.cmd'
[IO.File]::WriteAllText($bat, $cmd, [Text.Encoding]::ASCII)
& $env:ComSpec /d /c $bat
if ($LASTEXITCODE -ne 0) { throw "MSVC failed: $LASTEXITCODE" }
Write-Output "BUILD PASS: zhcn.dll (x86)"
