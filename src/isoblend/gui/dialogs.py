"""Help panel ("?" buttons) and the result picker for FELiCS cases."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QTextBrowser,
    QVBoxLayout,
)

from isoblend import help as help_texts
from isoblend.gui import theme


class HelpPanel(QDialog):
    """One reusable, non-modal window with the help text of a settings card."""

    def __init__(self, parent):
        super().__init__(parent, Qt.Tool)
        self.key = ""
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 16)
        self.page = QLabel("")
        self.page.setProperty("role", "section")
        self.title = QLabel("")
        self.title.setProperty("role", "helpTitle")
        self.title.setWordWrap(True)
        self.text = QTextBrowser()
        self.text.setProperty("role", "help")
        self.text.setOpenExternalLinks(True)
        self.text.document().setDocumentMargin(0)
        self.text.document().setIndentWidth(18)
        lay.addWidget(self.page)
        lay.addWidget(self.title)
        lay.addWidget(self.text, 1)

    def show_key(self, key: str, anchor: QPoint | None = None) -> None:
        """Show a section; the same key again closes the panel."""
        if self.isVisible() and key == self.key:
            self.hide()
            return
        self.key = key
        try:
            sec = help_texts.load().get(key)
            error = f"There is no section `{{#{key}}}` in `{help_texts.HELP_FILE}`."
        except (OSError, ValueError) as exc:
            sec, error = None, f"Could not read the help texts: {exc}"
        self.page.setText(sec.page.upper() if sec else "")
        self.title.setText(sec.title if sec else "No help text")
        self.setWindowTitle(f"Help — {self.title.text()}")
        self.text.setMarkdown(sec.body if sec else error)
        self.text.verticalScrollBar().setValue(0)
        if not self.isVisible():
            self.resize(theme.scaled(480), theme.scaled(620))
            if anchor is not None:
                area = self.parent().screen().availableGeometry()
                self.move(min(anchor.x(), area.right() - self.width()),
                          max(area.top(), min(anchor.y(), area.bottom() - self.height() - 40)))
        self.show()
        self.raise_()


class ResultDialog(QDialog):
    """Choose one of the result files of a FELiCS case."""

    def __init__(self, parent, case, modes):
        super().__init__(parent)
        self.setWindowTitle("Open FELiCS case")
        self.resize(theme.scaled(620), theme.scaled(400))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        title = QLabel(case.settings.name)
        title.setProperty("role", "helpTitle")
        lay.addWidget(title)
        folders = sorted({m.path.parent.name for m in modes})
        lab = QLabel(f"{case.analysis or 'Case'}, m = {case.m:g}. Which result should be shown? "
                     f"Results in: {', '.join(folders)}")
        lab.setWordWrap(True)
        lab.setProperty("role", "muted")
        lay.addWidget(lab)
        self.list = QListWidget()
        for m in modes:
            text = m.label + (f"     ({m.path.parent.name})" if len(folders) > 1 else "")
            it = QListWidgetItem(text)
            it.setToolTip(str(m.path))
            it.setData(Qt.UserRole, str(m.path))
            self.list.addItem(it)
        self.list.setCurrentRow(0)
        self.list.itemDoubleClicked.connect(lambda _: self.accept())
        lay.addWidget(self.list, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.Open | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def path(self) -> str:
        it = self.list.currentItem()
        return it.data(Qt.UserRole) if it is not None else ""
