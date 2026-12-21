"""自定义主题色选择器：HSV 拾色板 + 色相滑块 + RGB/HEX 输入 + 预设色块。

不依赖系统原生 QColorDialog，以贴合 MIUI9 深色设置界面的观感。
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .theme import ACCENT_PRESETS, normalize_hex


class HueSlider(QWidget):
    """竖直色相条（上红 → 下红），拖动选择色相。"""

    hueChanged = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._hue = 0.0  # 0..1
        self.setFixedWidth(22)
        self.setMinimumHeight(160)
        self.setCursor(Qt.PointingHandCursor)

    def set_hue(self, h: float):
        self._hue = min(1.0, max(0.0, h))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        rect = self.rect()
        grad = QLinearGradient(0, rect.top(), 0, rect.bottom())
        for pos, color in (
            (0.0, Qt.red), (0.17, Qt.yellow), (0.33, Qt.green),
            (0.5, Qt.cyan), (0.67, Qt.blue), (0.83, Qt.magenta), (1.0, Qt.red),
        ):
            grad.setColorAt(pos, color)
        p.fillRect(rect, grad)
        # 当前色相指示：白色横向指示线
        y = rect.top() + self._hue * rect.height()
        p.setPen(QPen(QColor(255, 255, 255, 230), 2))
        p.drawLine(rect.left(), int(y), rect.right(), int(y))
        p.setPen(QPen(QColor(0, 0, 0, 160), 1))
        p.drawLine(rect.left(), int(y) + 2, rect.right(), int(y) + 2)
        p.end()

    def _apply_pos(self, y: float):
        self._hue = min(1.0, max(0.0, (y - self.rect().top()) / max(1, self.rect().height())))
        self.update()
        self.hueChanged.emit(self._hue)

    def mousePressEvent(self, event):
        self._apply_pos(event.position().y())

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton:
            self._apply_pos(event.position().y())


class SaturationValuePicker(QWidget):
    """饱和度/明度拾色板：横轴饱和度、纵轴明度（上亮下暗）。"""

    svChanged = Signal(float, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._hue = 0.0
        self._sat = 1.0
        self._val = 1.0
        self.setMinimumSize(220, 160)
        self.setCursor(Qt.CrossCursor)

    def set_hue(self, h: float):
        self._hue = h
        self.update()

    def set_sv(self, s: float, v: float):
        self._sat = min(1.0, max(0.0, s))
        self._val = min(1.0, max(0.0, v))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        rect = self.rect()
        # 底色：当前色相的纯色
        p.fillRect(rect, QColor.fromHsvF(self._hue, 1.0, 1.0))
        # 横向：左白 → 右透明（饱和度）
        gs = QLinearGradient(rect.left(), 0, rect.right(), 0)
        gs.setColorAt(0, QColor(255, 255, 255, 255))
        gs.setColorAt(1, QColor(255, 255, 255, 0))
        p.fillRect(rect, gs)
        # 纵向：上透明 → 下黑（明度）
        gv = QLinearGradient(0, rect.top(), 0, rect.bottom())
        gv.setColorAt(0, QColor(0, 0, 0, 0))
        gv.setColorAt(1, QColor(0, 0, 0, 255))
        p.fillRect(rect, gv)
        # 选择光标
        x = rect.left() + self._sat * rect.width()
        y = rect.top() + (1 - self._val) * rect.height()
        p.setPen(QPen(QColor(255, 255, 255), 2))
        p.drawEllipse(QPointF(x, y), 7, 7)
        p.setPen(QPen(QColor(0, 0, 0), 1))
        p.drawEllipse(QPointF(x, y), 7, 7)
        p.end()

    def _apply_pos(self, pos):
        rect = self.rect()
        self._sat = min(1.0, max(0.0, (pos.x() - rect.left()) / max(1, rect.width())))
        self._val = min(1.0, max(0.0, 1 - (pos.y() - rect.top()) / max(1, rect.height())))
        self.update()
        self.svChanged.emit(self._sat, self._val)

    def mousePressEvent(self, event):
        self._apply_pos(event.position())

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton:
            self._apply_pos(event.position())


class ColorPickerDialog(QDialog):
    """主题色选择弹窗。exec() 后 accepted 时用 selected_color() 取色值。"""

    def __init__(self, current_hex: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("选择主题色")
        self.setMinimumWidth(420)
        self.setModal(True)
        self._updating = False
        self._color = QColor(normalize_hex(current_hex) or "#FF6900")
        self._build()
        self._sync_from_color()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        lay.addWidget(QLabel("预设颜色"))
        preset_grid = QGridLayout()
        preset_grid.setSpacing(6)
        for i, (name, hex_color) in enumerate(ACCENT_PRESETS):
            btn = QPushButton()
            btn.setObjectName("presetSwatch")
            btn.setFixedSize(40, 40)
            btn.setToolTip(f"{name}  {hex_color}")
            btn.setStyleSheet(f"background-color:{hex_color};")
            btn.clicked.connect(lambda checked=False, c=hex_color: self._set_color(QColor(c)))
            preset_grid.addWidget(btn, i // 4, i % 4)
        lay.addLayout(preset_grid)

        lay.addWidget(QLabel("自定义颜色"))
        picker_row = QHBoxLayout()
        self.sv_picker = SaturationValuePicker()
        self.hue_slider = HueSlider()
        picker_row.addWidget(self.sv_picker, stretch=1)
        picker_row.addWidget(self.hue_slider)
        lay.addLayout(picker_row)
        self.sv_picker.svChanged.connect(self._on_sv_changed)
        self.hue_slider.hueChanged.connect(self._on_hue_changed)

        # 数值输入区：格式下拉 + 对应输入
        input_row = QHBoxLayout()
        self.format_combo = QComboBox()
        self.format_combo.addItems(["RGB", "HEX"])
        input_row.addWidget(self.format_combo)
        self.hex_edit = QLineEdit()
        self.hex_edit.setPlaceholderText("#RRGGBB")
        self.hex_edit.setMaximumWidth(110)
        input_row.addWidget(self.hex_edit)
        input_row.addStretch()
        lay.addLayout(input_row)

        self.rgb_row = QHBoxLayout()
        self.spins = []
        for label_text in ("红", "绿", "蓝"):
            sub = QHBoxLayout()
            sub.addWidget(QLabel(label_text))
            spin = QSpinBox()
            spin.setRange(0, 255)
            spin.setButtonSymbols(QSpinBox.NoButtons)  # 去掉被压扁的上下箭头
            sub.addWidget(spin)
            self.spins.append(spin)
            self.rgb_row.addLayout(sub)
        lay.addLayout(self.rgb_row)

        # 预览
        preview_row = QHBoxLayout()
        preview_row.addWidget(QLabel("颜色预览"))
        self.preview = QLabel()
        self.preview.setObjectName("colorPreview")
        self.preview.setFixedHeight(30)
        preview_row.addWidget(self.preview, stretch=1)
        lay.addLayout(preview_row)

        # 按钮
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        ok_btn = QPushButton("完成")
        ok_btn.setObjectName("primaryBtn")
        ok_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(ok_btn)
        btn_row.addWidget(cancel_btn)
        lay.addLayout(btn_row)

        self.format_combo.currentTextChanged.connect(self._on_format_changed)
        self.hex_edit.textEdited.connect(self._on_hex_edited)
        for spin in self.spins:
            spin.valueChanged.connect(self._on_rgb_changed)
        self._on_format_changed(self.format_combo.currentText())  # 同步初始可见性

    # ---------- 同步逻辑 ----------

    def _sync_from_color(self):
        """把当前 QColor 同步到拾色板、预览、输入框。"""
        self._updating = True
        h, s, v, _ = self._color.getHsvF()
        self.sv_picker.set_hue(h)
        self.sv_picker.set_sv(s, v)
        self.hue_slider.set_hue(h)
        hex_color = self._color.name().upper()
        self._apply_preview(hex_color)
        self.hex_edit.setText(hex_color)
        r, g, b = self._color.red(), self._color.green(), self._color.blue()
        for spin, val in zip(self.spins, (r, g, b)):
            spin.setValue(val)
        self._updating = False

    def _apply_preview(self, hex_color: str):
        # 用参数控制预览色，避免 QSS 硬编码颜色被主题覆盖
        self.preview.setStyleSheet(
            f"background-color:{hex_color}; border:1px solid #888; border-radius:4px;"
        )

    def _set_color(self, color: QColor):
        self._color = color
        self._sync_from_color()

    def _on_sv_changed(self, s: float, v: float):
        if self._updating:
            return
        h, _, _, a = self._color.getHsvF()
        self._color = QColor.fromHsvF(h, s, v, a)
        self._sync_from_color()

    def _on_hue_changed(self, h: float):
        if self._updating:
            return
        _, s, v, a = self._color.getHsvF()
        self._color = QColor.fromHsvF(h, s, v, a)
        self._sync_from_color()

    def _on_hex_edited(self, text: str):
        if self._updating:
            return
        normalized = normalize_hex(text)
        if normalized:
            self._color = QColor(normalized)
            self._sync_from_color()

    def _on_rgb_changed(self, _value):
        if self._updating:
            return
        self._color = QColor(self.spins[0].value(), self.spins[1].value(), self.spins[2].value())
        self._sync_from_color()

    def _on_format_changed(self, text: str):
        # HEX 输入框始终显示（与参考图一致）；下拉仅切换 RGB 数值行的显隐
        show_rgb = text == "RGB"
        for i in range(self.rgb_row.count()):
            item = self.rgb_row.itemAt(i)
            widget = item.widget()
            if widget:
                widget.setVisible(show_rgb)
            else:
                # 子布局（红/绿/蓝各自是一个 QHBoxLayout）
                for j in range(item.count()):
                    sub = item.itemAt(j)
                    if sub.widget():
                        sub.widget().setVisible(show_rgb)

    def selected_color(self) -> str:
        """返回用户确认的色值 #RRGGBB。"""
        return self._color.name().upper()
