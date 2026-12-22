"""Dialogs: edit an entry, generator, settings, import preview, password history."""

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QFrame, QLineEdit, QMessageBox, QPlainTextEdit, QRadioButton,
    QScrollArea, QSizePolicy, QSlider, QTabWidget, QVBoxLayout, QWidget,
)

from password_locker import passwords
from password_locker.vault import MIN_MASTER_LENGTH
from password_locker.widgets import Meter, PasswordEdit, button, label, mono, row

DEFAULT_CATEGORIES = ("Email", "Social", "Banking", "Shopping", "Work", "Entertainment")
AUTO_LOCK = ((1, "After 1 minute idle"), (5, "After 5 minutes idle"),
             (15, "After 15 minutes idle"), (60, "After 1 hour idle"))


def check_new_master(first, second):
    """The problem with a new master password, or an empty string."""
    if len(first) < MIN_MASTER_LENGTH:
        return f"Use at least {MIN_MASTER_LENGTH} characters (longer is better)."
    return "" if first == second else "The two passwords don't match."


def match_category(text, entries):
    """Reuse the spelling of an existing category, so "banking" and "Banking" don't split."""
    text = " ".join(text.split())
    known = [e["category"] for e in entries if e["category"]] + list(DEFAULT_CATEGORIES)
    return next((c for c in known if c.lower() == text.lower()), text)


def category_box(entries, value=""):
    names = {c.lower(): c for c in [*DEFAULT_CATEGORIES, *(e["category"] for e in entries)] if c}
    box = QComboBox(editable=True)
    box.addItems(sorted(names.values(), key=str.lower))
    box.setCurrentText(value)
    box.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    box.lineEdit().setMaxLength(40)
    box.lineEdit().setPlaceholderText("Pick one or type a new one")
    return box


class Dialog(QDialog):
    def __init__(self, parent, title, width=460):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(width)
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(22, 20, 22, 20)
        self.box.setSpacing(12)

    def done(self, result):
        super().done(result)
        self.deleteLater()  # don't leave passwords behind in closed dialogs


class AskPassword(Dialog):
    def __init__(self, parent, title, text):
        super().__init__(parent, title, 400)
        self.password = PasswordEdit()
        self.box.addWidget(label(text, wrap=True))
        self.box.addWidget(self.password)
        self.box.addLayout(row(None, button("Cancel", self.reject), button("Continue", self.accept, "primary")))
        self.password.setFocus()


class GeneratorDialog(Dialog):
    KINDS = (("upper", "A–Z"), ("lower", "a–z"), ("digits", "0–9"), ("symbols", "!@#$…"))

    def __init__(self, parent, copy=None):
        """With copy, a stand-alone generator; without, a picker whose result is .password."""
        super().__init__(parent, "Password generator")
        self.password = ""
        self.out = label(wrap=True)
        self.out.setFont(mono(17))
        self.out.setStyleSheet("font-size: 17px;")
        self.out.setMinimumHeight(76)
        frame = QFrame(objectName="card")
        QVBoxLayout(frame).addWidget(self.out)
        self.meter = Meter()
        self.length = QSlider(Qt.Horizontal, minimum=8, maximum=64)
        self.length.setAccessibleName("Length")
        self.length_text = label()
        self.kinds = {k: QCheckBox(text) for k, text in self.KINDS}
        self.lookalikes = QCheckBox("Avoid look-alikes (O0Il1)")

        saved = QSettings()
        self.length.setValue(int(saved.value("generator/length", 20)))
        chosen = str(saved.value("generator/kinds", "upper lower digits symbols")).split()
        for k, check in self.kinds.items():
            check.setChecked(k in chosen)
            check.toggled.connect(self.regenerate)
        self.lookalikes.setChecked(str(saved.value("generator/lookalikes", "false")) == "true")
        self.lookalikes.toggled.connect(self.regenerate)
        self.length.valueChanged.connect(self.regenerate)

        self.box.addWidget(frame)
        self.box.addWidget(self.meter)
        self.box.addLayout(row(self.length_text, self.length))
        self.box.addLayout(row(*self.kinds.values(), None))
        self.box.addWidget(self.lookalikes)
        self.main = button("Copy", lambda: copy(self.password), "primary") if copy else \
            button("Use this", self.accept, "primary")
        self.box.addLayout(row(button("New password", self.regenerate), None,
                               button("Close" if copy else "Cancel", self.reject), self.main))
        self.regenerate()

    def regenerate(self, *_):
        kinds = [k for k, check in self.kinds.items() if check.isChecked()]
        self.password = passwords.generate(self.length.value(), kinds, self.lookalikes.isChecked())
        # Zero-width spaces let the label wrap anywhere; they never reach self.password.
        self.out.setText("\u200b".join(self.password) or "Pick at least one kind of character")
        self.length_text.setText(f"Length {self.length.value()}")
        self.meter.rate(self.password)
        self.main.setEnabled(bool(self.password))

    def done(self, result):
        saved = QSettings()
        saved.setValue("generator/length", self.length.value())
        saved.setValue("generator/kinds", " ".join(k for k, c in self.kinds.items() if c.isChecked()))
        saved.setValue("generator/lookalikes", "true" if self.lookalikes.isChecked() else "false")
        super().done(result)


class EntryDialog(Dialog):
    def __init__(self, parent, entries, entry=None, category="", save=None):
        super().__init__(parent, "Edit password" if entry else "Add password", 500)
        entry = entry or {}
        self.entries, self.save = entries, save
        self.title = QLineEdit(entry.get("title", ""), maxLength=200, placeholderText="e.g. Gmail")
        self.username = QLineEdit(entry.get("username", ""), maxLength=300)
        self.password = PasswordEdit()
        self.password.edit.setText(entry.get("password", ""))
        self.meter = Meter()
        self.password.edit.textChanged.connect(self.meter.rate)
        self.meter.rate(self.password.text())
        self.category = category_box(entries, entry.get("category", category))
        self.url = QLineEdit(entry.get("url", ""), placeholderText="https://…")
        self.notes = QPlainTextEdit(entry.get("notes", ""), tabChangesFocus=True)
        self.notes.setFixedHeight(90)
        self.error = label(kind="error", wrap=True)

        form = QFormLayout(verticalSpacing=10, horizontalSpacing=14)
        form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        form.addRow("Name", self.title)
        form.addRow("Username", self.username)
        form.addRow("Password", self.password)
        form.addRow("", self.meter)
        form.addRow("", row(button("Generate…", self.pick), None))
        form.addRow("Category", self.category)
        form.addRow("Website", self.url)
        form.addRow("Notes", self.notes)
        self.box.addLayout(form)
        self.box.addWidget(self.error)
        self.box.addLayout(row(None, button("Cancel", self.reject), button("Save", self.submit, "primary")))
        self.title.setFocus()

    def pick(self):
        dialog = GeneratorDialog(self)
        if dialog.exec():
            self.password.edit.setText(dialog.password)
            self.password.reveal(True)

    def submit(self):
        fields = {
            "title": self.title.text().strip(), "username": self.username.text().strip(),
            "password": self.password.text(), "url": self.url.text().strip(), "notes": self.notes.toPlainText(),
            "category": match_category(self.category.currentText(), self.entries),
        }
        if not fields["title"] or not fields["password"]:
            self.error.setText("Enter a name and a password.")
        elif self.save(fields):  # stay open if it could not be written, so nothing typed is lost
            self.accept()


class HistoryDialog(Dialog):
    def __init__(self, parent, entry, copy):
        super().__init__(parent, "Previous passwords", 480)
        self.box.addWidget(label(f"Older passwords for {entry['title']}, newest first.", "muted", True))
        inner = QWidget()
        rows = QVBoxLayout(inner)
        for old in entry["history"]:
            text = QLineEdit(old["password"], readOnly=True)
            text.setFont(mono())
            text.setCursorPosition(0)
            rows.addWidget(label(f"Replaced {old['replaced'][:10]}", "small"))
            rows.addLayout(row(text, button("Copy", lambda p=old["password"]: copy(p))))
        rows.addStretch()
        scroll = QScrollArea(widgetResizable=True)
        scroll.setWidget(inner)
        self.box.addWidget(scroll)
        self.box.addLayout(row(None, button("Close", self.reject)))


class ImportDialog(Dialog):
    def __init__(self, parent, plan, entries, summary):
        super().__init__(parent, "Import passwords", 520)
        self.entries = entries
        self.box.addWidget(label(summary, "muted", True))
        for text, count in (("New, will be added", len(plan.add)), ("Already in your locker, skipped", plan.same),
                            ("Different password than your locker", len(plan.conflicts))):
            self.box.addLayout(row(label(text), None, label(str(count), "h3")))
        self.replace = QRadioButton("Use the imported password (the old one stays in the entry's history)")
        self.keep = QRadioButton("Keep the password in my locker")
        self.replace.setChecked(True)
        if plan.conflicts:
            self.box.addWidget(label("When the password is different:", "h3"))
            self.box.addWidget(self.replace)
            self.box.addWidget(self.keep)
        self.category = category_box(entries)
        self.box.addWidget(label("Category for the new entries (optional)", "small"))
        self.box.addWidget(self.category)
        go = button("Import", self.accept, "primary")
        if not plan.add and not plan.conflicts:
            go.setText("Nothing new to import")
            go.setEnabled(False)
        self.box.addLayout(row(None, button("Cancel", self.reject), go))

    def category_name(self):
        return match_category(self.category.currentText(), self.entries)


class SettingsDialog(Dialog):
    HOWTO = (
        "Chrome: Settings → Autofill and passwords → Google Password Manager → Settings → Export passwords\n\n"
        "Edge: Settings → Passwords → ⋯ → Export passwords\n\n"
        "Firefox: open about:logins → ⋯ → Export Passwords\n\n"
        "Safari / Mac: Passwords app → File → Export All Passwords to File")

    def __init__(self, window):
        super().__init__(window, "Settings", 560)
        self.window_ = window
        tabs = QTabWidget()
        tabs.addTab(self.general(), "General")
        tabs.addTab(self.master(), "Master password")
        tabs.addTab(self.data(), "Import and backup")
        self.box.addWidget(tabs)
        self.box.addLayout(row(None, button("Close", self.reject)))

    @staticmethod
    def page():
        page = QWidget()
        box = QVBoxLayout(page)
        box.setContentsMargins(2, 16, 2, 8)
        box.setSpacing(10)
        return page, box

    def general(self):
        page, box = self.page()
        self.auto_lock = QComboBox()
        for minutes, text in AUTO_LOCK:
            self.auto_lock.addItem(text, minutes)
        self.auto_lock.setCurrentIndex(max(0, self.auto_lock.findData(self.window_.auto_lock_minutes())))
        self.auto_lock.currentIndexChanged.connect(
            lambda: self.window_.set_auto_lock(self.auto_lock.currentData()))
        box.addWidget(label("Lock automatically", "h3"))
        box.addWidget(self.auto_lock)
        box.addSpacing(12)
        box.addWidget(label("Where your locker is stored", "h3"))
        where = QLineEdit(str(self.window_.path), readOnly=True)
        where.setCursorPosition(0)
        box.addWidget(where)
        box.addSpacing(12)
        box.addLayout(row(button("Delete locker from this device…", self.window_.wipe, "danger"), None))
        box.addStretch()
        return page

    def master(self):
        page, box = self.page()
        self.old, self.new, self.again = (PasswordEdit() for _ in range(3))
        meter = Meter()
        self.new.edit.textChanged.connect(meter.rate)
        self.change_error = label(kind="error", wrap=True)
        for text, edit in (("Current master password", self.old), ("New master password", self.new)):
            box.addWidget(label(text, "small"))
            box.addWidget(edit)
        box.addWidget(meter)
        box.addWidget(label("Confirm new master password", "small"))
        box.addWidget(self.again)
        box.addWidget(self.change_error)
        box.addLayout(row(None, button("Change master password", self.change, "primary")))
        box.addStretch()
        return page

    def change(self):
        problem = check_new_master(self.new.text(), self.again.text())
        if not problem and not self.window_.vault.is_password(self.old.text()):
            problem = "The current master password is wrong."
        if not problem:
            try:
                self.window_.vault.change_password(self.window_.path, self.new.text())
            except OSError as e:
                problem = f"Could not save: {e.strerror or e}"
        self.change_error.setText(problem)
        if not problem:
            for edit in (self.old, self.new, self.again):
                edit.clear()
            QMessageBox.information(
                self, "Master password changed",
                "Your master password was changed.\n\nBackups you made earlier still need the old one.")

    def data(self):
        page, box = self.page()
        box.addWidget(label("Import from your browser", "h3"))
        box.addWidget(label("Export your saved passwords as a CSV file, then pick that file here.", "muted", True))
        box.addWidget(label(self.HOWTO, "small", True))
        box.addLayout(row(button("Import CSV file…", self.window_.import_csv), None))
        box.addSpacing(12)
        box.addWidget(label("Backup", "h3"))
        box.addWidget(label("Backups stay encrypted with your master password. "
                            "Keep a copy on a USB drive or in a cloud folder.", "muted", True))
        box.addLayout(row(button("Save backup…", self.window_.save_backup),
                          button("Restore from backup…", self.window_.restore), None))
        box.addStretch()
        return page
