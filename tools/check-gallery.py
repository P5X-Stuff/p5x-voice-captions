"""Check the offline authoring environment without extracting game data."""
import argparse
import csv
import sqlite3
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from client_path import client_path
from config import TABLES, cue_map, databases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--csv", type=Path, help="Working gallery CSV")
    source.add_argument("--tables", type=Path, help="Directory of plain SQLite exports")
    parser.add_argument("--vgm", required=True, type=Path)
    parser.add_argument("--client", help="Game client directory (default: P5X_CLIENT in .local/p5x.py)")
    parser.add_argument("--whisper", required=True, type=Path)
    parser.add_argument("--model", required=True, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    try:
        media = client_path(args.client) / "OuterPackage/Media/Windows"
    except (OSError, ValueError) as error:
        parser.error(str(error))
    vgm = args.vgm
    errors = []

    def available(path):
        try:
            if path.is_file() and path.stat().st_size:
                return True
        except OSError as exc:
            errors.append(str(exc))
            return False
        errors.append(f"Missing or empty file: {path}")
        return False

    def run(label, *cmd):
        try:
            result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    timeout=120, text=True, errors="replace")
        except (OSError, subprocess.TimeoutExpired) as exc:
            errors.append(f"{label}: {exc}")
            return False
        if result.returncode:
            errors.append(f"{label} exited with {result.returncode}: {result.stdout.strip()[-500:]}")
            return False
        print(f"OK: {label}")
        return True

    if sys.version_info < (3, 11) or sys.maxsize <= 2**32:
        errors.append("Use 64-bit Python 3.11 or newer.")
    else:
        print("Python", sys.version.split()[0])
    if available(root / "tools/gallery.py"):
        run("Gallery helper and readers", sys.executable, "-B", root / "tools/gallery.py", "--help")
    if args.csv:
        if available(args.csv):
            try:
                from gallery import read_csv
                read_csv(args.csv)
            except (ImportError, OSError, ValueError, csv.Error) as exc:
                errors.append(f"CSV: {exc}")
    else:
        with databases(args.tables) as db:
            for name in TABLES:
                try:
                    db(name)
                except (OSError, sqlite3.Error) as exc:
                    errors.append(f"Conf{name}.sqlite: {exc}")
    if available(cue_map(media)):
        print("Japanese cue map:", cue_map(media))
    if not any(media.glob("ja_*.acb")):
        errors.append(f"No Japanese audio banks in {media}")

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        errors.append("ffmpeg is missing from PATH.")
    decoder = available(vgm)
    whisper = available(args.whisper)
    model = available(args.model)
    try:
        scratch = root / ".local"
        scratch.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch) as temp:
            wav = Path(temp) / "sample.wav"
            converted = ffmpeg and run("FFmpeg PCM conversion", ffmpeg, "-v", "error", "-f",
                                       "lavfi", "-i", "sine=frequency=440:duration=1",
                                       "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", wav)
            if decoder and converted:
                run("vgmstream WAV metadata", vgm, "-m", wav)
            if whisper and model and converted:
                if run("Whisper Japanese inference", args.whisper, "-m", args.model,
                       "-l", "ja", "-t", "3", "-nt", "-otxt", wav):
                    if not Path(str(wav) + ".txt").is_file():
                        errors.append("Whisper did not create its text output.")
            elif whisper:
                run("Whisper CLI", args.whisper, "--help")
    except OSError as exc:
        errors.append(f"Temporary workspace: {exc}")

    if errors:
        for message in errors:
            print(f"ERROR: {message}", file=sys.stderr)
        return 1
    print("Dependency checks passed. Verify the selected character's banks during mapping.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
