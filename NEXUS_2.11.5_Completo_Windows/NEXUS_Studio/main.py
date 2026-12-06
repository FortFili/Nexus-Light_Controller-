"""NEXUS Light Controller: responsive loading and branded startup."""
import sys
from pathlib import Path

from PySide6.QtCore import (
    Qt, QThread, Signal, QTimer, QPropertyAnimation,
    QEasingCurve
)
from PySide6.QtGui import QFont, QFontDatabase, QIcon, QPainter, QLinearGradient, QColor, QPen, QBrush
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QLabel,
    QProgressBar, QMessageBox, QGraphicsOpacityEffect
)

from nexus.widgets import Mark, PALETTES, stylesheet
from nexus import VERSION


class Loader(QThread):
    progress = Signal(int, str)
    ready = Signal(object, object, str)
    failed = Signal(str)

    def run(self):
        try:
            self.progress.emit(12, "Lettura del profilo")
            from nexus.config import load_profile, read_keys
            profile, warning = load_profile()
            try:
                keys = read_keys()
            except Exception:
                keys = {}
                warning += " Il file di abbinamento deve essere importato nuovamente."
            self.progress.emit(31, "Caricamento analisi audio")
            from nexus.audio import AudioEngine
            audio = AudioEngine(profile["audio"])
            self.progress.emit(64, "Inizializzazione rete ed effetti")
            from nexus.desk import Desk
            desk = Desk(profile, keys, audio)
            self.progress.emit(88, "Preparazione interfaccia")
            from nexus.ui import Window
            self.ready.emit(desk, Window, warning)
        except Exception as exc:
            self.failed.emit(str(exc))


class GradientAuthor(QLabel):
    """Centered gradient lettering; Qt opacity effect animates the whole label."""
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        font = self.font()
        font.setPixelSize(53)
        font.setWeight(QFont.Bold)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        name = self.text()
        width = metrics.horizontalAdvance(name)
        x = (self.width() - width) / 2
        baseline = (self.height() + metrics.ascent() - metrics.descent()) / 2
        gradient = QLinearGradient(x, 0, x + width, 0)
        gradient.setColorAt(0, QColor('#65ebc5'))
        gradient.setColorAt(.42, QColor('#f6f9ff'))
        gradient.setColorAt(.72, QColor('#dcefff'))
        gradient.setColorAt(1, QColor('#56b8df'))
        painter.setPen(QPen(QBrush(gradient), 1))
        painter.drawText(round(x), round(baseline), name)


class Splash(QWidget):
    """NEXUS splash: centered author, gentle fade-in, and smooth progress."""

    def __init__(self):
        super().__init__(None, Qt.SplashScreen | Qt.FramelessWindowHint)
        self.setObjectName("nx_splash")
        self.setFixedSize(820, 450)
        self.setStyleSheet("""
            QWidget#nx_splash { background: #090f1a; border: 1px solid #263a49; }
            QLabel#nx_eyebrow { color: #69edc5; font-size: 15px; font-weight: 700; }
            QLabel#nx_author { color: #f4f8fc; font-size: 49px; font-weight: 700; }
            QLabel#nx_description { color: #9eb4c2; font-size: 13px; letter-spacing: 3px; }
            QLabel#nx_version { color: #7da8a2; font-size: 12px; }
            QLabel#nx_stage { color: #a4b8c5; font-size: 12px; }
            QProgressBar { background: #23313e; border: none; border-radius: 3px; }
            QProgressBar::chunk { background: #69edc5; border-radius: 3px; }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(90, 74, 90, 62)
        layout.setSpacing(0)
        layout.addStretch(1)

        top = QLabel("NEXUS / LIGHT")
        top.setObjectName("nx_eyebrow")
        top.setAlignment(Qt.AlignCenter)
        layout.addWidget(top)
        layout.addSpacing(31)

        self.author = GradientAuthor("Filippo Grosso")
        self.author.setMinimumHeight(78)
        self.author.setObjectName("nx_author")
        self.author.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.author)
        layout.addSpacing(11)

        description = QLabel("LIGHTING CONTROL STUDIO")
        description.setObjectName("nx_description")
        description.setAlignment(Qt.AlignCenter)
        layout.addWidget(description)
        layout.addSpacing(14)

        version = QLabel(VERSION + "  ·  SVILUPPATO DA FILIPPO GROSSO")
        version.setObjectName("nx_version")
        version.setAlignment(Qt.AlignCenter)
        layout.addWidget(version)
        layout.addStretch(1)

        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        self.bar.setRange(0, 100)
        layout.addWidget(self.bar)
        layout.addSpacing(14)

        self.msg = QLabel("Inizializzazione NEXUS...")
        self.msg.setObjectName("nx_stage")
        self.msg.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.msg)

        # All animations are driven by Qt, not a blocking sleep.
        self.author_opacity = QGraphicsOpacityEffect(self.author)
        self.author.setGraphicsEffect(self.author_opacity)
        self.author_opacity.setOpacity(0)
        self.author_intro = QPropertyAnimation(self.author_opacity, b"opacity", self)
        self.author_intro.setStartValue(0.)
        self.author_intro.setEndValue(1.)
        self.author_intro.setDuration(720)
        self.author_intro.setEasingCurve(QEasingCurve.OutCubic)
        QTimer.singleShot(0, self.author_intro.start)

        self.bar_anim = QPropertyAnimation(self.bar, b"value", self)
        self.bar_anim.setDuration(220)
        self.bar_anim.setEasingCurve(QEasingCurve.InOutCubic)
        self._bar_target = 0

    def stage(self, percent, text):
        percent = min(100, max(0, int(percent)))
        self._bar_target = max(self._bar_target, percent)
        self.bar_anim.stop()
        self.bar_anim.setStartValue(self.bar.value())
        self.bar_anim.setEndValue(self._bar_target)
        self.bar_anim.start()
        self.msg.setText(text)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("NEXUS Light Controller")
    if sys.platform == "win32":
        # Taskbar shortcut identity, consistent with the bundled NEXUS icon.
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "FilippoGrosso.NEXUS.LightController")
        except (OSError, AttributeError):
            pass
    # PNG is reliably decoded by Qt on Windows; the .ico stays embedded as the
    # native Windows executable icon for Explorer and desktop shortcuts.
    root = Path(__file__).resolve().parent
    icon = QIcon(str(root / "nexus_icon.png"))
    if icon.isNull(): icon = QIcon(str(root / "nexus.ico"))
    app.setWindowIcon(icon)
    fonts = QFontDatabase.families()
    family = next((name for name in ("Inter", "Segoe UI", "DejaVu Sans") if name in fonts), app.font().family())
    app.setFont(QFont(family, 10))

    splash = Splash()
    splash.show()
    loader = Loader()

    def failed(message):
        splash.close()
        QMessageBox.critical(None, "Avvio NEXUS", message)
        app.exit(1)

    def display(desk, cls, warning):
        try:
            win = cls(desk, warning)
        except Exception as exc:
            failed(str(exc))
            return
        app.window = win
        if "--demo" not in sys.argv:
            win.device_page.mode.setChecked(False)
        # Finish progress at the exact moment the dashboard becomes ready.
        splash.bar_anim.stop()
        splash.bar.setValue(100)
        splash.msg.setText("Pronto")
        win.show()
        splash.close()

    def ready(desk, cls, warning):
        # Create the dashboard first; 100% means it is ready to be shown.
        display(desk, cls, warning)

    loader.progress.connect(splash.stage, Qt.QueuedConnection)
    loader.ready.connect(ready, Qt.QueuedConnection)
    loader.failed.connect(failed, Qt.QueuedConnection)
    QTimer.singleShot(0, loader.start)
    rc = app.exec()
    loader.wait()
    return rc


if __name__ == "__main__":
    sys.exit(main())
