# Set up the development environment

Run commands from the repository root. Choose the sections for your task. A default build and the offline tests work without P5X installed.

| Task | Setup |
|---|---|
| Build the plugin or a Windows bundle | [Build tools](#build-tools) |
| Check caption or gallery changes | [Offline tests](#offline-tests) |
| Edit wording in an existing CSV and JSON | A UTF-8 editor, the [caption selection rules](adding-a-character.md#9-export-and-verify-the-final-captions) and [offline tests](#offline-tests) |
| Install a reviewed caption file | Git for comparing files, PowerShell 7 and an [installed plugin](adding-a-character.md#10-install-and-test-manually) |
| Map or review recordings | [Python client path](#python-client-path) and [audio tools](#audio-tools) |
| Build against installed assemblies or publish to the game | [Build tools](#build-tools) and [installed game references](#installed-game-references) |

## Local settings

The two settings are independent. If you use both, point them at the same installation. Replace the example paths below with yours. In Steam, **Manage → Browse local files** opens the folder containing `client`.

| Setting | Persistent file | What it points to |
|---|---|---|
| `P5X_CLIENT` | `.local/p5x.py` | The `client` folder containing `OuterPackage` |
| `P5X_BEPINEX_CORE` | `.local/BepInEx.props` | The `client\pc\BepInEx\core` folder containing `BepInEx.Core.dll` |

Create the Git-ignored directory if needed. Keep machine-specific paths, tools, models and working files out of commits and release packages.

```powershell
New-Item -ItemType Directory -Force -Path .local | Out-Null
```

### Python client path

For repeated runs, put this line in `.local/p5x.py`. The [path helper](../tools/client_path.py) executes the file as Python, so use only trusted settings.

```python
P5X_CLIENT = r"X:\Games\P5X\client"
```

Check the saved path from PowerShell. The helper verifies that the directory exists. The gallery dependency check verifies the media files.

```powershell
python -B tools/client_path.py
```

Pass `--client` to `check-gallery.py`, `config.py` or `gallery.py find`, `map` and `extract` to override the saved client. The helper does not read shell environment variables or search Steam libraries. Commands that need a client fail if neither path is available.

The default configuration and media folders are `OuterPackage/Config/Windows` and `OuterPackage/Media/Windows` under that client. For a direct configuration lookup, `config.py --dir` accepts the folder containing the `Conf*.bytes` files. For mapping or extraction, `--media` overrides only the audio folder. With `--csv` and `--media` together, the gallery helper needs no client setting.

### Installed game references

The [plugin project](../src/P5XVoiceCaptions.csproj) reads `P5X_BEPINEX_CORE` as an MSBuild property. For a persistent setting, save the following as `.local/BepInEx.props`.

```xml
<Project>
  <PropertyGroup>
    <P5X_BEPINEX_CORE>X:\Games\P5X\client\pc\BepInEx\core</P5X_BEPINEX_CORE>
  </PropertyGroup>
</Project>
```

For one PowerShell session, set the environment variable before building or publishing. A nonempty value takes precedence over the props file.

```powershell
$env:P5X_BEPINEX_CORE = (Get-Item -LiteralPath (Read-Host 'Path to BepInEx\core')).FullName
```

Check for `BepInEx.Core.dll` and `BepInEx.Unity.IL2CPP.dll` in `core`. The adjacent `interop` folder must contain `Assembly-CSharp.dll`, `Il2Cppmscorlib.dll` and `UnityEngine.CoreModule.dll`. BepInEx generates these on the player's first launch. See [Windows installation](../README.md#install-on-windows) if BepInEx is missing.

To return to the default build, clear the session variable and move the props file aside if present. The [local publish profile](../README.md#publish-to-the-local-game) requires the installed references and derives its destination from the selected `core` folder.

## Build tools

Install a .NET SDK with the .NET 6 targeting pack. Use PowerShell 7 for the Windows packaging scripts. Check the available SDKs with `dotnet --list-sdks`, then follow the [build instructions](../README.md#build).

With no installed references configured, the first build downloads BepInEx build 785, verifies its SHA-256 and caches it under `.local/` for offline builds. The compiler uses the Unity and P5X signatures in [build/interop](../build/interop). The Windows bundle also uses the verified loader archive.

## Offline tests

Install the .NET 6 SDK and runtime and Lua 5.1. Check `dotnet --list-runtimes` for `Microsoft.NETCore.App 6.0.x` and `lua -v` for Lua 5.1. If your executable is named `lua5.1`, use that name below.

```powershell
dotnet run --project tests/CatalogTests.csproj
if ($LASTEXITCODE) { throw 'Catalog tests failed' }
lua tests/gallery.lua
if ($LASTEXITCODE) { throw 'Gallery tests failed' }
```

Run them in order. The catalog test generates `tests/obj/catalog.lua` for the gallery test. For release version changes, install Node.js and run `node --test tests/version.cjs` as in [CI](../.github/workflows/build.yml).

## Audio tools

Use Windows x64 and PowerShell 7 for the [character authoring workflow](adding-a-character.md). Keep enough free space under `.local/` for extracted clips, converted WAVs and transcripts.

| Tool or input | Setup |
|---|---|
| 64-bit Python 3.11+ | Put `python` on PATH. Use a build with SQLite deserialization support. Tested with 3.13.5. |
| FFmpeg | Put `ffmpeg` on PATH for WAV conversion. Tested with 7.1.1. |
| vgmstream CLI | Keep `vgmstream-cli.exe` with its supporting DLLs. Tested with r2168. |
| whisper.cpp | Keep `whisper-cli.exe` with its backend DLLs and use a multilingual model. Tested with b5907 and `ggml-large-v3-q5_0.bin`. CPU builds work. CUDA builds need compatible drivers and runtime libraries. |
| Japanese media | Check for `ja_*.acb` in `client\OuterPackage\Media\Windows`. The tools look for `ja_CueInfoMap.txt` there first, then in `client\bin\Media\Windows`. |
| Manual review | Use a WAV player and a UTF-8 CSV editor. BepInEx and Voice Captions are only needed for the final in-game check. |

For installed configuration lookups, install `cryptography` in the Python environment used by the tools. From the repository root, create the environment once and activate it again in each new PowerShell session.

```powershell
python -m venv .local/venv
. .\.local\venv\Scripts\Activate.ps1
python -m pip install cryptography
```

With the client path configured, check the reader with `python -B tools/config.py DataDevelop TranslationEN`. It lists matching tables without writing database files. Reusing an existing CSV for mapping or extraction works without `cryptography`.

Choose a [mapping source](adding-a-character.md#1-choose-a-mapping-source-and-set-paths) and run the [dependency check](adding-a-character.md#2-validate-dependencies-before-mapping) before mapping, extraction or transcription.
