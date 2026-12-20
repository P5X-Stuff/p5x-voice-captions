param([Parameter(Mandatory)][string]$Version)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$work = Join-Path $root "artifacts/work-$([guid]::NewGuid())"
$bundle = Join-Path $work 'standalone'
$plugin = Join-Path $bundle 'BepInEx/plugins/VoiceCaptions'
dotnet publish "$root/src/P5XVoiceCaptions.csproj" -c Release -p:PublishProfile=P5XBundle `
    "-p:Version=$Version" "-p:PublishDir=$bundle/"
if ($LASTEXITCODE) { throw 'Publish failed' }
$dll = Get-Item "$plugin/P5XVoiceCaptions.dll"
if ($dll.VersionInfo.ProductVersion -ne $Version) { throw 'Incorrect DLL version' }
$expected = @('P5XVoiceCaptions.dll') + @(Get-ChildItem "$root/src/Captions/*.json" | ForEach-Object { "Captions/$($_.Name)" })
$actual = Get-ChildItem -LiteralPath $plugin -File -Recurse | ForEach-Object {
    [IO.Path]::GetRelativePath($plugin, $_.FullName).Replace('\','/')
}
if (Compare-Object $expected $actual) { throw 'Unexpected plugin contents' }
if (!(Test-Path "$bundle/winhttp.dll")) { throw 'Missing loader' }

# The default BepInEx console interferes with the game
$config = Get-Content -LiteralPath "$bundle/BepInEx/config/BepInEx.cfg" -Raw
if ($config -cnotmatch '^\[Logging\.Console\]\s+Enabled\s*=\s*false\s*$') {
    throw 'Expected the standalone config to disable only the BepInEx console'
}

# Both archives extract directly into the game's client/pc directory.
$mod = Join-Path $work 'mod-only'
New-Item -ItemType Directory "$mod/BepInEx/plugins" -Force | Out-Null
Copy-Item -LiteralPath $plugin -Destination "$mod/BepInEx/plugins" -Recurse
foreach ($kind in 'mod-only','standalone') {
    $out = "$root/artifacts/P5XVoiceCaptions-$Version-$kind.zip"
    [IO.Compression.ZipFile]::CreateFromDirectory("$work/$kind", $out)
    Get-FileHash $out
}
