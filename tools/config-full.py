"""Open Persona5: The Phantom X config databases (Conf*.bytes), read-only.

Needs Python 3.11+ and:  pip install cryptography

    python tools/config-full.py DataDevelop --client path/to/client
    python tools/config-full.py DataDevelop --dir path/to/Config/Windows

Without either option, use P5X_CLIENT from .local/p5x.py.
"""
import argparse
import hashlib
import sqlite3
import sys
from pathlib import Path

from client_path import client_path

PASSWORD = b"l80N727pmK8M90BN2320V44"
BASIC_PASSWORD = b"persona5x20241702"  # ConfDataBasic only

CONFIG_SUBDIR = Path("OuterPackage/Config/Windows")

# (hash, PBKDF2 rounds, page size, reserved bytes) for SQLCipher 4, 3, 2, 1
FORMATS = [
    ("sha512", 256_000, 4096, 80),
    ("sha1", 64_000, 1024, 48),
    ("sha1", 4_000, 1024, 48),
    ("sha1", 4_000, 1024, 16),
]


def decrypt(raw, password):
    """Turn an SQLCipher file into a plain SQLite one."""
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    for hash_name, rounds, page_size, reserve in FORMATS:
        if len(raw) % page_size:
            continue
        key = hashlib.pbkdf2_hmac(hash_name, password, raw[:16], rounds, 32)
        out = bytearray(len(raw))
        out[:16] = b"SQLite format 3\0"
        for page in range(0, len(raw), page_size):
            start = page or 16  # the first 16 bytes of the file are the salt
            end = page + page_size - reserve
            iv = raw[end:end + 16]
            aes = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
            out[start:end] = aes.update(raw[start:end])
            if page == 0 and out[16:18] != page_size.to_bytes(2, "big"):
                break  # wrong format, try the next one
        else:
            return bytes(out)
    raise ValueError("cannot decrypt: wrong password or unknown format")


def db(name, config_dir=None, *, client=None):
    """Return a read-only, in-memory connection to Conf<name>.bytes."""
    if config_dir is not None and client is not None:
        raise ValueError("Specify only one of config_dir and client")
    folder = config_dir or client_path(client) / CONFIG_SUBDIR
    raw = (Path(folder) / f"Conf{name}.bytes").read_bytes()
    password = BASIC_PASSWORD if name == "DataBasic" else PASSWORD
    conn = sqlite3.connect(":memory:")
    conn.deserialize(decrypt(raw, password))
    conn.row_factory = sqlite3.Row
    conn.execute("pragma query_only=ON")
    return conn


def main():
    parser = argparse.ArgumentParser(description="List sound and skill tables.")
    parser.add_argument("names", nargs="+", help="without 'Conf' and '.bytes'")
    paths = parser.add_mutually_exclusive_group()
    paths.add_argument("--client", help="Game client directory (default: P5X_CLIENT in .local/p5x.py)")
    paths.add_argument("--dir", help="folder holding the Conf*.bytes files")
    args = parser.parse_args()

    for name in args.names:
        try:
            conn = db(name, args.dir, client=args.client)
        except (OSError, ValueError) as error:
            sys.exit(f"{name}: {error}")
        rows = conn.execute(
            "select name from sqlite_master where type='table' and "
            "(name like '%Sound%' or name like '%Voice%' "
            "or name like '%Thief%' or name like '%Skill')"
        )
        print(name, [row[0] for row in rows][:60])


if __name__ == "__main__":
    main()
