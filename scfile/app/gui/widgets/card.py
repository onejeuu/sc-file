from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from scfile.app.gui.styles import Colors, Styles


class CardWidget(QWidget):
    def __init__(self, title: str | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setStyleSheet(Styles.CARD)

        layout = QVBoxLayout(self)
        self.outer_layout = layout
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        if title:
            label = QLabel(title)
            label.setStyleSheet(Styles.CARD_TITLE)
            layout.addWidget(label)

        self.content = QVBoxLayout()
        self.content.setContentsMargins(0, 0, 0, 0)
        self.content.setSpacing(8)
        layout.addLayout(self.content)


class CalloutWidget(CardWidget):
    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent=parent)
        self.setObjectName("callout")
        self.setStyleSheet(Styles.CALLOUT)
        label = QLabel(title)
        label.setStyleSheet(f"{Styles.LABEL} color: {Colors.INFO};")
        self.outer_layout.insertWidget(0, label)
