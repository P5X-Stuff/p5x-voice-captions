"""Local voice-gallery authoring. See docs/adding-a-character.md."""
import argparse
import csv
import json
import re
import sqlite3
import struct
import subprocess
import sys
import wave
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from client_path import client_path
from config import cue_map, databases
from reader import table

FIELDS = """row title description eng_transcription jap_transcription character thief_sn definition_sn
skill_sound_index sound_name_index sound_key_name_sn configured_cue menu_cue bank
cue_id wave_id wav seconds source_table source_sn source_field source_value skill_sn
str_voice_sn unlock_type coop_sn rank requirement official_eng official_jap review_note caption_override""".split()
EMPTY = "AAAAAA=="


def save_csv(path, rows):
    with path.open("x", encoding="utf-8-sig", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path, sn=None, *, extracted=False):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        # Allow previously extracted audio.csv files when resuming a review.
        legacy = extracted and reader.fieldnames == FIELDS[:-1]
        if not legacy and reader.fieldnames != FIELDS:
            raise ValueError(f"Unexpected gallery CSV header in {path}")
        rows = list(reader)
        if legacy:
            for row in rows:
                row["caption_override"] = ""
        if reader.line_num != len(rows) + 1:
            raise ValueError(f"Expected one physical line per entry in {path}")
    if not rows or any(None in r or None in r.values() for r in rows):
        raise ValueError(f"Check CSV rows in {path}")
    character_id = rows[0]["thief_sn"] if sn is None else str(sn)
    recordings = {}
    for row in rows:
        key = row["sound_key_name_sn"]
        recording = tuple(row[f] for f in ("character", "menu_cue", "bank", "cue_id", "wave_id"))
        if not character_id.isdecimal() or row["thief_sn"] != character_id or not key or not all(recording):
            raise ValueError(f"Check character ID and mapping fields in {path}")
        if recordings.setdefault(key, recording) != recording:
            raise ValueError(f"Conflicting recordings for {key}")
    return rows


def get(conn, name, sn):
    if not re.fullmatch(r"\w+", name):
        raise ValueError(f"Unexpected table {name}")
    row = conn.execute(f'SELECT * FROM "Conf{name}" WHERE sn=?', (str(sn),)).fetchone()
    return dict(row) if row else {}


def definitions(db, sn, *, include_disabled=False):
    default, en, dev, battle, text = map(db, [
        "DataDefault", "TranslationEN", "DataDevelop", "DataBattle", "DataText"])
    thief = get(dev, "Thief", sn)
    label = get(en, "Thief_EN", sn)
    if not thief or not label:
        raise ValueError(f"Check character ID {sn}")
    if not thief["isOpen"] and not include_disabled:
        raise ValueError(f"Character {sn} is disabled. Use --include-disabled for advance caption review.")
    name = label["codeName"]
    for spec in default.execute("SELECT * FROM ConfThiefSoundName WHERE isOpen=1 ORDER BY sn"):
        tab, field = spec["csv"], spec["fieldName"]
        src = get(dev if tab == "Thief" else default, tab, sn) or get(default, tab, thief["model"])
        if not src or field not in src:
            raise ValueError(f"Missing source for definition {spec['sn']}: {tab}.{field}")
        raw = src[field]
        if not raw or raw == EMPTY:
            continue
        unlock = get(default, "ThiefSound", spec["type"])
        keys = raw.split(",")
        seen_skills = set()
        for j, key in enumerate(keys, 1):
            voice = skill = skill_name = ""
            if spec["configType"] == 2:
                voice = key
                key = get(text, "StrVoice", voice)["voiceChat"]
            elif spec["configType"] == 3:
                support = {"SupportSkillOne": 0, "SupportSkillTwo": 1, "SupportSkillThree": 2}
                if field in support:
                    if src["SupportSkillSn"] in (None, "", EMPTY) and not get(battle, "Skill", 0):
                        # No row is bound without a skill. skillSound is processed separately.
                        continue
                    skill = src["SupportSkillSn"].split(",")[support[field]]
                elif field in ("skillSound", "useSpeSkill"):
                    if field == "skillSound" and key in seen_skills:
                        continue
                    seen_skills.add(key)
                    column = "skillSn" if field == "skillSound" else "useSpeSkillSn"
                    skill = src[column].split(",")[j-1]
                else:
                    raise ValueError(f"Unknown skill field {field}")
                if not get(battle, "Skill", skill):
                    raise ValueError(f"Missing skill {skill} for {key}")
                skill_name = get(en, "Skill_EN", skill)["name"]
            sound = get(dev, "SoundKeyName", key)
            if not sound:
                raise ValueError(f"Missing sound {key}")
            variants = [key]
            if re.search(r"_0?1$", key):
                numbers = (range(1, spec["isNum"] + 1) if sound["num"] == EMPTY
                           else sound["num"].split(","))
                variants = [key[:-1] + str(v) for v in numbers]
            if not variants:
                raise ValueError(f"No variants for {key}")
            for k, variant in enumerate(variants, 1):
                cue = get(dev, "SoundKeyName", variant)["cueName"]
                idx = 0 if skill or len(keys) == len(variants) == 1 else (j-1)*len(variants)+k
                title = skill_name or get(en, "ThiefSoundName_EN", spec["sn"]).get("name", spec["name"])
                yield dict(title=title + (f"_{idx}" if idx else ""),
                           description=get(en, "SoundKeyName_EN", variant).get("text", ""),
                           character=name, thief_sn=sn, definition_sn=spec["sn"],
                           skill_sound_index=j if field == "skillSound" else 0, sound_name_index=idx,
                           sound_key_name_sn=variant, configured_cue=cue,
                           menu_cue=re.sub(r"_0?1$", "_99", cue), source_table="Conf"+tab,
                           source_sn=src["sn"], source_field=field, source_value=raw,
                           skill_sn=skill, str_voice_sn=voice, unlock_type=spec["type"],
                           coop_sn=unlock["coopSn"], rank=unlock["coopLevel"],
                           requirement=get(en, "ThiefSound_EN", spec["type"])["text"])


def resolve(bank, cue_name, table):
    """Follow only the requested cue. Reject external or ambiguous audio."""
    def rows(name):
        return table(bank[name + "Table"])

    def walk(kind, index):
        if kind == 1:
            waveform = rows("Waveform")[index]
            if waveform["Streaming"]:
                raise ValueError(f"External stream for {cue_name}")
            yield waveform["MemoryAwbId"]
        elif kind == 2:
            for ref in struct.iter_unpack(">HH", rows("Synth")[index]["ReferenceItems"]):
                yield from walk(*ref)
        elif kind == 3:
            for (track,) in struct.iter_unpack(">H", rows("Sequence")[index]["TrackIndex"]):
                event = rows("Track")[track]["EventIndex"]
                cmd = rows("TrackEvent")[event]["Command"]
                if not cmd.startswith(b"\x07\xd0\x04"):
                    raise ValueError(f"Unknown track event for {cue_name}")
                yield from walk(*struct.unpack_from(">HH", cmd, 3))
        else:
            raise ValueError(f"Unknown reference {kind} for {cue_name}")

    indices = [r["CueIndex"] for r in rows("CueName") if r["CueName"] == cue_name]
    if len(indices) != 1:
        raise ValueError(f"Expected one cue for {cue_name}, got {indices}")
    cue = rows("Cue")[indices[0]]
    ids = set(walk(cue["ReferenceType"], cue["ReferenceIndex"]))
    if len(ids) != 1:
        raise ValueError(f"Review waveforms for {cue_name}: {ids}")
    return cue["CueId"], ids.pop()


def clip(awb, wave_id):
    if awb[:4] != b"AFS2":
        raise ValueError("Expected embedded AFS2")
    count, align = struct.unpack_from("<IH", awb, 8)
    width, size = awb[6], awb[5]
    ids = [int.from_bytes(awb[i:i+width], "little") for i in range(16, 16+count*width, width)]
    j = ids.index(wave_id)
    offset = 16 + count*width + j*size
    start = int.from_bytes(awb[offset:offset+size], "little")
    end = int.from_bytes(awb[offset+size:offset+2*size], "little")
    data = awb[(start+align-1)//align*align:end]
    if not data.startswith(b"HCA\0"):
        raise ValueError(f"Unsupported audio for wave {wave_id}")
    return j + 1, data


def decode(tool, acb, bank, row, folder):
    stem = f"{row['row']:02d}"
    hca, wav = folder / (stem + ".hca"), folder / (stem + ".wav")
    subsong, data = clip(bank["AwbFile"], row["wave_id"])
    with hca.open("xb") as out:
        out.write(data)
    def run(target, *args):
        subprocess.run([tool, "-i", "-o", target, *args], check=True, stdout=subprocess.DEVNULL)
    run(wav, hca)
    with TemporaryDirectory(dir=folder) as temp:
        direct = Path(temp) / "direct.wav"
        run(direct, "-s", str(subsong), acb)
        if direct.read_bytes() != wav.read_bytes():
            raise ValueError(f"Direct bank check failed for {stem}. Review subsong order.")
    with wave.open(str(wav)) as audio:
        frames, before, after = struct.unpack_from(">IHH", data, 16)
        if audio.getframerate() != 48000 or audio.getnchannels() not in (1, 2) or audio.getsampwidth() != 2:
            raise ValueError(f"Unexpected WAV format for {stem}")
        if audio.getnframes() != frames*1024-before-after or not any(audio.readframes(audio.getnframes())):
            raise ValueError(f"Check length or silence for {stem}")
        row.update(wav=wav.name, seconds=round(audio.getnframes()/48000, 3))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["find", "map", "extract", "draft", "export"])
    parser.add_argument("character", help="name or * for all entries with find, otherwise numeric thief_sn")
    parser.add_argument("--csv", type=Path, help="Working CSV path (created by draft, read by map, extract and export)")
    parser.add_argument("--client", help="Game client directory (default: P5X_CLIENT in .local/p5x.py)")
    parser.add_argument("--media", type=Path, help="Japanese audio bank directory")
    parser.add_argument("--include-disabled", action="store_true",
                        help="Allow map or extract for a disabled character in the installed configuration")
    parser.add_argument("--vgm", type=Path, help="vgmstream CLI executable")
    parser.add_argument("--out", type=Path, default=Path(".local/gallery"))
    args = parser.parse_args()
    try:
        run(parser, args)
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.error(str(error))


def run(parser, args):
    if args.include_disabled and (args.csv or args.action not in ("map", "extract")):
        parser.error("--include-disabled requires map or extract with installed configuration")
    if args.action in ("draft", "export") and not args.csv:
        parser.error("draft and export require --csv")
    if args.action == "find":
        if args.csv or args.media:
            parser.error("find reads installed configuration. Use --client to select the installation")
        with databases(args.client) as db:
            en = db("TranslationEN")
            dev = db("DataDevelop")
            if args.character == "*":
                writer = csv.writer(sys.stdout, lineterminator="\n")
                writer.writerow(("sn", "name", "codeName", "jpName", "model", "isOpen"))
                for sn, model, enabled in dev.execute("SELECT sn, model, isOpen FROM ConfThief ORDER BY sn"):
                    label = get(en, "Thief_EN", sn)
                    writer.writerow((sn, label.get("name"), label.get("codeName"),
                                     label.get("jpName"), model, enabled))
            else:
                for row in en.execute("SELECT sn, name, codeName, jpName FROM ConfThief_EN"):
                    if args.character.casefold() in " ".join(map(str, row)).casefold():
                        print(*row, get(dev, "Thief", row["sn"]).get("model", "?"))
        return

    sn = int(args.character)
    if args.action in ("map", "extract"):
        client = client_path(args.client) if not args.csv or not args.media else None
        media = args.media or client / "OuterPackage/Media/Windows"
        if args.action == "extract" and not args.vgm:
            parser.error("extract requires --vgm")
        if args.csv:
            rows = read_csv(args.csv, sn)
            for r in rows:
                r.update(wav="", seconds="")
        else:
            with databases(client) as db:
                rows = list(definitions(db, sn, include_disabled=args.include_disabled))

    folder = args.out.resolve() / str(sn)
    folder.mkdir(parents=True, exist_ok=True)
    if args.action in ("map", "extract"):
        if not rows:
            raise ValueError("Empty gallery. Check definitions.")
        banks = {}
        for line in cue_map(media).read_text(encoding="utf-8-sig").splitlines():
            cue, _, bank = line.partition(":")
            banks.setdefault(cue, set()).add(bank)
        target = folder / ("map.csv" if args.action == "map" else "audio.csv")
        if target.exists():
            raise FileExistsError(target)
        current = None
        for n, row in enumerate(rows, 1):
            cue = row["menu_cue"]
            matches = banks.get(cue, set())
            if len(matches) != 1:
                raise ValueError(f"Check bank for {cue}: {matches}")
            name = next(iter(matches))
            if not re.fullmatch(r"ja_[\w-]+", name):
                raise ValueError(f"Unexpected bank {name}")
            acb = media / (name + ".acb")
            if current != name:
                bank = table(acb.read_bytes())[0]
                current = name
            cid, wid = resolve(bank, cue, table)
            if args.csv and (row["bank"], row["cue_id"], row["wave_id"]) != (name, str(cid), str(wid)):
                raise ValueError(f"Bank or cue changed for {cue}. Review the working CSV.")
            row.update(row=n, bank=name, cue_id=cid, wave_id=wid)
            if args.action == "extract":
                decode(args.vgm.resolve(), acb, bank, row, folder)
        save_csv(target, rows)
    else:
        audio = read_csv(folder / "audio.csv", sn, extracted=True)
        if args.action == "draft":
            rows = audio
            for row in rows:
                transcript = folder / "whisper" / (Path(row["wav"]).name + ".txt")
                text = transcript.read_text(encoding="utf-8-sig")
                row["jap_transcription"] = "".join(text.splitlines()).strip()
            target = args.csv
            save_csv(target, rows)
        else:
            rows = read_csv(args.csv, sn)
            expected = {r["sound_key_name_sn"]: r for r in audio}
            if Counter(r["sound_key_name_sn"] for r in rows) != Counter(r["sound_key_name_sn"] for r in audio):
                raise ValueError("Gallery sound keys or row counts changed")
            captions = {}
            fields = ("character", "menu_cue", "bank", "cue_id", "wave_id")
            for row in rows:
                key = row["sound_key_name_sn"]
                clip = expected.get(key)
                if not clip or any(clip[field] != row[field] for field in fields):
                    raise ValueError(f"Check key and audio match: {key}")
                caption = (row["caption_override"].strip() or row["official_eng"].strip()
                           or row["eng_transcription"].strip())
                if not row["jap_transcription"].strip() or not caption or len(caption.splitlines()) != 1:
                    raise ValueError(f"Finish reviewing {key}")
                if captions.setdefault(key, caption) != caption:
                    raise ValueError(f"Conflicting captions for shared key {key}")
            target = folder/f"{sn}.json"
            with target.open("x", encoding="utf-8") as out:
                json.dump(dict(character=rows[0]["character"], thiefSn=sn, captions=captions),
                          out, ensure_ascii=False, indent=2)
                out.write("\n")
    print(f"{len(rows)} rows -> {target}")


if __name__ == "__main__":
    main()
