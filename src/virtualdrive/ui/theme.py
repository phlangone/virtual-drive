"""Restrained native desktop palette, with an independent dark HMI display."""
from PySide6.QtGui import QColor, QPalette


def apply_theme(app, dark):
    app.setStyle("Fusion")
    p = QPalette()
    colors = {
        QPalette.ColorRole.Window: "#25292e" if dark else "#f5f6f7",
        QPalette.ColorRole.WindowText: "#e5e8eb" if dark else "#252a30",
        QPalette.ColorRole.Base: "#1d2125" if dark else "#ffffff",
        QPalette.ColorRole.AlternateBase: "#292e33" if dark else "#f2f4f6",
        QPalette.ColorRole.Text: "#e5e8eb" if dark else "#252a30",
        QPalette.ColorRole.Button: "#343a40" if dark else "#edf0f2",
        QPalette.ColorRole.ButtonText: "#e5e8eb" if dark else "#252a30",
        QPalette.ColorRole.Highlight: "#367b95" if dark else "#356b80",
        QPalette.ColorRole.HighlightedText: "#ffffff",
        QPalette.ColorRole.ToolTipBase: "#333b42" if dark else "#ffffff",
        QPalette.ColorRole.ToolTipText: "#ffffff" if dark else "#20252a",
        QPalette.ColorRole.Mid: "#48515a" if dark else "#cbd1d6",
        QPalette.ColorRole.PlaceholderText: "#a0a8b0" if dark else "#747c85",
    }
    for role, color in colors.items():
        p.setColor(role, QColor(color))
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText,
                 QPalette.ColorRole.WindowText):
        p.setColor(QPalette.ColorGroup.Disabled, role, QColor("#899099"))
    app.setPalette(p)
    line = "#444c54" if dark else "#d3d8dc"
    panel = "#292e33" if dark else "#ffffff"
    app.setStyleSheet(f"""
        QGroupBox {{ border: 1px solid {line}; border-radius: 3px; margin-top: 11px;
                    padding: 8px; font-weight: 600; }}
        QGroupBox::title {{ subcontrol-origin: margin; left: 9px; padding: 0 4px; }}
        QPushButton {{ padding: 5px 9px; }}
        QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{ min-height: 22px; }}
        QTableView {{ gridline-color: {line}; }}
        QListWidget#navigation {{ border: 0; background: {panel}; }}
        QListWidget#navigation::item {{ padding: 0 12px; }}
        QHeaderView::section {{ padding: 5px 8px; border: 0; border-bottom: 1px solid {line}; border-right: 1px solid {line}; }}
        QTableView::item {{ padding: 2px 6px; }}
        QFrame#hmi {{ background: #cbd1d6; border: 1px solid #a5aeb5; border-radius: 5px; }}
        QLabel#hmiHeader {{ color: white; background: #47545e; padding: 6px; font-weight: bold; }}
        QLabel#hmiDisplay {{ color: #bce6cb; background: #253238; padding: 12px;
                             font-family: Consolas, monospace; font-size: 25px; }}
        QLabel#hmiState {{ color: #bce6cb; background: #253238; padding: 4px; }}
        QFrame#hmi QPushButton {{ color: #263039; background: #eef0f2; border: 1px solid #a8b0b7; border-radius: 2px; }}
        QFrame#hmi QPushButton:disabled {{ color: #878e95; background: #d7dadd; }}
        QFrame#hmi QPushButton:pressed {{ background: #b8c9ce; }}
        QFrame#hmi QPushButton#start {{ background: #dcebe0; color: #255d3e; }}
        QFrame#hmi QPushButton#stop {{ background: #f1dddd; color: #8b3434; }}
        QFrame#hmi QPushButton#start:disabled, QFrame#hmi QPushButton#stop:disabled {{ color: #878e95; background: #d7dadd; }}
    """)
