import pytest
pytest.importorskip("PySide6", reason="GUI tests require the 'gui' extra")

from PySide6.QtWidgets import QApplication

from scfile.app.gui.window import MainWindow


def test_window(qapp: QApplication) -> None:
    window = MainWindow()
    window.show()
    qapp.processEvents()

    window.close()
    qapp.processEvents()
    assert not window.isVisible()
