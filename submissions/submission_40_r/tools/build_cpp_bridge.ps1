$ErrorActionPreference = 'Stop'
$compiler = 'C:\msys64\ucrt64\bin\g++.exe'
if (-not (Test-Path -LiteralPath $compiler)) { throw "MSYS2 UCRT64 g++ not found: $compiler" }
$env:PATH = 'C:\msys64\ucrt64\bin;' + $env:PATH
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    & $compiler -O3 -std=c++17 -shared -static -o tools/cpp_bridge.dll tools/cpp_bridge.cpp
    if ($LASTEXITCODE -ne 0) { throw "C++ bridge build failed with exit code $LASTEXITCODE" }
} finally {
    Pop-Location
}
