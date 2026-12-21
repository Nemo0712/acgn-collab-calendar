"""二次元联名日历 - 应用入口。"""
from __future__ import annotations

import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(APP_DIR))


def main():
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    # 高 DPI 支持
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("二次元联名日历")
    app.setQuitOnLastWindowClosed(False)  # 关闭窗口不退出（最小化到托盘）

    # 首次运行：加载种子数据
    from storage import EventStore
    from scrapers.seed import load_seed_events

    store = EventStore()
    if store.count() == 0:
        for ev in load_seed_events():
            store.upsert(ev)

    from gui.main_window import MainWindow

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
