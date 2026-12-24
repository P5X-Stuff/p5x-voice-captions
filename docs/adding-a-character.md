# Add a voice-gallery character from scratch

Keep two files per character in the repository.

- **`data/<CodeName>-menu.csv` or `data/<Adjective>-<CodeName>-menu.csv`** is the main working record for mapping, transcriptions, official localization and review notes.
- **`src/Captions/<thiefSn>.json`** contains the English captions the plugin loads at startup. Adding or updating it requires a game restart. No plugin build is needed.

Wind is the worked example. Replace the name and ID for another character. Work in **PowerShell 7** from the repository root. Run the sections in order in the same shell. Everything through export is offline and local. Keep the game files read-only, limit extraction to one character's gallery, and keep the audio, configuration data and model out of Git and release packages. Only the player should launch and test the game.

## 1. Choose a mapping source and set paths

For wording changes alone, update the working CSV using the [export priority](#9-export-and-verify-the-final-captions). If you have the matching `audio.csv`, rerun the export. Otherwise apply the same change to the original sound key in the repository JSON and continue at [step 10](#10-install-and-test-manually). Keep each caption on one line. The plugin handles wrapping at startup.

For recording review or new characters, choose one mapping source.

- **Existing mapping:** use a reviewed `data/*-menu.csv`. The helper checks the character ID and verifies the saved playback cue against its bank, cue ID and wave ID. It reuses the saved original sound key. Choose a refreshed mapping to detect changes in gallery definitions.
- **New or refreshed mapping:** leave the CSV prompt blank. [config.py](../tools/config.py) opens installed `Conf*.bytes` files in memory for read-only queries. The same client supplies the configuration and audio.

Set up the [Python client path](dev-environment.md#python-client-path) and [audio tools](dev-environment.md#audio-tools) before continuing. You can also enter the client path at the prompt for this run.

Run this from the repository root. Enter paths without surrounding quotes. Wind is the example for an existing mapping. For a new character, change the name and ID in step 3.

```powershell
$ErrorActionPreference = 'Stop'
$client = Read-Host 'P5X client folder (leave blank for .local/p5x.py)'
if (!$client) {
    $client = python -B -X utf8 tools/client_path.py
    if ($LASTEXITCODE) { throw 'Set the P5X client path' }
}
$media = Join-Path $client 'OuterPackage\Media\Windows'
$whisper = Read-Host 'Path to whisper-cli.exe'
$model = Read-Host 'Path to the multilingual whisper.cpp model'
$vgm = Read-Host 'Path to vgmstream-cli.exe'
$helper = 'tools/gallery.py'
$run = Join-Path $PWD ('.local/gallery-' + [guid]::NewGuid().ToString('N'))
$csv = Read-Host 'Reviewed CSV path, e.g. data/Wind-menu.csv (leave blank for installed configuration)'
$mapping = @('--client', $client)
if ($csv) { $mapping += @('--csv', $csv) }
```

Use a fresh `$run` for each attempt. When resuming, set it to the existing folder. The helper refuses to overwrite completed stages.

## 2. Validate dependencies before mapping

Run the following check in the same shell. Resolve any errors before continuing.

```powershell
if ($PSVersionTable.PSVersion.Major -lt 7 -or !$IsWindows) { throw 'Use PowerShell 7 on Windows.' }
Get-Command python -CommandType Application -ErrorAction Stop | Out-Null
python -B tools/check-gallery.py @mapping --vgm $vgm --whisper $whisper --model $model
if ($LASTEXITCODE) { throw 'Dependency checks failed. Fix the reported issues and rerun this step.' }
```

[The check](../tools/check-gallery.py) runs a short synthetic audio test, loads the model and checks for a transcription output file. It checks the selected CSV or the six installed databases (DataDefault, DataDevelop, DataBattle, DataText, TranslationEN and TranslationJP) and verifies that Japanese audio files are present. Mapping and extraction verify the actual character's cues, banks and decoding.

## 3. Identify the exact character

After an update, use the installed configuration to list all `ConfThief` rows, including disabled entries and IDs missing English labels. The following optional check requires the installed database dependencies from steps 1–2.

```powershell
python -B -X utf8 $helper find '*' --client $client > "$run-roster.csv"
if ($LASTEXITCODE) { throw 'Roster lookup failed' }
$roster = Import-Csv -LiteralPath "$run-roster.csv"
$roster | Group-Object isOpen -NoElement
$roster | Format-Table sn, name, codeName, model, isOpen
```

`isOpen=1` indicates an enabled definition. A new `ja_*_Thief.acb` bank can belong to a costume or a disabled character. Bank counts cannot establish the roster. With CSV input, mapping only checks previously saved entries.

For advance review of a disabled character such as Koromaru (1491), use installed configuration and run `$mapping += '--include-disabled'` **after** the character lookup below and **before** mapping. This opts in for both `map` and `extract`. The flag only allows the authoring tool to read the selected character's enabled sound definitions. It leaves availability and unlock rules unchanged. When the character releases, rerun mapping without the flag and compare sound keys, recordings and official text with the working CSV.

```powershell
if (!$csv) {
    python -B $helper find Wind @mapping
    if ($LASTEXITCODE) { throw 'Character lookup failed' }
} else {
    Import-Csv -LiteralPath $csv | Select-Object -First 1 thief_sn, character
}
```

Wind is **1051** and Tempest Wind is **1052**. Treat variants as separate characters. Use the ID of the intended version.

```powershell
$sn = 1051
$dir = Join-Path $run "$sn"
python -B $helper map $sn @mapping --out $run
if ($LASTEXITCODE) { throw 'Menu mapping failed' }
$rows = Import-Csv "$dir/map.csv"
$rows | Format-Table row, title, description, sound_key_name_sn, menu_cue, bank, wave_id
$rows | Group-Object sound_key_name_sn | Where-Object Count -gt 1
```

Inspect the list before decoding. Check any repeated sound keys. Keep separate definitions in the CSV when they share a recording, as in Joker’s rows 22 and 23. They must resolve to one identical caption in the JSON. Compare the row count with the selected gallery. Check the names and categories against the intended gallery. The CSV row number is for organizing files. The game can reorder entries when ranks change.

### How to check the mapping

Steps 1–3 below describe discovery from the installed configuration. With CSV input the helper reuses the saved keys and starts at bank verification in step 4.

1. The helper opens the installed databases read-only. Start with enabled `ConfThiefSoundName` definitions. Resolve each `csv` and `fieldName` by thief ID, falling back to the model where appropriate.
2. Resolve `StrVoice.voiceChat`, skill references and numbered variants. Wind uses the three positions in `SupportSkillSn`. A regular skill list uses `skillSn`, and `useSpeSkill` uses `useSpeSkillSn`. Empty fields are skipped. Preserve unlock information from `ConfThiefSound`.
3. **Keep the original `sound_key_name_sn`** for the plugin. Read `ConfSoundKeyName.cueName` into `configured_cue`. The gallery replaces a terminal `_01` or `_1` with `_99` for playback. Only `menu_cue` gets this substitution.
4. Match the exact `menu_cue:bank` line in `ja_CueInfoMap.txt`. A shared bank can contain many unrelated recordings. The helper follows only the selected names through the ACB cue, sequence, track, synth and waveform references to the embedded AWB.

For example, Mona's key `VO_Btl_Mona_BattleStart_01` plays `VO_Btl_Mona_BattleStart_99` in `ja_Mona_Thief`, cue 230, wave 1. The JSON key still ends in `_01`. Repeated display titles such as `System_1` cannot identify an entry.

To inspect a particular mapping, choose the row number in the current CSV.

```powershell
$row = $rows[0]
$cueMap = Join-Path $media 'ja_CueInfoMap.txt'
if (!(Test-Path -LiteralPath $cueMap)) { $cueMap = Join-Path $client 'bin/Media/Windows/ja_CueInfoMap.txt' }
Select-String -LiteralPath $cueMap -SimpleMatch "$($row.menu_cue):"
$row | Format-List *
```

If a definition, cue or bank cannot be resolved, or a cue references multiple waveforms, stop and inspect that case. The helper accepts mono and stereo recordings. Support entries without a resolvable skill are skipped when the support ID list is empty and skill zero is absent. Other invalid skill references stop mapping. It deliberately rejects external streams, ambiguous links and unsupported track events. Do not select the first candidate by guesswork.

## 4. Extract and verify the Japanese recordings

Riddle (1281) has a known exception at `bp42_037_2`. Cue 31 in `ja_Why` references waves 41 and 42. The mapper and extractor intentionally stop here. See the working CSV's review note and verify both alternatives before reusing the shared caption.

```powershell
python -B $helper extract $sn @mapping --vgm $vgm --out $run
if ($LASTEXITCODE) { throw 'Audio extraction failed. Inspect the reported cue or bank.' }
$audio = Import-Csv "$dir/audio.csv"
if ($audio.Count -ne $rows.Count) { throw 'Row count changed' }
if (Compare-Object $rows $audio -Property row,sound_key_name_sn,menu_cue,bank,cue_id,wave_id) {
    throw 'Mapping changed between map and extract'
}
$audio | Format-Table row, title, wav, seconds
```

The command creates numbered pairs such as `01.hca` and `01.wav`, plus `audio.csv`. The WAV path is relative to the CSV folder. The extractor reads the embedded AFS2 ID and offset tables, finds the requested ID, and decodes that clip using **vgmstream-cli r2168** with `-i` to ignore loops. It checks for non-silent 48 kHz mono or stereo 16-bit PCM, accounts for HCA padding, and compares the WAV with a direct ACB decode using the candidate one-based subsong. A mismatch stops the run. Never assume `wave_id + 1` is correct for a different bank.

To replay the decode for one row in a separate file, use the following command and listen locally.

```powershell
& $vgm -i -o "$dir/check-01.wav" "$dir/01.hca"
```

Keep these native WAVs as the listening reference. **Do not decode these HCA files with FFmpeg 7.1.1.** It distorted Mona's audio.

## 5. Prepare temporary Whisper input

Use FFmpeg only on the corrected WAVs. Keep the original numbered WAVs intact.

```powershell
$ja = Join-Path $dir 'whisper'
New-Item -ItemType Directory -Path $ja -Force | Out-Null
$inputs = foreach ($entry in $audio) {
    $source = Join-Path $dir $entry.wav
    $dest = Join-Path $ja $entry.wav
    ffmpeg -v error -xerror -n -i $source -ar 16000 -ac 1 -c:a pcm_s16le $dest
    if ($LASTEXITCODE) { throw "Resampling failed for $source" }
    $dest
}
```

## 6. Transcribe locally with Whisper

### Pass 1 — transcribe individual clips

Use the CLI and multilingual model validated in step 2. Pass all WAV paths in one call so the model loads once.

```powershell
& $whisper -m $model -l ja -t 3 -nt -otxt @inputs 2>&1 |
    Tee-Object -FilePath "$dir/whisper.log"
if ($LASTEXITCODE) { throw 'Whisper failed' }
foreach ($entry in $audio) {
    $text = Join-Path $ja "$($entry.wav).txt"
    if (!(Test-Path -LiteralPath $text)) { throw "Missing transcript for $($entry.wav)" }
    "$($entry.row)  $(Get-Content -LiteralPath $text -Raw -Encoding utf8)"
}
```

If you expect GPU acceleration, check the backend reported in `whisper.log`. Each `whisper/01.wav.txt` is paired by filename with `01.wav`. Whisper supplies a Japanese draft. It does not fill the English column.

### Pass 2 — check consecutive clips together

Use the same character's clips in gallery order. Grouping gives Whisper more context, but it can merge lines or carry words across gaps. Keep the first draft intact. The example uses up to nine consecutive clips per group and aims for at most 26 seconds including 0.45 seconds of silence after each clip. A longer single clip stays intact.

```powershell
$checks = Join-Path $dir ('checks-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $checks | Out-Null
$clips = @($audio)
$groups = @()
$index = for ($i = 0; $i -lt $clips.Count;) {
    $start = $i
    $file = "group-$($clips[$i].row).wav"
    $dest = Join-Path $checks $file
    $sources = @()
    $filters = @()
    $labels = ''
    $time = 0.0
    while ($i -lt $clips.Count -and $i - $start -lt 9) {
        $clip = $clips[$i]
        $end = $time + [double]$clip.seconds
        if ($i -gt $start -and ($end + 0.45 -gt 26)) { break }
        $n = $i - $start
        $sources += '-i', (Join-Path $ja $clip.wav)
        $filters += "[${n}:a:0]apad=pad_dur=0.45[c$n]"
        $labels += "[c$n]"
        [pscustomobject]@{group=$file; row=$clip.row; wav=$clip.wav; start=[math]::Round($time,3); end=[math]::Round($end,3)}
        $time = $end + 0.45
        $i++
    }
    $filters += "${labels}concat=n=$($i - $start):v=0:a=1[out]"
    ffmpeg -v error -xerror -n @sources -filter_complex ($filters -join ';') -map '[out]' -c:a pcm_s16le $dest
    if ($LASTEXITCODE) { throw "Grouping failed for $file" }
    $groups += $dest
}
$index | Export-Csv "$checks/index.csv" -Encoding utf8BOM
& $whisper -m $model -l ja -t 3 -bs 5 -bo 5 -otxt -osrt @groups 2>&1 |
    Tee-Object -FilePath "$checks/check.log"
if ($LASTEXITCODE) { throw 'Grouped transcription failed' }
```

Compare each `group-*.wav.srt` with `index.csv` (approximate seconds within each group) and the individual drafts. Listen to the native WAV to resolve boundaries. Never assign transcript lines to rows by position. Flag disagreements, missing phrases, names and unclear short clips for pass 3.

### Pass 3 — retry uncertain clips at reduced speed

Skip this pass if nothing needs review. Replace the example row numbers with the flagged **row** values from this run's `audio.csv`. Start from the native WAVs. FFmpeg preserves pitch at 80% speed and adds half a second of trailing silence. Increase Whisper's beam size from 5 to 8.

```powershell
$retryRows = @(1, 2)  # Replace with the rows to check
$slow = foreach ($number in ($retryRows | Sort-Object -Unique)) {
    $match = @($audio | Where-Object { $_.row -eq "$number" })
    if ($match.Count -ne 1) { throw "Expected one clip for row $number" }
    $source = Join-Path $dir $match[0].wav
    $dest = Join-Path $checks "row-$number-slow.wav"
    ffmpeg -v error -xerror -n -i $source -af 'atempo=0.8,apad=pad_dur=0.5' -ar 16000 -ac 1 -c:a pcm_s16le $dest
    if ($LASTEXITCODE) { throw "Slow conversion failed for row $number" }
    $dest
}
if (!$slow) { throw 'Select at least one row or skip pass 3' }
& $whisper -m $model -l ja -t 3 -bs 8 -bo 5 -otxt @slow 2>&1 |
    Tee-Object -FilePath "$checks/slow.log"
if ($LASTEXITCODE) { throw 'Slow transcription failed' }
```

Compare `row-*-slow.wav.txt` with both earlier passes and replay the original recording at normal speed. All three passes use the same model and can repeat the same mistake. In steps 7–8, put the reviewed wording in `jap_transcription`, record unresolved alternatives in `review_note` and check official localization before choosing the English caption. Keep the check files under `.local/`.

## 7. Create the repository working CSV and review the audio

Use one working CSV per character throughout review and export. Name it after the code name. If that name is taken, prefix it with the adjective from the variant’s English name. Replace spaces with hyphens.

| Character | Code name | Working CSV | Plugin JSON |
|---|---|---|---|
| Riko | Wind | `data/Wind-menu.csv` | `1051.json` |
| Tempest Riko | Wind | `data/Tempest-Wind-menu.csv` | `1052.json` |
| Tropical Motoha | Closer | `data/Tropical-Closer-menu.csv` | `1032.json` |

Keep the original code name in `character`. For a new character, `draft` creates the working CSV directly from the extraction and first-pass transcripts. It refuses to overwrite an existing file. For an existing character, keep the reviewed CSV and compare fresh transcripts by sound key.

```powershell
if (!$csv) {
    $csvName = (Read-Host 'Working name, e.g. Tempest-Wind').Trim() -replace '\s+', '-'
    $csv = Join-Path $PWD "data/$csvName-menu.csv"
    if (!(Test-Path -LiteralPath $csv)) {
        python -B $helper draft $sn --csv $csv --out $run
        if ($LASTEXITCODE) { throw 'Check the extraction and first-pass transcripts' }
    }
}
$working = @(Import-Csv -LiteralPath $csv)
if (!$working.Count -or ($working | Where-Object { $_.thief_sn -ne "$sn" })) {
    throw "Check the character ID and variant name in $csv"
}
$working | Format-Table row, wav, jap_transcription, eng_transcription
```

Edit **`$csv`** throughout review. Import identifiers as text. Use UTF-8, CSV quoting and one physical line per entry. Preserve the header order, original titles, descriptions, IDs, sound mapping, source and unlock fields. Keep WAVs under `$dir` locally. The `wav` field identifies the recording within that extraction.

1. Listen to each native WAV in full. Correct `jap_transcription` by ear, checking names, homophones, short cries and clipped endings.
2. Write your own English rendering in `eng_transcription`. Preserve the speaker's tone. Keep both transcription columns independent of the official text.
3. Use `review_note` for uncertainty, listening notes, localization evidence and the reason for any departure from the official wording.

## 8. Check official Japanese and English localization

For CSV input, preserve the existing `official_eng`, `official_jap` and review notes. For new strings, use the same installed client as the recording. This example looks up direct matches for the first mapped row. Select a different row as needed. If a translation cannot be verified, leave its official field blank.

```powershell
$row = $rows[0]
@'
import sys
sys.path.insert(0, "tools")
from config import databases

with databases(sys.argv[1]) as db:
    matches = db("DataText").execute(
        "SELECT sn FROM ConfStrVoice WHERE voiceChat IN (?, ?)", sys.argv[2:4])
    for (sn,) in matches:
        for lang in ("JP", "EN"):
            text = db("Translation" + lang).execute(
                f"SELECT strContent FROM ConfStr_{lang} WHERE sn = ?", (sn,)).fetchone()
            print(sn, lang, text[0] if text else "")
'@ | python -B -X utf8 - $client $row.sound_key_name_sn $row.menu_cue
if ($LASTEXITCODE) { throw 'Localization lookup failed' }
```

1. In DataText, run `SELECT sn FROM ConfStrVoice WHERE voiceChat IN (?, ?)` with `sound_key_name_sn` and `menu_cue`. Check any existing `str_voice_sn` against the record. Verify the actual gallery clip, especially for substituted or shared cues.
2. For each candidate, look up the **same** `sn` in both translation databases. Read `SELECT strContent FROM ConfStr_JP WHERE sn = ?` in TranslationJP and the equivalent query on `ConfStr_EN` in TranslationEN. Never pair languages by row position.
3. If there is no direct link, search Japanese dialogue for the full corrected transcription. Normalize width (NFKC), whitespace and punctuation for comparison only. Confirm the speaker through `ConfStr.heads` and check the context against the recording. Also check character-specific fields such as `ConfThief_JP.fiveStarLinesOne` by thief ID and the same field in `ConfThief_EN`. A short phrase or similar meaning alone is insufficient.
4. Prefer a verified direct link over a text match. Record the table, ID and match method in `review_note`. Put confirmed strings in `official_eng` and `official_jap`. Leave missing, placeholder or ambiguous values empty. Preserve wording and punctuation. Flatten display line breaks to spaces in English and join Japanese lines without adding spaces.
5. Replay the WAV alongside both versions. Check questions versus commands, omitted words, names, terminology and tone. Correct genuine transcription errors. Keep differences in localization separate. **Prefer the verified official English for the final JSON caption** when it fits the clip. Otherwise use the reviewed English rendering or a deliberate edit and document the choice. Resolve doubts before export.

For example, Wind's `VO_bp_Wind_HLPrompt_03` links to `sn` 1211303. The official Japanese ends in a question mark (`美麗に決めて差し上げて？`). The paired English is “Ready to show your stuff?” The punctuation is easy to miss in a short recording.

## 9. Export and verify the final captions

The exporter uses the first nonblank field in the order `caption_override` → `official_eng` → `eng_transcription`. Leave the last CSV column, `caption_override`, empty unless you want to specify the exact final caption. Preserve the source wording in the other columns. The exporter ignores `review_note`, which records the reason for the edit.

For example, Fox's `VO_Sys_Thief_Fox_03` has the override “This could be inspiring.” to correct a typo. Tempest Wind's `bp515_004_1` uses “Let’s begin the battle.” to match the recording. If a sound key occurs more than once, all rows must resolve to the same caption.

```powershell
python -B $helper export $sn --csv $csv --out $run
if ($LASTEXITCODE) { throw 'Check the flagged row or an existing export' }
$json = Join-Path $dir "$sn.json"
$existing = "src/Captions/$sn.json"
if (Test-Path -LiteralPath $existing) {
    git diff --no-index -- $existing $json
    if ($LASTEXITCODE -gt 1) { throw 'Could not compare captions' }
}
```

The exporter checks the character, sound keys, playback cues, banks, cue and wave IDs against this run’s `audio.csv`. Review the output against the recordings and notes. Preserve earlier deliberate edits, including Tempest Wind’s battle line `bp515_004_1`. To retry, move the previous export out of `$dir` first. Keep the reviewed CSV and JSON together in version control. Only the JSON goes into the plugin.

## 10. Install and test manually

### Prepare the repository copy

After reviewing the step 9 diff, put the approved JSON in `src/Captions/<thiefSn>.json`. Keep any unrelated edits. Run the [offline tests](dev-environment.md#offline-tests) from the repository root before deployment. The filename must match the positive integer `thiefSn` inside the file. Count unique sound keys when checking totals, since several CSV rows can share a caption.

### Compare the installed copy

Deploy only when requested, with the game closed. For a caption-only update, use the installed plugin and change only the requested JSON. No release commit or tag is needed unless requested. For a plugin update, follow [Publish to the local game](../README.md#publish-to-the-local-game). The P5X profile adds missing JSON files and leaves existing ones untouched.

Use the `$client` and `$sn` from steps 1 and 3. For a wording-only edit in a fresh shell, set them to the client folder and numeric character ID first. The following commands prepare a candidate under `.local/` and leave the installation unchanged.

```powershell
$ErrorActionPreference = 'Stop'
$plugin = Join-Path $client 'pc\BepInEx\plugins\VoiceCaptions'
$destination = Join-Path $plugin "Captions/$sn.json"
if (!(Test-Path -LiteralPath "$plugin/P5XVoiceCaptions.dll" -PathType Leaf)) {
    throw 'Check the client path and plugin installation'
}
$stage = New-Item -ItemType Directory -Path ".local/install-$sn-$([guid]::NewGuid())"
$candidate = Join-Path $stage.FullName "$sn.json"
$backup = Join-Path $stage.FullName 'original.json'
Copy-Item -LiteralPath "src/Captions/$sn.json" -Destination $candidate
if (Test-Path -LiteralPath $destination) {
    Copy-Item -LiteralPath $destination -Destination $backup
    git diff --no-index -- $backup $candidate
    if ($LASTEXITCODE -gt 1) { throw 'Could not compare installed captions' }
}
$stage.FullName
```

For a **new file**, review the candidate. For an **existing file**, skip copying if identical. Otherwise compare by original sound key and merge unrelated installed edits into the candidate. Keep the backup unchanged. If both versions changed the same line and the intended wording is unclear, resolve it before copying.

### Install and verify

Run this block only after approving the candidate. Keep the staging folder until the player has verified the update.

```powershell
$reviewed = Get-Content -LiteralPath $candidate -Raw | ConvertFrom-Json -AsHashtable
if ($reviewed.thiefSn -ne $sn -or !$reviewed.captions.Count) { throw 'Check the candidate ID and captions' }
if (Test-Path -LiteralPath $backup) {
    if ((Get-FileHash -LiteralPath $destination).Hash -ne (Get-FileHash -LiteralPath $backup).Hash) {
        throw 'Installed file changed during review. Compare again.'
    }
} elseif (Test-Path -LiteralPath $destination) {
    throw 'A file appeared during review. Compare again.'
}
$approved = Get-FileHash -LiteralPath $candidate -Algorithm SHA256
Copy-Item -LiteralPath $candidate -Destination $destination
if ((Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash -ne $approved.Hash) {
    throw 'Installed captions differ from the approved copy'
}
```

### Player checks and rollback

The player performs these checks after restarting the game.

1. In `client/pc/BepInEx/LogOutput.log`, find `Voice Captions <version> loaded. Characters: N, captions: M.` Compare the totals with the installed catalog. Check for `Skipping <ID>.json` and gallery warnings.
2. On the **first open**, check an unlocked row before selecting it. Select it, play the line and then select another row. The same correct caption must appear in both the unselected and selected title states.
3. Scroll both ways. Switch to another character and back. Repeat the **unselected and selected** checks on both characters. Check that no title carries over from the previous character.
4. Confirm locked rows retain their native titles and unlock requirements. Check that category labels and playback are unchanged.

To roll back, close the game. For a new file, move only that JSON out of `Captions`. For an update, restore `original.json` to the original `<thiefSn>.json` path and compare its SHA-256 with the backup. Restart and recheck the gallery.

