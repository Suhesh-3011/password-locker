"""The encrypted locker file.

The format is the one the original web version used for its backups (AES-256-GCM,
key from PBKDF2-SHA256), so backups move freely between the two.
"""

import base64
import copy
import json
import os
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

ITERATIONS = 600_000  # OWASP recommendation for PBKDF2-SHA256
MIN_MASTER_LENGTH = 8
HISTORY_LIMIT = 10
TEXT_FIELDS = ("title", "username", "category", "password", "url", "notes", "created", "updated")


class BadFile(Exception):
    """The file is not a readable Password Locker file."""


class WrongPassword(Exception):
    """The master password does not open this locker."""


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def derive_key(password, salt, iterations):
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=iterations)
    return kdf.derive(password.encode("utf-8", "surrogatepass"))


def read_blob(path):
    """Read and check the outer (unencrypted) structure of a locker or backup file."""
    try:
        blob = json.loads(Path(path).read_bytes())
        if blob["v"] != 1 or blob["kdf"] != "PBKDF2-SHA256":
            raise BadFile("Unsupported file version.")
        iterations = blob["iter"]
        if type(iterations) is not int or not 100_000 <= iterations <= 10_000_000:
            raise BadFile("Unsupported key settings.")
        parts = {k: base64.b64decode(blob[k], validate=True) for k in ("salt", "iv", "ct")}
        if not 8 <= len(parts["iv"]) <= 128:
            raise BadFile("Damaged file.")
    except BadFile:
        raise
    except (ValueError, KeyError, TypeError, RecursionError) as e:
        raise BadFile("This isn't a Password Locker file.") from e
    return {"iter": iterations, **parts}


def write_private(path, data):
    """Replace a file in one step, so a crash or full disk can't leave half a locker behind."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")  # mode 0600
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def clean_entries(raw):
    """Make sure every entry has the fields the app relies on; unknown fields are kept."""
    entries, ids = [], set()
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict):
            continue
        entry = dict(item)
        for field in TEXT_FIELDS:
            value = entry.get(field)
            entry[field] = value if isinstance(value, str) else "" if value is None else str(value)
        if not isinstance(entry.get("id"), str) or entry["id"] in ids:
            entry["id"] = str(uuid.uuid4())
        ids.add(entry["id"])
        entry["favorite"] = bool(entry.get("favorite"))
        history = entry.get("history")
        entry["history"] = [
            h for h in (history if isinstance(history, list) else [])
            if isinstance(h, dict) and isinstance(h.get("password"), str) and isinstance(h.get("replaced"), str)
        ]
        entries.append(entry)
    return entries


def new_entry(**fields):
    stamp = now()
    return clean_entries([{"id": str(uuid.uuid4()), "created": stamp, "updated": stamp, **fields}])[0]


def update_entry(entry, **fields):
    """Apply edits; a password that gets replaced is kept in the entry's history."""
    if "password" in fields and fields["password"] != entry["password"]:
        old = {"password": entry["password"], "replaced": now()}
        entry["history"] = [old, *entry["history"]][:HISTORY_LIMIT]
    entry.update(fields, updated=now())


class Vault:
    """An unlocked locker."""

    def __init__(self, key, salt, iterations, entries):
        self._key = key
        self._salt = salt
        self._iterations = iterations
        self.entries = entries

    @classmethod
    def create(cls, path, password):
        salt = os.urandom(16)
        vault = cls(derive_key(password, salt, ITERATIONS), salt, ITERATIONS, [])
        vault.save_to(path)
        return vault

    @classmethod
    def open(cls, path, password):
        """Open a locker or backup. Raises BadFile, WrongPassword or OSError."""
        blob = read_blob(path)
        key = derive_key(password, blob["salt"], blob["iter"])
        try:
            plain = AESGCM(key).decrypt(blob["iv"], blob["ct"], None)
        except InvalidTag:
            raise WrongPassword from None
        try:
            entries = clean_entries(json.loads(plain).get("entries"))
        except (ValueError, AttributeError) as e:
            raise BadFile("The locker's contents are damaged.") from e
        return cls(key, blob["salt"], blob["iter"], entries)

    def save_to(self, path):
        write_private(path, self._seal(self._key, self._salt, self._iterations, self.entries))

    @staticmethod
    def _seal(key, salt, iterations, entries):
        iv = os.urandom(12)
        ct = AESGCM(key).encrypt(iv, json.dumps({"entries": entries}).encode(), None)
        b64 = lambda b: base64.b64encode(b).decode()
        return json.dumps({
            "app": "password-locker", "v": 1, "kdf": "PBKDF2-SHA256", "iter": iterations,
            "salt": b64(salt), "iv": b64(iv), "ct": b64(ct),
        }).encode()

    def get(self, entry_id):
        return next((e for e in self.entries if e["id"] == entry_id), None)

    def edit(self, path, change):
        """Run change(entries) on a copy and keep it only if it reached the disk."""
        entries = copy.deepcopy(self.entries)
        result = change(entries)
        write_private(path, self._seal(self._key, self._salt, self._iterations, entries))
        self.entries = entries
        return result

    def is_password(self, password):
        return derive_key(password, self._salt, self._iterations) == self._key

    def change_password(self, path, password):
        salt = os.urandom(16)
        key = derive_key(password, salt, ITERATIONS)
        write_private(path, self._seal(key, salt, ITERATIONS, self.entries))
        self._key, self._salt, self._iterations = key, salt, ITERATIONS
