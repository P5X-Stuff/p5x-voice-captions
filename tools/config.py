"""Read authorized, plain SQLite exports for gallery mapping and localization."""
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
