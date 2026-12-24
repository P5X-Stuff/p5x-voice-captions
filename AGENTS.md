# Character authoring

- See [Development environment](docs/dev-environment.md) for local paths and prerequisites. Follow [Adding a character](docs/adding-a-character.md). Run its dependency check before mapping, extraction or transcription.
- Use `data/*-menu.csv` as the working record. For variants with a shared codename, use the adjective and codename with spaces replaced by hyphens, as in `Tempest-Wind-menu.csv`.
- Check transcriptions against the recording and official Japanese and English text. Prefer verified official English when it fits. Record uncertainty and deliberate departures in `review_note`. Ask the user about unresolved ambiguities.
- Set `caption_override` to the exact final caption for exceptions. Export uses the first nonblank value in `caption_override`, `official_eng`, then `eng_transcription`.
- Keep final captions on one line in `src/Captions/<thiefSn>.json`. Use the original gallery sound key. The plugin handles wrapping.

# Game interaction and verification

- Treat game assets as read-only. Never launch or control the game. The user performs in-game testing.
- Preserve locked entries, unlock requirements, category labels and playback. Check both title states on first open and after switching characters during manual testing.
- For catalog or gallery changes, run the offline tests from the repository root with .NET 6 and Lua 5.1. The first command generates data for the second.

```powershell
dotnet run --project tests/CatalogTests.csproj
lua tests/gallery.lua
```

# Repository hygiene

- Keep machine-specific paths and local configuration out of tracked files. Use `.local/` for temporary authoring files.
- Exclude extracted assets, recordings, database exports, models, binaries and build outputs from commits. Keep authoring data and tools out of release packages.

# Publishing

- Deploy to the game only when requested and with the game closed. Follow the [build and publish instructions](README.md#build).
- The P5X profile preserves existing installed JSON files. For requested caption updates, follow [Install and test manually](docs/adding-a-character.md#10-install-and-test-manually) to compare the affected files, preserve unrelated local edits and verify the installed captions.
- For a data-only deployment without a new version, skip the release commit and tag unless explicitly requested.
- For each new version published, verify the installed DLL version and SHA-256 against the Release build. After successful verification, automatically create a local Git commit containing only the release changes and an annotated tag named `v<version>` on that commit. Verify the tag points to the release commit.
- Never move an existing release tag or push remotely without explicit user authorization.
