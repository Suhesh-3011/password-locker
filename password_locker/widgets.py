"""Small building blocks shared by the window and the dialogs."""

from PySide6.QtCore import QMimeData, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QKeySequence, QPainter
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QProgressBar, QPushButton, QStyle, QStyledItemDelegate, QVBoxLayout, QWidget,
)

from password_locker import passwords, theme

CLIPBOARD_SECONDS = 30


def label(text="", kind="", wrap=False):
    w = QLabel(text)
    w.setTextFormat(Qt.PlainText)  # entry contents must never be read as markup
    w.setObjectName(kind)
    w.setWordWrap(wrap)
    return w


def button(text, on_click, kind="", shortcut=""):
    w = QPushButton(text)
    w.setObjectName(kind)
    w.setToolTip(QKeySequence(shortcut).toString(QKeySequence.NativeText))  # ⌘ on Mac
    w.setAutoDefault(kind == "primary")
    w.clicked.connect(lambda: on_click())
    return w


def row(*items):
    """Horizontal layout; None is a stretch."""
    box = QHBoxLayout()
    box.setSpacing(8)
    for item in items:
        box.addStretch() if item is None else box.addWidget(item)
    return box


def mono(size=15):
    font = QFontDatabase.systemFont(QFontDatabase.FixedFont)
    font.setPixelSize(size)
    return font


class PasswordEdit(QWidget):
    """Password box with a Show button."""

    def __init__(self, placeholder=""):
        super().__init__()
        self.edit = QLineEdit(placeholderText=placeholder)
        self.toggle = button("Show", lambda: self.reveal(self.edit.echoMode() == QLineEdit.Password))
        self.reveal(False)
        box = row(self.edit, self.toggle)
        box.setContentsMargins(0, 0, 0, 0)
        self.setLayout(box)
        self.setFocusProxy(self.edit)

    def reveal(self, visible):
        self.edit.setEchoMode(QLineEdit.Normal if visible else QLineEdit.Password)
        self.toggle.setText("Hide" if visible else "Show")

    def text(self):
        return self.edit.text()

    def clear(self):
        self.edit.clear()
        self.reveal(False)


class Meter(QWidget):
    """Password strength bar."""

    def __init__(self):
        super().__init__()
        self.bar = QProgressBar(textVisible=False)
        self.caption = label(kind="small")
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(4)
        box.addWidget(self.bar)
        box.addWidget(self.caption)
        self.rate("")

    def rate(self, password):
        percent, text, color = passwords.strength(password)
        self.bar.setValue(percent)
        self.bar.setStyleSheet(f"QProgressBar::chunk {{ background: {color}; border-radius: 3px; }}")
        self.caption.setText(text)


class Toast(QLabel):
    """Short message at the bottom of the window."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("toast")
        self.setTextFormat(Qt.PlainText)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.timer = QTimer(self, singleShot=True, interval=2600)
        self.timer.timeout.connect(self.hide)
        self.hide()

    def say(self, text):
        self.setText(text)
        self.adjustSize()
        self.place()
        self.show()
        self.raise_()
        self.timer.start()

    def place(self):
        area = self.parentWidget().size()
        self.move((area.width() - self.width()) // 2, area.height() - self.height() - 24)


class Clipboard:
    """Copies secrets, and removes them again unless something else was copied since."""

    def __init__(self, parent):
        self.secret = None
        self.timer = QTimer(parent, singleShot=True, interval=CLIPBOARD_SECONDS * 1000)
        self.timer.timeout.connect(self.clear)

    def copy(self, text):
        data = QMimeData()
        data.setText(text)
        # Ask clipboard history tools (KDE Klipper, Windows Win+V) not to record this.
        data.setData("x-kde-passwordManagerHint", b"secret")
        if QGuiApplication.platformName() == "windows":
            data.setData(
                'application/x-qt-windows-mime;value="ExcludeClipboardContentFromMonitorProcessing"', b"\x01\0\0\0")
        QGuiApplication.clipboard().setMimeData(data)
        self.secret = text
        self.timer.start()

    def clear(self):
        self.timer.stop()
        if self.secret is not None and QGuiApplication.clipboard().text() == self.secret:
            QGuiApplication.clipboard().clear()
        self.secret = None


class EntryDelegate(QStyledItemDelegate):
    """Draws a list row: letter tile, title, username."""

    COLORS = ("#3b82c4", "#8b5cc7", "#c2577e", "#b8743a", "#3a9a75", "#5a6fd0", "#a34f4f", "#4d8f9c")

    def sizeHint(self, option, index):
        return QSize(0, 60)

    def paint(self, painter, option, index):
        title, username, favorite = index.data(Qt.UserRole + 1)
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        box = option.rect.adjusted(4, 2, -4, -2)
        if option.state & (QStyle.State_Selected | QStyle.State_MouseOver):
            painter.setBrush(QColor("#1d3b33" if option.state & QStyle.State_Selected else theme.PANEL2))
            painter.drawRoundedRect(box, 8, 8)

        tile = box.adjusted(10, 10, 0, -10)
        tile.setWidth(tile.height())
        painter.setBrush(QColor(self.COLORS[sum(map(ord, title)) % len(self.COLORS)]))
        painter.drawRoundedRect(tile, 9, 9)
        bold = QFont(option.font)
        bold.setPixelSize(15)
        bold.setWeight(QFont.DemiBold)
        painter.setFont(bold)
        painter.setPen(QColor("white"))
        painter.drawText(tile, Qt.AlignCenter, title[:1].upper())

        text = box.adjusted(tile.width() + 22, 9, -10, -9)
        if favorite:
            painter.setPen(QColor(theme.WARN))
            painter.drawText(text, Qt.AlignRight | Qt.AlignVCenter, "★")
            text.setRight(text.right() - 24)

        def line(area_flag, value, font, color):
            painter.setFont(font)
            painter.setPen(QColor(color))
            shown = painter.fontMetrics().elidedText(value.replace("\n", " "), Qt.ElideRight, text.width())
            painter.drawText(text, area_flag | Qt.AlignLeft, shown)

        small = QFont(option.font)
        small.setPixelSize(13)
        line(Qt.AlignTop if username else Qt.AlignVCenter, title, bold, theme.TEXT)
        line(Qt.AlignBottom, username, small, theme.MUTED)
        painter.restore()
