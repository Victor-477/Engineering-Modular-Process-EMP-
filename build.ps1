# build.ps1 - testa e compila o EMP e os plugins para executaveis Windows nativos.
#
#   powershell -ExecutionPolicy Bypass -File build.ps1
#
# Rota com gcc (MinGW): .cryo -> bytecode .pyro -> C (AOT) -> gcc -> .exe
# Rota sem gcc:         .cryo -> bytecode .pyro -> VM Go + bytecode anexado
#                       (cryoc bundle) -> .exe
# O emp e os plugins usam sempre a segunda: o runtime C nao tem
# pbkdf2_sha256 (senhas) nem db_* (banco).
# Nos dois casos o .exe nao precisa de Python, Go nem C para rodar.
#
# Precisa do toolchain na branch dev (natives de criptografia 120-125 e de banco,
# certificado e HTTP 126-135) e das bibliotecas @std/payments e @std/qr (ver
# toolchain/LEIAME.md).
#
# CRYO_HOME aponta para o checkout do toolchain (pastas Burnout/, Cryo/, Pyro/).
# Padrao: a pasta acima deste repositorio.

$ErrorActionPreference = "Stop"
$emp = $PSScriptRoot
$cryo = $env:CRYO_HOME
if (-not $cryo) { $cryo = Split-Path -Parent $emp }
if (-not (Test-Path "$cryo\Burnout\cryoc.py")) {
    throw "toolchain Cryo nao encontrado em '$cryo' - defina CRYO_HOME"
}
$cryoc = "$cryo\Burnout\cryoc.py"
$pyro  = "$cryo\Burnout\pyro.py"
Set-Location $emp

# O gcc do MinGW falha em silencio se uma DLL anterior no PATH o encobrir.
$env:PATH = "C:\MinGW\bin;C:\Windows\system32;C:\Windows;" + $env:PATH

New-Item -ItemType Directory -Force "$emp\build" | Out-Null

$gcc = Get-Command gcc -ErrorAction SilentlyContinue
if ($gcc) { Write-Host "== executaveis via AOT C ($($gcc.Source))" }
else      { Write-Host "== sem gcc: executaveis via cryoc bundle (VM Go + bytecode)" }

function Build-Exe([string]$fonte, [string]$nome, [bool]$aot = $true) {
    Write-Host "== $fonte -> build\$nome.exe"
    if ($gcc -and $aot) {
        python $pyro build $fonte -o "build/$nome.exe"
        if ($LASTEXITCODE -ne 0) { throw "build de $nome falhou" }
        return
    }
    python $cryoc $fonte --backend pyro --no-banner -o "build/$nome.pyro"
    if ($LASTEXITCODE -ne 0) { throw "compilacao de $nome falhou" }
    # A VM que o --backend pyro acabou de conferir; a pre-compilada em
    # Pyro\vm pode ser antiga e nao ter as natives novas.
    python $cryoc bundle "build/$nome.pyro" --vm "$cryo\build\pyrovm.exe" -o "build/$nome.exe"
    if ($LASTEXITCODE -ne 0) { throw "bundle de $nome falhou" }
    Remove-Item -Force "build/$nome.pyro"
}

Write-Host "== campos de struct (L-23)"
python tools/verificar_campos.py
if ($LASTEXITCODE -ne 0) { throw "ha acesso a campo de struct que nao existe" }

Write-Host "== testes do nucleo (VM Pyro)"
python $cryoc tests/test_nucleo.cryo --backend pyro --run -o build/testes.pyro
if ($LASTEXITCODE -ne 0) { throw "testes do nucleo falharam" }

Write-Host "== testes de eventos (cryoc test)"
python $cryoc test tests/test_eventos.cryo --backend pyro
if ($LASTEXITCODE -ne 0) { throw "testes de eventos falharam" }

Write-Host "== testes de etapas e roteiros (cryoc test)"
python $cryoc test tests/test_etapas.cryo --backend pyro
if ($LASTEXITCODE -ne 0) { throw "testes de etapas falharam" }

foreach ($t in @("pedidos", "estoque", "oee", "mrp", "programacao", "lotes", "custos", "manutencao", "turnos", "relatorios", "coleta", "arquivamento", "integracao", "usuarios", "persist", "nfe", "financeiro")) {
    Write-Host "== testes de $t (cryoc test)"
    python $cryoc test "tests/test_$t.cryo" --backend pyro
    if ($LASTEXITCODE -ne 0) { throw "testes de $t falharam" }
}

Build-Exe src/main.cryo emp $false
Build-Exe src/landing.cryo landing
Get-ChildItem "$emp\plugins_src" -Directory | ForEach-Object {
    Build-Exe "plugins_src/$($_.Name)/$($_.Name).cryo" $_.Name $false
}

Write-Host "== teste HTTP da landing page (tests/test_landing_http.py)"
python tests/test_landing_http.py
if ($LASTEXITCODE -ne 0) { throw "teste da landing page falhou" }

Remove-Item -Force -ErrorAction SilentlyContinue "$emp\build\testes.pyro"
Get-ChildItem "$emp\build\*.exe" | Select-Object Name, Length
