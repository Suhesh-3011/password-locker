import time

import pytest
from PySide6.QtCore import QSettings, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from password_locker import dialogs, window
from password_locker.app import make_app
from password_locker.vault import Vault, new_entry


@pytest.fixture(scope="session")
def app(tmp_path_factory):
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path_factory.mktemp("settings")))
    return QApplication.instance() or make_app()


@pytest.fixture
def win(app, tmp_path):
    w = window.Window(tmp_path / "locker.json")
    w.show()
    yield w
    w.close()
    app.removeEventFilter(w)
    w.idle.stop()
    w.deleteLater()


def create(win, password="master pass"):
    win.master.edit.setText(password)
    win.confirm.edit.setText(password)
    win.create()
    assert win.vault


def add(win, monkeypatch, **fields):
    entry = new_entry(**{"title": "Gmail", "username": "me", "password": "s3cret", **fields})
    assert win.save(lambda entries: entries.append(entry))
    return entry["id"]


def test_create_lock_unlock(win):
    win.master.edit.setText("short")
    win.create()
    assert not win.vault and "8" in win.gate_error.text()
    create(win)
    win.lock()
    assert not win.vault and win.list.count() == 0 and win.detail_box.count() == 0
    win.master.edit.setText("nope")
    win.unlock()
    assert not win.vault and "Wrong" in win.gate_error.text()
    win.master.edit.setText("master pass")
    win.unlock()
    assert win.vault


def test_add_through_the_dialog(win):
    create(win)

    def fill():
        d = QApplication.activeModalWidget()
        d.submit()
        assert d.error.text()
        d.title.setText("Bank")
        d.password.edit.setText("pw")
        d.category.setCurrentText("banking")
        d.submit()

    QTimer.singleShot(0, fill)
    win.add()
    entry = Vault.open(win.path, "master pass").entries[0]
    assert (entry["title"], entry["category"]) == ("Bank", "Banking")
    assert win.selected == entry["id"]


def test_filters_and_search(win, monkeypatch):
    create(win)
    add(win, monkeypatch, category="Email", favorite=True)
    add(win, monkeypatch, title="Bank", password="kX9#mQ2$vL7!aa")
    counts = {}
    for i in range(win.sidebar.count()):
        win.sidebar.setCurrentRow(i)
        counts[win.sidebar.item(i).text().split("  ")[0]] = win.list.count()
    assert counts["Favorites"] == counts["Weak"] == counts["Email"] == counts["Uncategorized"] == 1
    assert counts["Reused"] == 0
    win.sidebar.setCurrentRow(0)
    win.search.setText("bAn")
    assert win.list.count() == 1


def test_idle_lock_closes_dialogs_and_clears_clipboard(win, monkeypatch):
    create(win)
    add(win, monkeypatch)
    win.copy_field("password")
    assert QGuiApplication.clipboard().text() == "s3cret"

    def idle():
        win.last_activity = time.time() - 3600
        win.check_idle()

    QTimer.singleShot(0, idle)
    win.edit()  # returns because locking closes the dialog
    assert not win.vault and QGuiApplication.clipboard().text() == ""


def test_clipboard_keeps_what_was_copied_later(win, monkeypatch):
    create(win)
    add(win, monkeypatch)
    win.copy_field("password")
    QGuiApplication.clipboard().setText("mine")
    win.clipboard.clear()
    assert QGuiApplication.clipboard().text() == "mine"


def test_damaged_locker_is_never_overwritten(app, tmp_path, monkeypatch):
    path, backup = tmp_path / "locker.json", tmp_path / "backup.json"
    path.write_text("damaged")
    Vault.create(backup, "backup pass")
    win = window.Window(path)
    assert not hasattr(win, "confirm")  # no "create" form
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (str(backup), ""))
    monkeypatch.setattr(dialogs.AskPassword, "exec", lambda self: self.password.edit.setText("backup pass") or 1)
    win.restore()
    assert win.vault
    assert [p.read_text() for p in tmp_path.glob("locker-replaced-*.json")] == ["damaged"]
    app.removeEventFilter(win)
    win.idle.stop()
    win.close()


def test_import_csv(win, tmp_path, monkeypatch):
    create(win)
    source = tmp_path / "x.csv"
    source.write_text("name,url,username,password\nA,https://a.com,me,pw\n")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (str(source), ""))
    monkeypatch.setattr(dialogs.ImportDialog, "exec", lambda self: 1)
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.Yes)
    win.import_csv()
    assert len(Vault.open(win.path, "master pass").entries) == 1
    assert not source.exists()


@pytest.mark.parametrize("text,expected", [
    ("example.com", "https://example.com"), ("http://a.b/c", "http://a.b/c"), ("localhost:80", "https://localhost:80"),
    ("javascript:alert(1)", None), ("file:///etc/passwd", None), ("", None), ("https://[", None),
])
def test_only_web_links_open(text, expected):
    assert window.web_address(text) == expected
