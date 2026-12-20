# PowerShell 7 with the official ESP-IDF 5.5.2 environment loaded.
# This file builds and verifies a local test image. No board or serial port is accessed.
$ErrorActionPreference = 'Stop'
if (!$env:IDF_PATH -or !$env:IDF_PYTHON_ENV_PATH) { throw 'Load the ESP-IDF 5.5.2 environment.' }
$python = Join-Path $env:IDF_PYTHON_ENV_PATH 'Scripts\python.exe'
$idf = Join-Path $env:IDF_PATH 'tools\idf.py'
$env:IDF_TARGET = 'esp32s3'
$env:CMAKE_BUILD_PARALLEL_LEVEL='3'
Push-Location -LiteralPath $PSScriptRoot
try {
    & $python $idf -B build reconfigure
    if ($LASTEXITCODE -ne 0) { throw 'Configure failed.' }
    & ninja.exe -C build -j 1 bootloader
    if ($LASTEXITCODE -ne 0) { throw 'Bootloader failed.' }
    $env:CMAKE_BUILD_PARALLEL_LEVEL='1'
    & ninja.exe -C build -j 3 all
    if ($LASTEXITCODE -ne 0) { throw 'Application failed.' }
    & $python '.\merge_check.py'
    if ($LASTEXITCODE -ne 0) { throw 'Image verification failed.' }
} finally {
    Pop-Location
}
