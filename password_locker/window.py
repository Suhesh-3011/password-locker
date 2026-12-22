"""The main window."""

import re
import shutil
import time
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from PySide6.QtCore import QEvent, QSettings, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication, QDialog, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMainWindow, QMessageBox, QScrollArea, QStackedWidget, QVBoxLayout, QWidget,
)

from password_locker import csv_import, passwords
from password_locker.dialogs import (
    AskPassword, EntryDialog, GeneratorDialog, HistoryDialog, ImportDialog, SettingsDialog, check_new_master,
)
from password_locker.vault import BadFile, Vault, WrongPassword, new_entry, read_blob, update_entry
from password_locker.widgets import Clipboard, EntryDelegate, Meter, PasswordEdit, Toast, button, label, mono, row

ICON = Path(__file__).parent / "assets" / "icon.png"
ACTIVITY = {QEvent.KeyPress, QEvent.MouseButtonPress, QEvent.MouseMove, QEvent.Wheel, QEvent.TouchBegin}
ALL, FAVORITES, WEAK, REUSED, NO_CATEGORY = "all", "favorites", "weak", "reused", "none"


def web_address(text):
    """A link that is safe to hand to the browser, or None."""
    text = text.strip()
    if not text:
        return None
    if not re.match(r"^[a-z][a-z0-9+.-]*://", text, re.I):
        text = "https://" + text
    try:
        parts = urlsplit(text)
        parts.port  # raises if it isn't a number, as in javascript:alert(1)
    except ValueError:
        return None
    return text if parts.scheme.lower() in ("http", "https") and parts.hostname else None


def clear_layout(layout):
    while item := layout.takeAt(0):
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()
        elif item.layout():
            clear_layout(item.layout())


class Window(QMainWindow):
    def __init__(self, path):
        super().__init__()
        self.path = Path(path)
        self.vault = None
        self.filter = ALL
        self.selected = None  # entry id
        self.revealed = False
        self.last_activity = time.time()

        self.setWindowTitle("Password Locker")
        self.setMinimumSize(960, 560)
        self.resize(1080, 700)
        if geometry := QSettings().value("window/geometry"):
            self.restoreGeometry(geometry)

        self.pages = QStackedWidget()
        self.setCentralWidget(self.pages)
        self.gate = QWidget()
        self.gate_box = QVBoxLayout(self.gate)
        self.pages.addWidget(self.gate)
        self.pages.addWidget(self.build_main())
        self.toast = Toast(self)
        self.clipboard = Clipboard(self)

        for keys, action in (("Ctrl+N", self.add), ("Ctrl+F", self.focus_search), ("Ctrl+K", self.focus_search),
                             ("Ctrl+L", self.lock), ("Ctrl+G", self.generator), ("Ctrl+E", self.edit),
                             ("Ctrl+B", lambda: self.copy_field("username")),
                             ("Ctrl+Shift+C", lambda: self.copy_field("password")), ("Ctrl+Q", self.close)):
            QShortcut(QKeySequence(keys), self).activated.connect(
                lambda action=action: action() if self.vault or action == self.close else None)

        QApplication.instance().installEventFilter(self)
        # Compares clock times rather than waiting out one long timer, so time asleep counts too.
        self.idle = QTimer(self, interval=2000)
        self.idle.timeout.connect(self.check_idle)
        self.idle.start()
        self.show_gate()

    # ---------- start, unlock, lock ----------

    def show_gate(self):
        clear_layout(self.gate_box)
        card = QFrame(objectName="card")
        card.setFixedWidth(420)
        box = QVBoxLayout(card)
        box.setContentsMargins(28, 26, 28, 26)
        box.setSpacing(10)
        icon = QLabel()
        ratio = self.devicePixelRatioF()
        pixmap = QPixmap(str(ICON)).scaled(QSize(56, 56) * ratio, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        pixmap.setDevicePixelRatio(ratio)
        icon.setPixmap(pixmap)
        icon.setFixedSize(56, 56)
        box.addWidget(icon)
        box.addWidget(label("Password Locker", "h1"))
        self.gate_error = label(kind="error", wrap=True)
        self.master = PasswordEdit()
        restore = button("Restore from backup…", self.restore)

        problem = None
        if self.path.exists():
            try:
                read_blob(self.path)
            except (BadFile, OSError) as e:
                problem = e
        if problem:
            # Never offer to create a new locker here: that would overwrite the damaged one.
            box.addWidget(label("Your locker file can't be read. It hasn't been changed. "
                                "You can restore a backup; the damaged file will be kept too.", "muted", True))
            box.addWidget(label(f"{self.path}\n{problem}", "small", True))
            box.addLayout(row(None, restore))
        elif self.path.exists():
            box.addWidget(label("Enter your master password to unlock.", "muted", True))
            box.addWidget(self.master)
            box.addWidget(self.gate_error)
            self.unlock_button = button("Unlock", self.unlock, "primary")
            self.master.edit.returnPressed.connect(self.unlock)
            box.addLayout(row(restore, None, self.unlock_button))
        else:
            self.confirm = PasswordEdit()
            meter = Meter()
            self.master.edit.textChanged.connect(meter.rate)
            box.addWidget(label("Create a master password. It unlocks everything else, "
                                "and your passwords never leave this device.", "muted", True))
            box.addWidget(label("Master password", "small"))
            box.addWidget(self.master)
            box.addWidget(meter)
            box.addWidget(label("Confirm master password", "small"))
            box.addWidget(self.confirm)
            box.addWidget(label("A forgotten master password can't be recovered. "
                                "Write it down and keep it somewhere safe.", "warn", True))
            box.addWidget(self.gate_error)
            self.confirm.edit.returnPressed.connect(self.create)
            box.addLayout(row(restore, None, button("Create locker", self.create, "primary")))
        self.gate_box.addStretch()
        self.gate_box.addWidget(card, 0, Qt.AlignCenter)
        self.gate_box.addStretch()
        card.ensurePolished()
        card.setMinimumHeight(box.heightForWidth(card.width()))  # wrapped labels don't reserve enough by themselves
        self.pages.setCurrentIndex(0)
        self.master.setFocus()

    def create(self):
        problem = check_new_master(self.master.text(), self.confirm.text())
        if not problem:
            try:
                self.enter(Vault.create(self.path, self.master.text()))
                return
            except OSError as e:
                problem = f"Could not create your locker: {e.strerror or e}"
        self.gate_error.setText(problem)

    def unlock(self):
        self.unlock_button.setEnabled(False)
        self.unlock_button.setText("Unlocking…")
        self.unlock_button.repaint()  # deriving the key takes a moment
        try:
            self.enter(Vault.open(self.path, self.master.text()))
        except WrongPassword:
            self.gate_error.setText("Wrong master password.")
            self.master.edit.selectAll()
        except (BadFile, OSError) as e:
            self.gate_error.setText(str(e))
        self.unlock_button.setEnabled(True)
        self.unlock_button.setText("Unlock")

    def enter(self, vault):
        self.vault = vault
        self.master.clear()
        self.filter, self.selected, self.revealed = ALL, None, False
        self.last_activity = time.time()
        self.search.clear()
        self.refresh()
        self.pages.setCurrentIndex(1)
        self.search.setFocus()

    def lock(self):
        self.vault = self.selected = None
        self.revealed = False
        self.clipboard.clear()
        self.toast.hide()
        self.close_dialogs()
        self.search.clear()
        self.sidebar.clear()
        self.list.clear()
        clear_layout(self.detail_box)
        self.show_gate()

    @staticmethod
    def close_dialogs():
        for w in QApplication.topLevelWidgets():
            if isinstance(w, QDialog) and w.isVisible():
                w.reject()

    def auto_lock_minutes(self):
        return int(QSettings().value("autolock/minutes", 5))

    def set_auto_lock(self, minutes):
        QSettings().setValue("autolock/minutes", minutes)
        self.toast.say("Auto-lock updated")

    def check_idle(self):
        if self.vault and time.time() - self.last_activity > self.auto_lock_minutes() * 60:
            self.lock()
            self.toast.say("Locked after inactivity")

    def eventFilter(self, watched, event):
        if event.type() in ACTIVITY:
            self.check_idle()  # waking the computer must not count as activity before the check
            self.last_activity = time.time()
        return False

    def closeEvent(self, event):
        QSettings().setValue("window/geometry", self.saveGeometry())
        self.clipboard.clear()
        super().closeEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.toast.place()

    # ---------- main page ----------

    def build_main(self):
        self.sidebar = QListWidget()
        self.sidebar.currentItemChanged.connect(self.filter_changed)
        side = QFrame(objectName="sidebar")
        side.setFixedWidth(220)
        side_box = QVBoxLayout(side)
        side_box.setContentsMargins(10, 16, 10, 12)
        side_box.addWidget(self.sidebar, 1)
        side_box.addWidget(button("Generator", self.generator, shortcut="Ctrl+G"))
        side_box.addWidget(button("Settings", self.settings))
        side_box.addWidget(button("Lock", self.lock, shortcut="Ctrl+L"))

        self.search = QLineEdit(placeholderText="Search", clearButtonEnabled=True)
        self.search.textChanged.connect(lambda: self.vault and self.refresh_list())
        self.list = QListWidget(mouseTracking=True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setItemDelegate(EntryDelegate(self.list))
        self.list.currentItemChanged.connect(self.entry_changed)
        self.list.itemActivated.connect(lambda _: self.copy_field("password"))
        self.count = label(kind="small")
        self.empty = label(kind="muted", wrap=True)
        self.empty.setAlignment(Qt.AlignCenter)
        middle = QFrame(objectName="middle")
        middle.setFixedWidth(330)
        middle_box = QVBoxLayout(middle)
        middle_box.setContentsMargins(12, 16, 12, 12)
        middle_box.addLayout(row(self.search, button("Add", self.add, "primary", "Ctrl+N")))
        middle_box.addWidget(self.count)
        middle_box.addWidget(self.empty, 1)
        middle_box.addWidget(self.list, 1)

        detail = QWidget()
        self.detail_box = QVBoxLayout(detail)
        self.detail_box.setContentsMargins(32, 26, 32, 26)
        self.detail_box.setSpacing(6)
        scroll = QScrollArea(widgetResizable=True)
        scroll.setWidget(detail)

        page = QWidget()
        box = QHBoxLayout(page)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        box.addWidget(side)
        box.addWidget(middle)
        box.addWidget(scroll, 1)
        return page

    def focus_search(self):
        self.search.setFocus()
        self.search.selectAll()

    def refresh(self):
        entries = self.vault.entries
        self.reused = passwords.reused(entries)
        categories = {}
        for e in entries:
            categories[e["category"]] = categories.get(e["category"], 0) + 1
        views = [
            (ALL, "All passwords", len(entries)),
            (FAVORITES, "Favorites", sum(e["favorite"] for e in entries)),
            (WEAK, "Weak", sum(passwords.is_weak(e["password"]) for e in entries)),
            (REUSED, "Reused", sum(e["password"] in self.reused for e in entries)),
        ]
        named = sorted((c for c in categories if c), key=str.lower)
        self.sidebar.blockSignals(True)
        self.sidebar.clear()

        def add(key, text, count):
            item = QListWidgetItem(f"{text}   {count}")
            item.setData(Qt.UserRole, key)
            self.sidebar.addItem(item)
            if key == self.filter:
                self.sidebar.setCurrentItem(item)

        for view in views:
            add(*view)
        if named:
            header = QListWidgetItem("Categories")
            header.setFlags(Qt.NoItemFlags)
            self.sidebar.addItem(header)
            for c in named:
                add("category:" + c, c, categories[c])
            if "" in categories:
                add(NO_CATEGORY, "Uncategorized", categories[""])
        if not self.sidebar.currentItem():  # the category that was open is gone
            self.filter = ALL
            self.sidebar.setCurrentRow(0)
        self.sidebar.blockSignals(False)
        self.refresh_list()

    def matches(self, entry):
        view = self.filter
        return (view == ALL
                or view == FAVORITES and entry["favorite"]
                or view == WEAK and passwords.is_weak(entry["password"])
                or view == REUSED and entry["password"] in self.reused
                or view == NO_CATEGORY and not entry["category"]
                or view == "category:" + entry["category"])

    def refresh_list(self):
        query = self.search.text().strip().lower()
        shown = [e for e in self.vault.entries if self.matches(e) and (
            not query or any(query in e[f].lower() for f in ("title", "username", "url", "notes", "category")))]
        shown.sort(key=lambda e: (e["title"].lower(), e["username"].lower()))
        self.list.blockSignals(True)
        self.list.clear()
        for e in shown:
            item = QListWidgetItem()
            item.setData(Qt.UserRole, e["id"])
            item.setData(Qt.UserRole + 1, (e["title"], e["username"], e["favorite"]))
            item.setData(Qt.AccessibleTextRole, f"{e['title']}, {e['username']}")
            self.list.addItem(item)
            if e["id"] == self.selected:
                self.list.setCurrentItem(item)
        if shown and not self.list.currentItem():
            self.list.setCurrentRow(0)
        self.list.blockSignals(False)
        self.list.setVisible(bool(shown))
        self.empty.setVisible(not shown)
        if not self.vault.entries:
            self.empty.setText("Your locker is empty.\nAdd a password, or import them from your browser in Settings.")
        else:
            self.empty.setText("No matches." if query else "Nothing here.")
        self.count.setText(f"{len(shown)} of {len(self.vault.entries)}" if self.vault.entries else "")
        self.entry_changed(self.list.currentItem())

    def filter_changed(self, item, _=None):
        if item and self.vault:
            self.filter = item.data(Qt.UserRole)
            self.refresh_list()

    def entry_changed(self, item, _=None):
        chosen = item.data(Qt.UserRole) if item else None
        if chosen != self.selected:
            self.selected, self.revealed = chosen, False
        self.show_detail()

    def show_detail(self):
        clear_layout(self.detail_box)
        entry = self.vault and self.vault.get(self.selected)
        if not entry:
            return
        box = self.detail_box
        title = label(entry["title"], "h1", True)
        star = "Remove from favorites" if entry["favorite"] else "Add to favorites"
        box.addWidget(title)
        box.addWidget(label(entry["category"] or "Uncategorized", "muted"))
        box.addSpacing(8)
        box.addLayout(row(button("Edit", self.edit, shortcut="Ctrl+E"), button(star, self.toggle_favorite),
                          button("Delete", self.delete, "danger"), None))

        def section(name):
            box.addSpacing(14)
            box.addWidget(label(name, "small"))

        def value(text, monospace=False):
            w = QLineEdit(text, readOnly=True)
            w.setCursorPosition(0)
            if monospace:
                w.setFont(mono())
            return w

        if entry["username"]:
            section("Username")
            box.addLayout(row(value(entry["username"]),
                              button("Copy", lambda: self.copy_field("username"), shortcut="Ctrl+B")))
        section("Password")
        password = value(entry["password"] if self.revealed else "•" * 12, True)
        box.addLayout(row(password, button("Hide" if self.revealed else "Show", self.toggle_reveal),
                          button("Copy", lambda: self.copy_field("password"), "primary", "Ctrl+Shift+C")))
        meter = Meter()
        meter.rate(entry["password"])
        box.addWidget(meter)
        if entry["password"] in self.reused:
            others = [e["title"] for e in self.vault.entries
                      if e["password"] == entry["password"] and e["id"] != entry["id"]]
            names = ", ".join(others[:5]) + (" and more" if len(others) > 5 else "")
            box.addWidget(label(f"Also used for {names}. Use a different password for each site.", "warn", True))
        if entry["url"]:
            section("Website")
            link = web_address(entry["url"])
            widgets = [value(entry["url"])]
            if link:
                widgets.append(button("Open", lambda: QDesktopServices.openUrl(QUrl(link))))
            box.addLayout(row(*widgets))
        if entry["notes"]:
            section("Notes")
            notes = label(entry["notes"], wrap=True)
            notes.setTextInteractionFlags(Qt.TextSelectableByMouse)
            box.addWidget(notes)
        if entry["history"]:
            box.addSpacing(14)
            box.addLayout(row(button(f"Previous passwords ({len(entry['history'])})…", self.history), None))
        box.addSpacing(14)
        if entry["updated"]:
            box.addWidget(label(f"Last changed {entry['updated'][:10]}", "small"))
        box.addStretch()

    # ---------- entry actions ----------

    def save(self, change):
        """Apply a change to the entries and write it. Returns False if it wasn't saved."""
        try:
            self.vault.edit(self.path, change)
        except OSError as e:
            self.problem("Not saved", f"Your change could not be saved: {e.strerror or e}")
            return False
        self.refresh()
        return True

    def change_selected(self, change):
        chosen = self.selected
        return self.save(lambda entries: change(next(e for e in entries if e["id"] == chosen)))

    def add(self):
        category = self.filter.removeprefix("category:") if self.filter.startswith("category:") else ""

        def save(fields):
            entry = new_entry(**fields)
            self.selected, self.revealed = entry["id"], False
            self.search.clear()
            if not self.matches(entry):
                self.filter = ALL
            return self.save(lambda entries: entries.append(entry))

        if EntryDialog(self, self.vault.entries, category=category, save=save).exec():
            self.toast.say("Saved")

    def edit(self):
        entry = self.vault.get(self.selected)
        if entry and EntryDialog(self, self.vault.entries, entry, save=lambda fields: self.change_selected(
                lambda e: update_entry(e, **fields))).exec():
            self.toast.say("Saved")

    def delete(self):
        entry = self.vault.get(self.selected)
        if self.confirmed("Delete password", f"Delete “{entry['title']}”? This can't be undone.") and self.vault:
            if self.save(lambda entries: entries.remove(next(e for e in entries if e["id"] == entry["id"]))):
                self.toast.say("Deleted")

    def toggle_favorite(self):
        self.change_selected(lambda e: e.update(favorite=not e["favorite"]))

    def toggle_reveal(self):
        self.revealed = not self.revealed
        self.show_detail()

    def copy_secret(self, text, what="Password"):
        self.clipboard.copy(text)
        self.toast.say(f"{what} copied. The clipboard clears in 30 seconds.")

    def copy_field(self, name):
        entry = self.vault and self.vault.get(self.selected)
        if entry and entry[name]:
            self.copy_secret(entry[name], name.capitalize())

    def history(self):
        HistoryDialog(self, self.vault.get(self.selected), self.copy_secret).exec()

    def generator(self):
        GeneratorDialog(self, self.copy_secret).exec()

    def settings(self):
        SettingsDialog(self).exec()

    # ---------- backup and import ----------

    def confirmed(self, title, text):
        box = QMessageBox(QMessageBox.Warning, title, text, QMessageBox.Yes | QMessageBox.Cancel,
                          QApplication.activeModalWidget() or self)
        box.setDefaultButton(QMessageBox.Cancel)
        box.setTextFormat(Qt.PlainText)
        return box.exec() == QMessageBox.Yes

    def problem(self, title, text):
        QMessageBox.warning(QApplication.activeModalWidget() or self, title, text)

    def save_backup(self):
        name = Path.home() / f"password-locker-backup-{date.today()}.json"
        target, _ = QFileDialog.getSaveFileName(self, "Save backup", str(name), "Password Locker backup (*.json)")
        if not target or not self.vault:
            return
        try:
            self.vault.save_to(target)
        except OSError as e:
            return self.problem("Backup not saved", str(e))
        self.toast.say("Backup saved (still encrypted)")

    def restore(self):
        source, _ = QFileDialog.getOpenFileName(
            self, "Restore from backup", str(Path.home()), "Password Locker backup (*.json);;All files (*)")
        if not source:
            return
        ask = AskPassword(QApplication.activeModalWidget() or self, "Restore from backup",
                          "Enter the master password this backup was made with.")
        if not ask.exec():
            return
        try:
            restored = Vault.open(source, ask.password.text())
        except WrongPassword:
            return self.problem("Restore from backup", "That isn't the master password for this backup.")
        except (BadFile, OSError) as e:
            return self.problem("Restore from backup", str(e))
        if self.vault and not self.confirmed(
                "Replace your locker?",
                f"Replace the {len(self.vault.entries)} passwords in your locker with the {len(restored.entries)} in "
                "this backup? Your master password becomes the backup's."):
            return
        try:
            if self.path.exists() and not self.vault:
                # Locked or damaged: nobody has proved they can do without this file, so keep a copy.
                shutil.copy2(self.path, self.path.with_name(f"locker-replaced-{int(time.time())}.json"))
            restored.save_to(self.path)
        except OSError as e:
            return self.problem("Restore from backup", str(e))
        self.close_dialogs()
        self.enter(restored)
        self.toast.say(f"Restored {len(restored.entries)} passwords")

    def import_csv(self):
        source, _ = QFileDialog.getOpenFileName(
            self, "Import passwords", str(Path.home()), "CSV files (*.csv);;All files (*)")
        if not source or not self.vault:
            return
        try:
            logins, browser = csv_import.read_logins(source)
        except (csv_import.BadCSV, OSError) as e:
            return self.problem("Import passwords", str(e))
        if not logins:
            return self.problem("Import passwords", "No passwords were found in that file.")
        plan = csv_import.plan_import(self.vault.entries, logins)
        dialog = ImportDialog(QApplication.activeModalWidget() or self, plan, self.vault.entries,
                              f"Found {len(logins)} passwords in {Path(source).name} ({browser}).")
        if not dialog.exec() or not self.vault:
            return
        category, replace = dialog.category_name(), dialog.replace.isChecked()
        if not self.save(lambda entries: csv_import.apply_import(entries, plan, category, replace)):
            return
        self.close_dialogs()
        self.toast.say(f"Imported {len(plan.add)} new passwords")
        if self.confirmed("Delete the CSV file?",
                          f"The import is done. {Path(source).name} is not encrypted, so anyone who opens it can read "
                          "every password in it.\n\nDelete it now?"):
            try:
                Path(source).unlink()
            except OSError as e:
                self.problem("Not deleted", f"Delete the file yourself: {source}\n{e.strerror or e}")

    def wipe(self):
        text, ok = QInputDialog.getText(
            QApplication.activeModalWidget() or self, "Delete locker",
            "This permanently deletes every saved password on this device.\n"
            "Save a backup first if you might need them.\n\nType DELETE to confirm:")
        if not ok or text != "DELETE" or not self.vault:
            return
        try:
            self.path.unlink()
        except OSError as e:
            return self.problem("Not deleted", str(e))
        self.lock()
        self.toast.say("Locker deleted")
