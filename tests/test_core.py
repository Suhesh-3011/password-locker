import json
from pathlib import Path

import pytest

from password_locker import csv_import, passwords
from password_locker import vault as v

WEB_BACKUP = Path(__file__).parent / "web-backup.json"  # written by the original web version


@pytest.fixture
def path(tmp_path):
    return tmp_path / "locker.json"


def test_opens_a_backup_from_the_web_version():
    entry = v.Vault.open(WEB_BACKUP, "correct horse ✓").entries[0]
    assert (entry["title"], entry["username"], entry["password"]) == ("Gmail", "zoë", 'p"ä,ss😀')
    assert entry["notes"] == "line 1\nline 2"


def test_round_trip_and_wrong_password(path):
    vault = v.Vault.create(path, "master pass")
    vault.edit(path, lambda es: es.append(v.new_entry(title="A", password="s3cret")))
    assert b"s3cret" not in path.read_bytes()
    assert v.Vault.open(path, "master pass").entries == vault.entries
    with pytest.raises(v.WrongPassword):
        v.Vault.open(path, "master pasS")


def test_failed_save_changes_nothing(path, monkeypatch):
    vault = v.Vault.create(path, "master pass")
    before = path.read_bytes()

    def full(*_):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(v.os, "replace", full)
    with pytest.raises(OSError):
        vault.edit(path, lambda es: es.append(v.new_entry(title="A", password="x")))
    assert vault.entries == [] and path.read_bytes() == before
    assert list(path.parent.iterdir()) == [path]


def test_change_password(path):
    vault = v.Vault.create(path, "old master")
    assert vault.is_password("old master") and not vault.is_password("other")
    vault.change_password(path, "new master")
    vault.edit(path, lambda es: es.append(v.new_entry(title="A", password="x")))
    assert len(v.Vault.open(path, "new master").entries) == 1
    with pytest.raises(v.WrongPassword):
        v.Vault.open(path, "old master")


@pytest.mark.parametrize("content", [b"", b"[]", b"null", b"{}", b"\xff\xfe", b'{"v":1,"kdf":"PBKDF2-SHA256","iter":1}'])
def test_rejects_other_files(path, content):
    path.write_bytes(content)
    with pytest.raises(v.BadFile):
        v.Vault.open(path, "whatever")


def test_tampering_is_detected(path):
    v.Vault.create(path, "master pass")
    blob = json.loads(path.read_bytes())
    blob["ct"] = ("B" if blob["ct"][0] == "A" else "A") + blob["ct"][1:]
    path.write_text(json.dumps(blob))
    with pytest.raises(v.WrongPassword):
        v.Vault.open(path, "master pass")


def test_history_only_records_password_changes():
    e = v.new_entry(title="A", password="1")
    v.update_entry(e, title="B", password="1")
    assert e["history"] == []
    v.update_entry(e, password="2")
    assert [h["password"] for h in e["history"]] == ["1"]


def test_generator():
    for _ in range(200):
        p = passwords.generate(8, ["upper", "lower", "digits", "symbols"], True)
        assert len(p) == 8 and not set(p) & set(passwords.LOOKALIKES)
        assert all(set(p) & set(s) for s in passwords.SETS.values())
    assert passwords.generate(20, []) == ""


def test_strength_and_reuse():
    assert passwords.is_weak("Password123456!!") and passwords.is_weak("a" * 60)
    assert not passwords.is_weak("kX9#mQ2$vL7!")
    assert passwords.reused([{"password": p} for p in "aab"]) == {"a"}


def load(tmp_path, text):
    f = tmp_path / "x.csv"
    f.write_bytes(text.encode())
    return csv_import.read_logins(f)


def test_csv_formats(tmp_path):
    logins, source = load(tmp_path, '\ufeffname,url,username,password,note\r\n'
                                    'Site,https://a.com,me,"a,""b""\nc",hi\r\n\r\n')
    assert source == "Chrome / Edge"
    assert logins == [{"title": "Site", "url": "https://a.com", "username": "me", "password": 'a,"b"\nc', "notes": "hi"}]
    logins, source = load(tmp_path, '"url","username","password","httpRealm"\n"https://www.bbc.co.uk","u","p",\n')
    assert source == "Firefox" and logins[0]["title"] == "Bbc"
    with pytest.raises(csv_import.BadCSV):
        load(tmp_path, "a,b\n1,2\n")


def test_import_plan_loses_nothing():
    entries = [v.new_entry(title="A", url="https://www.a.com/x", username="Me", password="old")]
    login = lambda pw, url="https://a.com": dict(title="A", url=url, username="me", password=pw, notes="")
    plan = csv_import.plan_import(entries, [login("old"), login("new"), login("new"), login("other"), login("z", "b.com")])
    assert plan.same == 2
    assert [l["password"] for _, l in plan.conflicts] == ["new"]
    assert [l["password"] for l in plan.add] == ["other", "z"]
    csv_import.apply_import(entries, plan, "Imported", True)
    assert entries[0]["password"] == "new" and entries[0]["history"][0]["password"] == "old"
    assert [e["category"] for e in entries] == ["", "Imported", "Imported"]
