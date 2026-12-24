"""Resolve game paths only for commands that need installed files."""
from pathlib import Path
from runpy import run_path


SETTINGS = Path(__file__).resolve().parents[1] / ".local" / "p5x.py"


def client_path(explicit=None):
    value = explicit
    if value is None and SETTINGS.is_file():
        value = run_path(str(SETTINGS)).get("P5X_CLIENT")
    if not isinstance(value, (str, Path)) or not str(value).strip():
        raise ValueError("Pass --client or define P5X_CLIENT in .local/p5x.py")
    client = Path(value).expanduser()
    if not client.is_dir():
        raise ValueError(f"Game client directory does not exist: {client}")
    return client


if __name__ == "__main__":
    try:
        print(client_path())
    except (OSError, ValueError) as error:
        raise SystemExit(str(error))
