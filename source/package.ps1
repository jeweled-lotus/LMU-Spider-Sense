$ErrorActionPreference='Stop'
$hud=$PSScriptRoot
$out=$hud
$wk=Join-Path $hud 'build'
$null=New-Item -ItemType Directory -Force "$hud/share"
$stage="$hud/dist/LMU Spider Sense"
$setupexe=Join-Path $out "share/LMU Spider Sense Setup.exe"
$compiler="$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
Copy-Item "$hud/Setup.cs","$hud/package.ps1" "$stage/source" -Force
$files=Get-ChildItem -LiteralPath $stage -File -Recurse |Where-Object {$_.FullName -ne "$stage\Uninstall.exe"}
$files|ForEach-Object {$_.FullName.Substring($stage.Length+1)}|Set-Content "$wk/files.txt" -Encoding utf8
$opts=@('/nologo','/target:winexe','/codepage:65001','/platform:x64','/optimize+','/r:System.IO.Compression.dll','/r:Microsoft.CSharp.dll',"/win32icon:$hud\spider.ico")
& $compiler @opts /define:REMOVE "/resource:$wk\files.txt,files" "/out:$stage\Uninstall.exe" "$hud\Setup.cs"
if($LASTEXITCODE){throw 'remove compile failed'}
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip=Join-Path $wk ('bundle-'+[guid]::NewGuid().ToString('N')+'.zip')
[IO.Compression.ZipFile]::CreateFromDirectory($stage,$zip)
& $compiler @opts "/resource:$zip,payload" "/out:$setupexe" "$hud\Setup.cs"
if($LASTEXITCODE){throw 'setup compile failed'}
Get-Item $setupexe|Select-Object FullName,Length
$p=Start-Process -FilePath $setupexe -ArgumentList '/verify' -WindowStyle Hidden -PassThru -Wait
if($p.ExitCode){throw "Verification failed $($p.ExitCode)"}
"PASS extraction & installed overlay smoke test"