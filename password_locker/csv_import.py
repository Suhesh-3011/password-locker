"""Import of password exports from Chrome, Edge, Firefox and Safari."""

import csv
import io
import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from password_locker.vault import new_entry, update_entry

COLUMNS = {
    "title": ("name", "title", "account", "site"),
    "url": ("url", "login_uri", "website", "web site", "origin", "hostname"),
    "username": ("username", "login_username", "user", "login", "email", "user name"),
    "password": ("password", "login_password", "pass"),
    "notes": ("note", "notes", "comments", "extra"),
}
SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*:", re.I)


class BadCSV(Exception):
    pass


def host_of(url):
    url = url.strip()
    try:
        host = urlsplit(url if SCHEME.match(url) else "https://" + url).hostname
    except ValueError:
        host = None
    return (host or url).lower().removeprefix("www.")


def nice_title(url):
    host = host_of(url)
    if not host or "://" in host:
        return url or "Untitled"
    parts = host.split(".")
    if len(parts) > 2 and len(parts[-2]) <= 3:  # example.co.uk
        base = parts[-3]
    else:
        base = parts[-2] if len(parts) > 1 else parts[0]
    return base[:1].upper() + base[1:] or host


def source_of(header):
    joined = ",".join(header)
    if "httprealm" in joined or "formactionorigin" in joined:
        return "Firefox"
    if "otpauth" in joined:
        return "Safari / Apple Passwords"
    if joined.startswith("name,url,username,password"):
        return "Chrome / Edge"
    return "CSV file"


def read_logins(path):
    """Return (logins, name of the browser the file came from)."""
    try:
        text = Path(path).read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError:
        # Guessing the encoding could silently change passwords.
        raise BadCSV("The file isn't UTF-8 text. Export it from your browser again.") from None
    csv.field_size_limit(10_000_000)
    try:
        rows = [r for r in csv.reader(io.StringIO(text, newline="")) if any(f.strip() for f in r)]
    except csv.Error as e:
        raise BadCSV(f"The file is not a valid CSV file ({e}).") from e
    if not rows:
        raise BadCSV("The file is empty.")
    header = [h.strip().lower() for h in rows[0]]
    index = {k: next((i for i, h in enumerate(header) if h in names), None) for k, names in COLUMNS.items()}
    if index["password"] is None:
        raise BadCSV('There is no "password" column. Pick a password export from your browser.')
    logins = []
    for row in rows[1:]:
        login = {k: row[i] if i is not None and i < len(row) else "" for k, i in index.items()}
        if not login["password"]:
            continue
        for k in ("title", "url", "username"):
            login[k] = login[k].strip()
        login["title"] = login["title"] or nice_title(login["url"])
        login["notes"] = login["notes"].replace("\r\n", "\n").replace("\r", "\n")
        logins.append(login)
    return logins, source_of(header)


@dataclass
class Plan:
    add: list = field(default_factory=list)
    conflicts: list = field(default_factory=list)  # (existing entry id, login)
    same: int = 0


def _key(item):
    return host_of(item["url"] or item["title"]), item["username"].lower()


def plan_import(entries, logins):
    """Sort logins into new ones, exact duplicates, and ones whose password differs."""
    known = {}  # site + username -> {password: entry id, or None if it comes from this file}
    for e in entries:
        known.setdefault(_key(e), {})[e["password"]] = e["id"]
    plan, claimed = Plan(), set()
    for login in logins:
        passwords = known.setdefault(_key(login), {})
        target = next((i for i in passwords.values() if i and i not in claimed), None)
        if login["password"] in passwords:
            plan.same += 1
            continue
        if target:
            claimed.add(target)
            plan.conflicts.append((target, login))
        else:
            plan.add.append(login)
        passwords[login["password"]] = None
    return plan


def apply_import(entries, plan, category, replace):
    """Change entries in place. Replaced passwords stay in each entry's history."""
    entries += [new_entry(**login, category=category) for login in plan.add]
    if replace:
        by_id = {e["id"]: e for e in entries}
        for entry_id, login in plan.conflicts:
            update_entry(by_id[entry_id], password=login["password"])
