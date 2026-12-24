"""Locate Japanese media and read plain SQLite gallery exports."""
import sqlite3
from contextlib import ExitStack, closing, contextmanager

TABLES = {
    "DataDefault": "ConfThiefSoundName",
    "DataDevelop": "ConfThief",
    "DataBattle": "ConfSkill",
    "DataText": "ConfStrVoice",
    "TranslationEN": "ConfThief_EN",
    "TranslationJP": "ConfStr_JP",
}


def cue_map(media):
    """Prefer a local map, falling back only for the installed OuterPackage layout."""
    path = media / "ja_CueInfoMap.txt"
    if not path.exists() and tuple(p.lower() for p in media.resolve().parts[-3:]) == (
        "outerpackage", "media", "windows"
    ):
        return media.resolve().parents[2] / "bin/Media/Windows" / path.name
    return path


@contextmanager
def databases(folder):
    """Open requested tables lazily and close them together, even on failure."""
    with ExitStack() as stack:
        connections = {}

        def db(name):
            if name not in connections:
                table = TABLES[name]
                path = (folder / f"Conf{name}.sqlite").resolve(strict=True)
                conn = stack.enter_context(closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)))
                conn.row_factory = sqlite3.Row
                conn.execute("PRAGMA query_only=ON")
                conn.execute(f'SELECT sn FROM "{table}" LIMIT 0')
                connections[name] = conn
            return connections[name]

        yield db
