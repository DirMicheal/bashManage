from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QComboBox, QPushButton,
    QLabel, QMessageBox, QCheckBox, QGroupBox, QFormLayout
)
from app.core.lang_manager import LANG_OPTIONS


class LangPanel(QWidget):
    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        self.mgr = service.lang_mgr
        self._build_ui()
        self._reload_from_disk()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        title = QLabel('LANG 编码一键配置')
        title.setStyleSheet('font-size: 16px; font-weight: bold; margin-bottom: 10px;')
        layout.addWidget(title)

        desc = QLabel('解决中文乱码问题，一键设置终端编码。推荐使用 zh_CN.UTF-8')
        desc.setStyleSheet('color: #666; margin-bottom: 15px;')
        layout.addWidget(desc)

        group = QGroupBox('编码设置')
        form = QFormLayout(group)

        self.enabled_cb = QCheckBox('启用自定义 LANG 设置')
        self.enabled_cb.stateChanged.connect(self._on_toggle)
        form.addRow('', self.enabled_cb)

        self.lang_cb = QComboBox()
        for code, name in LANG_OPTIONS:
            self.lang_cb.addItem(f'{name} ({code})', code)
        form.addRow('LANG 编码:', self.lang_cb)

        self.lc_all_cb = QCheckBox('同时设置 LC_ALL (强制覆盖所有地区设置)')
        form.addRow('', self.lc_all_cb)

        layout.addWidget(group)

        btn_layout = QHBoxLayout()
        self.quick_btn = QPushButton('一键设置中文 UTF-8 (推荐)')
        self.quick_btn.setStyleSheet('padding: 8px 16px; font-weight: bold;')
        self.quick_btn.clicked.connect(self._on_quick_set)
        self.reset_btn = QPushButton('恢复默认')
        self.reset_btn.clicked.connect(self._on_reset)
        self.reload_btn = QPushButton('从文件刷新')
        self.reload_btn.clicked.connect(self._on_reload)
        btn_layout.addWidget(self.quick_btn)
        btn_layout.addStretch()
        btn_layout.addWidget(self.reload_btn)
        btn_layout.addWidget(self.reset_btn)
        layout.addLayout(btn_layout)

        info_box = QGroupBox('当前设置预览')
        info_layout = QVBoxLayout(info_box)
        self.preview = QLabel()
        self.preview.setStyleSheet('font-family: monospace; padding: 10px; background: #f5f5f5;')
        info_layout.addWidget(self.preview)
        layout.addWidget(info_box)

        layout.addStretch()

    def _reload_from_disk(self):
        self.mgr.load()
        self._refresh_ui()

    def _on_reload(self):
        self._reload_from_disk()

    def _refresh_ui(self):
        self.enabled_cb.blockSignals(True)
        self.enabled_cb.setChecked(self.mgr.config.enabled)
        self.enabled_cb.blockSignals(False)
        for i in range(self.lang_cb.count()):
            if self.lang_cb.itemData(i) == self.mgr.config.lang:
                self.lang_cb.setCurrentIndex(i)
        self.lc_all_cb.setChecked(bool(self.mgr.config.lc_all))
        self._update_preview()
        self._update_enabled_state()

    def _on_toggle(self, state):
        self._update_enabled_state()
        self._update_preview()

    def _update_enabled_state(self):
        enabled = self.enabled_cb.isChecked()
        self.lang_cb.setEnabled(enabled)
        self.lc_all_cb.setEnabled(enabled)

    def _update_preview(self):
        if not self.enabled_cb.isChecked():
            self.preview.setText('# LANG 配置未启用')
            return
        lang = self.lang_cb.currentData()
        lines = [f'export LANG="{lang}"']
        if self.lc_all_cb.isChecked():
            lines.append(f'export LC_ALL="{lang}"')
        self.preview.setText('\n'.join(lines))

    def _on_quick_set(self):
        self.enabled_cb.setChecked(True)
        for i in range(self.lang_cb.count()):
            if self.lang_cb.itemData(i) == 'zh_CN.UTF-8':
                self.lang_cb.setCurrentIndex(i)
        self.lc_all_cb.setChecked(False)
        self._apply_settings()
        QMessageBox.information(self, '完成', '已设置为中文 UTF-8，保存后生效')

    def _on_reset(self):
        self.enabled_cb.setChecked(False)
        self._update_preview()

    def _apply_settings(self):
        if self.enabled_cb.isChecked():
            lang = self.lang_cb.currentData()
            lc_all = lang if self.lc_all_cb.isChecked() else ''
            self.mgr.set_lang(lang, lc_all)
        else:
            self.mgr.disable()
