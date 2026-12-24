# Add a voice-gallery character from scratch

Keep two files per character in the repository.

- **`data/<CodeName>-menu.csv` or `data/<Adjective>-<CodeName>-menu.csv`** is the main working record for mapping, transcriptions, official localization and review notes.
- **`src/Captions/<thiefSn>.json`** is the small English caption file read by Voice Captions v0.5.0 and later. Adding it requires a restart. No plugin build is needed.

Wind is the worked example. Replace the name and ID for another character. Work in **PowerShell 7** from the repository root. Run the sections in order in the same shell. Everything through export is offline and local. Keep the game files read-only, limit extraction to one character's gallery, and keep the audio, configuration data and model out of Git and release packages. Only the player should launch and test the game.

## 1. Choose a mapping source and set paths

For wording changes alone, edit the working CSV and the corresponding JSON. No extraction tools are needed. Keep captions on one line in the JSON. Voice Captions v1.1.0 handles wrapping at startup.

For recording review or new characters, choose one mapping source.

- **Existing mapping:** use a reviewed `data/*-menu.csv`. The helper checks the character ID, original key, playback cue, bank, cue ID and wave ID. It cannot discover new entries from an old CSV.
- **New mapping:** supply authorized plain SQLite exports with the game's table names and columns. [config.py](../tools/config.py) opens them read-only. Place `ConfDataDefault.sqlite`, `ConfDataDevelop.sqlite`, `ConfDataBattle.sqlite`, `ConfDataText.sqlite`, `ConfTranslationEN.sqlite` and `ConfTranslationJP.sqlite` together outside version control. These exports are not included. Installed game files alone do not provide this input.

Run this from the repository root. Enter paths without surrounding quotes. Wind is the example for an existing mapping. For a new character, set `$tables` to your export directory and change the name and ID in step 3.

```powershell
$ErrorActionPreference = 'Stop'
$client = Join-Path (Read-Host 'P5X installation folder containing client') 'client'
$media = Join-Path $client 'OuterPackage\Media\Windows'
$whisper = Read-Host 'Path to whisper-cli.exe'
$model = Read-Host 'Path to the multilingual whisper.cpp model'
$vgm = Read-Host 'Path to vgmstream-cli.exe'
$helper = 'tools/gallery.py'
$run = Join-Path $PWD ('.local/gallery-' + [guid]::NewGuid().ToString('N'))
$tables = Read-Host 'SQLite export directory (leave blank for CSV)'
$mapping = if ($tables) { '--tables', $tables } else { '--csv', 'data/Wind-menu.csv' }
```

Use a fresh `$run` for each attempt. When resuming, set it to the existing folder. The helper refuses to overwrite completed stages.

## 2. Validate dependencies before mapping

| Requirement | What the workflow uses |
|---|---|
| Windows x64 and PowerShell 7 | Commands and UTF-8 CSV handling in this guide |
| 64-bit Python 3.11+ on PATH | Tested with 3.13.5. Use the standard library including SQLite. No pip packages are needed. |
| FFmpeg on PATH | Tested with 7.1.1. Converts decoded WAVs to 16 kHz mono PCM. |
| vgmstream CLI | Tested with r2168. Keep the executable and its supporting DLLs together. |
| whisper.cpp CLI and a multilingual model | Tested with b5907 and `ggml-large-v3-q5_0.bin`. Keep the CLI's backend DLLs together. A CUDA build needs compatible drivers and runtime libraries. A CPU build can also run the workflow. |
| Mapping source | One reviewed CSV or the six read-only SQLite files in step 1. |
| Installed game data | Keep `$media` pointed at the Japanese ACB banks under `client/OuterPackage/Media/Windows`. The checker and mapper look for `ja_CueInfoMap.txt` there first, then under `client/bin/Media/Windows` if absent. [reader.py](../tools/reader.py) parses the embedded CRI tables. |
| Repository and storage | `tools/gallery.py` and writable space in `.local` for temporary audio and review files. |

Run the following check in the same shell. Resolve any errors before continuing.

```powershell
if ($PSVersionTable.PSVersion.Major -lt 7 -or !$IsWindows) { throw 'Use PowerShell 7 on Windows.' }
Get-Command python -CommandType Application -ErrorAction Stop | Out-Null
python -B tools/check-gallery.py @mapping --vgm $vgm --client $client --whisper $whisper --model $model
if ($LASTEXITCODE) { throw 'Dependency checks failed. Fix the reported issues and rerun this step.' }
```

[The check](../tools/check-gallery.py) runs a short synthetic audio test, loads the model and checks for a transcription output file. It checks the selected CSV or the basic SQLite schema and verifies that Japanese audio files are present. Mapping and extraction verify the actual character's cues, banks and decoding. Use a WAV player and a UTF-8 CSV editor for manual review. BepInEx and Voice Captions are only needed for the final in-game check.

## 3. Identify the exact character

After an update, use matching current SQLite exports to list all `ConfThief` rows, including disabled entries and IDs missing English labels. The following optional check requires the tables workflow from steps 1–2.

```powershell
python -B -X utf8 $helper find '*' --tables $tables > "$run-roster.csv"
if ($LASTEXITCODE) { throw 'Roster lookup failed' }
$roster = Import-Csv -LiteralPath "$run-roster.csv"
$roster | Group-Object isOpen -NoElement
$roster | Format-Table sn, name, codeName, model, isOpen
```

`isOpen=1` indicates an enabled definition. A new `ja_*_Thief.acb` bank can belong to a costume or a disabled character. Bank counts cannot establish the roster. With CSV input, mapping only checks previously saved entries.

```powershell
if ($tables) {
    python -B $helper find Wind @mapping
    if ($LASTEXITCODE) { throw 'Character lookup failed' }
} else {
    Import-Csv -LiteralPath $mapping[1] | Select-Object -First 1 thief_sn, character
}
```

Wind is **1051** and Tempest Wind is **1052**. Treat variants as separate characters. Use the ID of the intended version.

```powershell
$sn = 1051
$dir = Join-Path $run "$sn"
python -B $helper map $sn @mapping --media $media --out $run
if ($LASTEXITCODE) { throw 'Menu mapping failed' }
$rows = Import-Csv "$dir/map.csv"
$rows | Format-Table row, title, description, sound_key_name_sn, menu_cue, bank, wave_id
$rows | Group-Object sound_key_name_sn | Where-Object Count -gt 1
```

Inspect the list before decoding. Check any repeated sound keys. Keep separate definitions in the CSV when they share a recording, as in Joker’s rows 22 and 23. They must resolve to one identical caption in the JSON. Compare the row count with the selected gallery. Check the names and categories against the intended gallery. The CSV row number is for organizing files. The game can reorder entries when ranks change.

### How to check the mapping

Steps 1–3 below describe SQLite discovery. With CSV input the helper reuses the saved keys and starts at bank verification in step 4.

1. The helper opens the supplied SQLite exports read-only. Start with enabled `ConfThiefSoundName` definitions. Resolve each `csv` and `fieldName` by thief ID, falling back to the model where appropriate.
2. Resolve `StrVoice.voiceChat`, skill references and numbered variants. Wind uses the three positions in `SupportSkillSn`. A regular skill list uses `skillSn`. Empty fields are skipped. Preserve unlock information from `ConfThiefSound`.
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
python -B $helper extract $sn @mapping --media $media --vgm $vgm --out $run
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
if ($tables) {
    $csvName = (Read-Host 'Working name, e.g. Tempest-Wind').Trim() -replace '\s+', '-'
    $csv = Join-Path $PWD "data/$csvName-menu.csv"
    if (!(Test-Path -LiteralPath $csv)) {
        python -B $helper draft $sn --csv $csv --out $run
        if ($LASTEXITCODE) { throw 'Check the extraction and first-pass transcripts' }
    }
} else {
    $csv = $mapping[1]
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

For CSV input, preserve the existing `official_eng`, `official_jap` and review notes. To look up new strings, use matching plain SQLite exports. Open `ConfDataText.sqlite`, `ConfTranslationJP.sqlite` and `ConfTranslationEN.sqlite` in a read-only SQLite viewer or through the Python standard library. If a translation cannot be verified, leave its official field blank.

1. In DataText, run `SELECT sn FROM ConfStrVoice WHERE voiceChat IN (?, ?)` with `sound_key_name_sn` and `menu_cue`. Check any existing `str_voice_sn` against the record. Verify the actual gallery clip, especially for substituted or shared cues.
2. For each candidate, look up the **same** `sn` in both translation databases. Read `SELECT strContent FROM ConfStr_JP WHERE sn = ?` in TranslationJP and the equivalent query on `ConfStr_EN` in TranslationEN. Never pair languages by row position.
3. If there is no direct link, search Japanese dialogue for the full corrected transcription. Normalize width (NFKC), whitespace and punctuation for comparison only. Confirm the speaker through `ConfStr.heads` and check the context against the recording. Also check character-specific fields such as `ConfThief_JP.fiveStarLinesOne` by thief ID and the same field in `ConfThief_EN`. A short phrase or similar meaning alone is insufficient.
4. Prefer a verified direct link over a text match. Record the table, ID and match method in `review_note`. Put confirmed strings in `official_eng` and `official_jap`. Leave missing, placeholder or ambiguous values empty. Preserve wording and punctuation. Flatten display line breaks to spaces in English and join Japanese lines without adding spaces.
5. Replay the WAV alongside both versions. Check questions versus commands, omitted words, names, terminology and tone. Correct genuine transcription errors. Keep differences in localization separate. **Prefer the verified official English for the final JSON caption** when it fits the clip. Otherwise use the reviewed English rendering or a deliberate edit and document the choice. Resolve doubts before export.

For example, Wind's `VO_bp_Wind_HLPrompt_03` links to `sn` 1211303. The official Japanese ends in a question mark (`美麗に決めて差し上げて？`). The paired English is “Ready to show your stuff?” The punctuation is easy to miss in a short recording.

## 9. Export and verify the final captions

Export directly from the reviewed CSV. The helper uses `official_eng` when available and otherwise uses `eng_transcription`. For deliberate exceptions, add a `--override` argument per original sound key and explain the choice in `review_note`. For example, Fox uses `--override "VO_Sys_Thief_Fox_03=This could be inspiring."` to correct a typo while preserving the original official text in the CSV.

```powershell
$overrides = @()  # Example for Fox only: @('--override', 'VO_Sys_Thief_Fox_03=This could be inspiring.')
python -B $helper export $sn --csv $csv --out $run @overrides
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

Close the game. With the current plugin installed, open the following destination and copy only the new `<ID>.json` into it. If that ID already exists, back it up outside the plugin directory before deciding how to merge changes.

```powershell
$captions = Join-Path $client 'pc\BepInEx\plugins\VoiceCaptions\Captions'
$destination = Join-Path $captions "$sn.json"
if (Test-Path -LiteralPath $destination) { throw 'Existing translation. Review before replacing.' }
Copy-Item -LiteralPath $json -Destination $destination -ErrorAction Stop
```

For inclusion in future builds, also put the reviewed JSON under `src/Captions/` in the repository. The P5X profile adds missing files and preserves installed edits. P5XBundle includes all repository captions. Keep the CSV, recordings, model and game data out of the release.

Restart the game manually. Check the startup summary for the expected character and caption totals and look for warnings in `client/pc/BepInEx/LogOutput.log`. Open the gallery, compare several spoken lines with their titles, select and deselect them, scroll in both directions and switch to another character and back. Locked rows must retain their native titles and requirements. Category labels and playback must stay unchanged. To undo the addition, close the game and move only the added JSON outside the caption directory.

