# P5X Voice Captions

Shows English captions in the P5X voice gallery for unlocked lines. Locked
entries, category labels and voice playback stay unchanged.

![English captions in the P5X voice gallery for nine characters](voice-menu-demo.jpg)

## Install on Windows

Tested on Steam. Other Windows versions should also work.

### [Download the latest release](https://github.com/P5X-Stuff/p5x-voice-captions/releases/latest)

Close the game and locate the folder containing **both `P5X.exe` and `UnityPlayer.dll`**.

In **Steam**, right-click P5X, select **Manage → Browse local files**,
then open `client\pc`.

### Stock game? Use Standalone

Extract `*-standalone.zip` into the game folder. It includes BepInEx and the mod.

### Using P5XTES or BepInEx? Use Mod-only

Extract `*-mod-only.zip` into the game folder. P5XTES already includes BepInEx.

To install BepInEx separately, first extract
[BepInEx 6 build 785 for Windows x64 IL2CPP](https://builds.bepinex.dev/projects/bepinex_be/785/BepInEx-Unity.IL2CPP-win-x64-6.0.0-be.785%2B6abdba4.zip)
into the game folder, then extract the mod-only ZIP into the same folder.

### Verify either installation

Check that the key files are in the following locations. The mod-only ZIP
adds just the `VoiceCaptions` folder and its contents to your existing
BepInEx installation.

```text
<game folder>\
├── P5X.exe
├── UnityPlayer.dll
├── GameAssembly.dll
├── UnityCrashHandler64.exe
├── winhttp.dll
├── doorstop_config.ini
├── dotnet\
└── BepInEx\
    ├── core\
    │   ├── BepInEx.Core.dll
    │   └── ...
    └── plugins\
        └── VoiceCaptions\
            ├── P5XVoiceCaptions.dll
            └── Captions\
                ├── 1011.json
                ├── 1021.json
                └── ...
```

If captions are missing, search `BepInEx\LogOutput.log` for `Voice Captions`.

When upgrading from a ZIP, back up any edited caption files outside the
plugin folder before extracting. Merge your changes into the updated files
and restart the game.

To uninstall, close the game and move `VoiceCaptions` out of `BepInEx\plugins`.

## Caption layout

Long captions can use up to two lines by default. After the first launch,
edit `BepInEx\config\p5x.voicecaptions.cfg` and restart the game to apply changes.

```ini
[Captions]
EnableMultiline = true
MaxLines = 2
```

Set `EnableMultiline = false` or `MaxLines = 1` for single-line captions.

## Build

Follow the [development environment guide](docs/dev-environment.md) for build tools,
local paths and offline tests. The default build works without an installed game.
From the repository root, run

```powershell
dotnet build -c Release
```

The DLL and captions go to `src\bin\Release\net6.0`.
For caption work, see [Adding a character](docs/adding-a-character.md).

## Publish to the local game

Close the game, [configure the installed game references](docs/dev-environment.md#installed-game-references)
and run

```powershell
dotnet publish src/P5XVoiceCaptions.csproj -c Release -p:PublishProfile=P5X
```

The **P5X** profile replaces the DLL under `BepInEx\plugins\VoiceCaptions`
and adds missing caption files. It preserves existing JSON files.
For caption-only changes, follow [Install and test manually](docs/adding-a-character.md#10-install-and-test-manually)
to compare, merge and verify the affected files without rebuilding.

Local builds default to `yyyy.M.d-dev` using the UTC date. After publishing,
verify the installed DLL's product version and SHA-256 against
`src\bin\Release\net6.0\P5XVoiceCaptions.dll`. The [GitHub Actions release
workflow](.github/workflows/build.yml) assigns the release version and tags
the tested commit.

To publish a GitHub release, open **Actions → Build and release → Run workflow**.
Enter a title and an optional description. The workflow appends the UTC date
to the title, for example `New character captions [2027.01.05]`. Same-day
revisions keep their suffix in the version, tag and ZIP filenames. The display
title always ends with the date.

## Publish a Windows bundle

The **P5XBundle** profile uses the same verified BepInEx download and cache.

```powershell
dotnet publish src/P5XVoiceCaptions.csproj -c Release -p:PublishProfile=P5XBundle
```

The profile checks the ZIP's SHA-256 and packages the loader, plugin and
all captions. Start with an empty `artifacts\P5XBundle` folder to avoid
including stale files. Distribute its **contents** for a clean install.
