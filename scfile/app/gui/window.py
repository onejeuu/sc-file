from pathlib import Path
from typing import override

from PySide6.QtCore import QEasingCurve, QSize, QVariantAnimation
from PySide6.QtGui import QCloseEvent, QColor, QIcon, QPainter, QPixmap, QResizeEvent, Qt
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from scfile.app import files
from scfile.app.consts import TITLE
from scfile.app.feedback import TaskFeedback
from scfile.app.game import GameRoot
from scfile.app.gui import strings
from scfile.app.gui.settings import Store
from scfile.app.gui.styles import Colors, Styles
from scfile.app.gui.tabs.animate import AnimateTab
from scfile.app.gui.tabs.convert import ConvertTab
from scfile.app.gui.tabs.mapcache import MapCacheTab
from scfile.app.gui.tabs.maptiles import MapTilesTab
from scfile.app.gui.tabs.settings import SettingsTab
from scfile.app.gui.tasks import TaskManager
from scfile.app.gui.widgets.footer import FooterWidget
from scfile.app.gui.widgets.titlebar import TitleBar, WindowResizeFrame
from scfile.app.gui.widgets.updates import VersionWidget
from scfile.app.localization import docs_url


SIDEBAR_COLLAPSED_WIDTH = 56
SIDEBAR_EXPANDED_WIDTH = 160
SIDEBAR_ANIMATION_DURATION = 180


class PageStack(QStackedWidget):
    def __init__(self):
        super().__init__()
        self.currentChanged.connect(self.updateGeometry)

    @override
    def minimumSizeHint(self) -> QSize:
        page = self.currentWidget()
        if page is None:
            return QSize()

        size = page.minimumSizeHint().expandedTo(page.minimumSize())
        size.setHeight(max(size.height(), page.heightForWidth(page.width())))
        return size

    @override
    def sizeHint(self) -> QSize:
        page = self.currentWidget()
        return page.sizeHint() if page else QSize()

    @override
    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.updateGeometry()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self._closing = False
        self._stopped = False

        self.store = Store()
        self.settings = self.store.load()
        strings.LANG = self.settings.language
        self._resolve_game_root()

        self.tasks = TaskManager(self)
        self.feedback = TaskFeedback(self.settings.verbose, timestamps=True)
        self.tasks.reported.connect(self.feedback)
        self.tasks.completed.connect(self.feedback.finish)
        self.tasks.busy_changed.connect(self._task_busy_changed)

        self._build_ui()

    def _resolve_game_root(self) -> None:
        game = GameRoot.find(self.settings.game_root or Path.home())
        if game is None or game.root == self.settings.game_root:
            return

        self.settings.game_root = game.root
        self.store.save(self.settings)

    def _build_ui(self) -> None:
        self.setWindowIcon(QIcon(str(files.resource("assets/app.ico"))))
        self.setWindowTitle(TITLE)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet(Styles.WINDOW)
        self.resize(1000, 800)

        root = QWidget()
        root.setObjectName("appRoot")
        root.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCentralWidget(root)

        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(1, 1, 1, 1)
        root_layout.setSpacing(0)

        body = QWidget()
        body.setObjectName("windowBody")
        body_layout = QGridLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        body_content = QWidget()
        layout = QHBoxLayout(body_content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setStyleSheet(Styles.SIDEBAR)
        sidebar.setFixedWidth(SIDEBAR_EXPANDED_WIDTH if self.settings.sidebar_expanded else SIDEBAR_COLLAPSED_WIDTH)
        self.sidebar_widget = sidebar
        self._sidebar_items: list[tuple[QPushButton, QLabel, str]] = []
        self._sidebar_animation = QVariantAnimation(self)
        self._sidebar_animation.setDuration(SIDEBAR_ANIMATION_DURATION)
        self._sidebar_animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._sidebar_animation.valueChanged.connect(self._resize_sidebar)
        self._sidebar_animation.finished.connect(self._finish_sidebar_animation)
        self.sidebar = QVBoxLayout(sidebar)
        self.sidebar.setContentsMargins(0, 0, 0, 12)
        self.sidebar.setSpacing(8)

        brand = QLabel()
        brand.setFixedSize(SIDEBAR_COLLAPSED_WIDTH - 1, 32)
        brand.setContentsMargins(1, 0, 0, 0)
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand.setPixmap(self.windowIcon().pixmap(18, 18))
        brand.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.sidebar.addWidget(brand, 0, Qt.AlignmentFlag.AlignLeft)
        self.sidebar.addSpacing(4)

        content = QWidget()
        content.setObjectName("mainContent")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 32, 0, 0)
        content_layout.setSpacing(0)
        self.stack = PageStack()
        self._help_urls: dict[int, str] = {}

        self.footer = FooterWidget()
        content_layout.addWidget(self.stack)
        content_layout.addWidget(self.footer)

        layout.addWidget(sidebar)
        layout.addWidget(content)
        body_layout.addWidget(body_content, 0, 0)

        self.title_bar = TitleBar(self)
        self.title_bar.sidebar_toggle.clicked.connect(self._toggle_sidebar)
        self.title_bar.set_sidebar_expanded(self.settings.sidebar_expanded)
        self.title_bar.set_sidebar_width(sidebar.width())
        body_layout.addWidget(self.title_bar, 0, 0, Qt.AlignmentFlag.AlignTop)

        root_layout.addWidget(body, 1)

        self.navigation = QButtonGroup(self)
        self.navigation.setExclusive(True)
        self.navigation.idClicked.connect(self.stack.setCurrentIndex)

        self.convert = ConvertTab(self.tasks, self.settings)
        self.convert.error.connect(self.feedback)
        self.convert.settings_changed.connect(self._save_settings)
        docs = docs_url(strings.LANG)
        self._add_tab(
            self.convert,
            "tab.convert",
            "assets/tab.convert.png",
            help_url=f"{docs}/latest/usage/convert.html",
        )

        self.animate = AnimateTab(self.tasks, self.settings)
        self._add_tab(
            self.animate,
            "tab.animate",
            "assets/tab.animate.png",
            help_url=f"{docs}/latest/usage/animate.html",
        )

        self.maptiles = MapTilesTab(self.tasks, self.settings)
        self.maptiles.error.connect(self.feedback)
        self._add_tab(
            self.maptiles,
            "tab.maptiles",
            "assets/tab.maptiles.png",
            help_url=f"{docs}/latest/usage/maptiles.html",
        )

        self.mapcache = MapCacheTab(self.tasks, self.settings)
        self._add_tab(
            self.mapcache,
            "tab.mapcache",
            "assets/tab.mapcache.png",
            help_url=f"{docs}/latest/usage/mapcache.html",
        )

        self.sidebar.addStretch()

        self.settings_tab = SettingsTab(self.settings)
        self.settings_tab.changed.connect(self._save_settings)
        self.settings_tab.game_root_changed.connect(self.mapcache.apply_game_root)
        self.settings_tab.game_root_changed.connect(self.animate.apply_game_root)
        self.settings_tab.game_root_changed.connect(self.maptiles.apply_game_root)
        self.settings_tab.path_resolution_changed.connect(self.mapcache.apply_path_resolution)
        self.settings_tab.path_resolution_changed.connect(self.animate.apply_path_resolution)
        self.settings_tab.path_resolution_changed.connect(self.maptiles.apply_path_resolution)
        self.settings_tab.verbose_changed.connect(self.feedback.set_verbose)
        self.settings_tab.export_path_changed.connect(self.convert.apply_export_path)
        self.settings_tab.export_path_changed.connect(self.animate.apply_export_path)
        self.settings_tab.export_path_changed.connect(self.maptiles.apply_export_path)
        self.settings_tab.export_path_changed.connect(self.mapcache.apply_export_path)
        self._add_tab(self.settings_tab, "tab.settings", "assets/tab.settings.png")

        self.version = VersionWidget()
        version_slot = QWidget()
        version_layout = QHBoxLayout(version_slot)
        version_layout.setContentsMargins(8, 0, 8, 0)
        version_layout.addWidget(self.version)
        self.sidebar.addWidget(version_slot)

        self.navigation.buttons()[0].setChecked(True)
        self.stack.setCurrentIndex(0)
        self._sync_footer(0)
        self.stack.currentChanged.connect(self._sync_footer)
        root.setFocus(Qt.FocusReason.OtherFocusReason)
        self.resize_frame = WindowResizeFrame(self, root, body)

    def _add_tab(self, widget: QWidget, title: str, icon: str, help_url: str | None = None) -> None:
        index = self.stack.addWidget(widget)
        if help_url:
            self._help_urls[index] = help_url

        button = QPushButton()
        button.setCheckable(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setStyleSheet(Styles.SIDEBAR_ITEM)
        button.setToolTip("" if self.settings.sidebar_expanded else strings.get(title))

        button_layout = QHBoxLayout(button)
        button_layout.setContentsMargins(0, 0, 0, 0)
        button_layout.setSpacing(0)

        icon_slot = QWidget()
        icon_slot.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        icon_slot.setFixedWidth(SIDEBAR_COLLAPSED_WIDTH)
        icon_layout = QHBoxLayout(icon_slot)
        icon_layout.setContentsMargins(0, 0, 0, 0)
        icon_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon_label = QLabel()
        icon_label.setFixedSize(20, 20)
        icon_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        sidebar_icon = self._sidebar_icon(icon)
        icon_label.setPixmap(sidebar_icon.pixmap(QSize(20, 20)))
        icon_layout.addWidget(icon_label)
        button_layout.addWidget(icon_slot)

        label = QLabel(strings.get(title), button)
        label.setObjectName("sidebarLabel")
        label.setContentsMargins(0, 0, 0, 0)
        label.setVisible(self.settings.sidebar_expanded)
        label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        button_layout.addWidget(label)
        button_layout.addStretch(1)

        def update_state(checked: bool) -> None:
            state = QIcon.State.On if checked else QIcon.State.Off
            icon_label.setPixmap(sidebar_icon.pixmap(QSize(20, 20), QIcon.Mode.Normal, state))
            color = Colors.ACCENT if checked else Colors.TEXT
            weight = "600" if checked else "400"
            label.setStyleSheet(f"color: {color}; font-weight: {weight};")

        button.toggled.connect(update_state)
        update_state(False)

        self.sidebar.addWidget(button)
        self.navigation.addButton(button, index)
        self._sidebar_items.append((button, label, title))

    def _toggle_sidebar(self) -> None:
        expanded = not self.settings.sidebar_expanded
        self.settings.sidebar_expanded = expanded
        self._save_settings()
        self.title_bar.set_sidebar_expanded(expanded)

        self._sidebar_animation.stop()
        self._set_sidebar_items(False)
        self._sidebar_animation.setStartValue(self.sidebar_widget.width())
        self._sidebar_animation.setEndValue(SIDEBAR_EXPANDED_WIDTH if expanded else SIDEBAR_COLLAPSED_WIDTH)
        self._sidebar_animation.start()

    def _set_sidebar_items(self, expanded: bool) -> None:
        for button, label, title in self._sidebar_items:
            label.setVisible(expanded)
            button.setToolTip("" if expanded else strings.get(title))

    def _resize_sidebar(self, width: int) -> None:
        self.sidebar_widget.setFixedWidth(int(width))
        self.title_bar.set_sidebar_width(int(width))

    def _finish_sidebar_animation(self) -> None:
        self._set_sidebar_items(self.settings.sidebar_expanded)

    def _sync_footer(self, index: int) -> None:
        self.footer.set_section_help(self._help_urls.get(index))

    def _sidebar_icon(self, resource: str) -> QIcon:
        raw = QPixmap(str(files.resource(resource)))
        icon = QIcon()
        icon.addPixmap(self._tint_icon(raw, Colors.TEXT.value), QIcon.Mode.Normal, QIcon.State.Off)
        icon.addPixmap(self._tint_icon(raw, Colors.ACCENT.value), QIcon.Mode.Normal, QIcon.State.On)
        icon.addPixmap(self._tint_icon(raw, Colors.TEXT_DISABLED.value), QIcon.Mode.Disabled, QIcon.State.Off)
        return icon

    @staticmethod
    def _tint_icon(source: QPixmap, color: QColor) -> QPixmap:
        tinted = QPixmap(source.size())
        tinted.fill(Qt.GlobalColor.transparent)

        painter = QPainter(tinted)
        painter.drawPixmap(0, 0, source)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(tinted.rect(), color)
        painter.end()
        return tinted

    def _save_settings(self) -> None:
        self.store.save(self.settings)

    def _task_busy_changed(self, busy: bool) -> None:
        if self._closing and not busy:
            self._shutdown()
            QApplication.quit()

    def _shutdown(self) -> None:
        if self._stopped:
            return

        self._stopped = True
        self.convert.stop()
        self.maptiles.stop()
        self.mapcache.stop()
        self.version.stop()

    @override
    def closeEvent(self, event: QCloseEvent) -> None:
        if self.tasks.busy:
            self._closing = True
            self.tasks.cancel()
            self.hide()
            event.ignore()
            return

        self._shutdown()
        event.accept()
