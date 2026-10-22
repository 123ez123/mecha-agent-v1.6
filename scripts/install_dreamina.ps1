$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$installDirectory = Join-Path $projectRoot '.tools\dreamina'
$downloadBase = 'https://lf3-static.bytednsdoc.com/obj/eden-cn/psj_hupthlyk/ljhwZthlaukjlkulzlp'
New-Item -ItemType Directory -Path $installDirectory -Force | Out-Null
Invoke-WebRequest -Uri "$downloadBase/dreamina_cli_beta/dreamina_cli_windows_amd64.exe" -OutFile (Join-Path $installDirectory 'dreamina.exe.part')
Move-Item -LiteralPath (Join-Path $installDirectory 'dreamina.exe.part') -Destination (Join-Path $installDirectory 'dreamina.exe') -Force
Invoke-WebRequest -Uri "$downloadBase/dreamina_cli_beta/SKILL.md" -OutFile (Join-Path $installDirectory 'SKILL.md')
& (Join-Path $installDirectory 'dreamina.exe') version
