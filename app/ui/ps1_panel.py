from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
    QPushButton, QComboBox, QLabel, QMessageBox, QTextEdit, QGroupBox,
    QCheckBox, QLineEdit, QSplitter
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from app.core.ps1_manager import (
    PS1Segment, ANSI_COLORS, ANSI_BG_COLORS, BASIC_FIELDS,
    PRESET_TEMPLATES, COLOR_NAME_CN
)


class PS1Panel(QWidget):
    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        self.mgr = service.ps1_mgr
        self._build_ui()
        self._reload_from_disk()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        title = QLabel('PS1 提示符可视化编辑器')
        title.setStyleSheet('font-size: 16px; font-weight: bold; margin-bottom: 10px;')
        layout.addWidget(title)

        template_group = QGroupBox('预制模板')
        tpl_layout = QHBoxLayout(template_group)
        for tpl_key, tpl_data in PRESET_TEMPLATES.items():
            btn = QPushButton(tpl_data['name'])
            btn.clicked.connect(lambda checked, k=tpl_key: self._apply_template(k))
            tpl_layout.addWidget(btn)
        tpl_layout.addStretch()
        self.reload_btn = QPushButton('从文件刷新')
        self.reload_btn.clicked.connect(self._on_reload)
        tpl_layout.addWidget(self.reload_btn)
        layout.addWidget(template_group)

        splitter = QSplitter(Qt.Horizontal)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)

        preview_group = QGroupBox('实时预览')
        pv_layout = QVBoxLayout(preview_group)
        self.preview_label = QLabel()
        self.preview_label.setTextFormat(Qt.RichText)
        self.preview_label.setStyleSheet(
            'background: #282a36; padding: 15px; border-radius: 4px; min-height: 60px;'
        )
        pv_layout.addWidget(self.preview_label)
        left_layout.addWidget(preview_group)

        seg_group = QGroupBox('组成片段 (可拖动排序)')
        seg_layout = QVBoxLayout(seg_group)
        seg_toolbar = QHBoxLayout()
        self.add_text_btn = QPushButton('添加文本')
        self.add_field_btn = QPushButton('添加字段')
        self.del_seg_btn = QPushButton('删除')
        self.up_seg_btn = QPushButton('上移')
        self.down_seg_btn = QPushButton('下移')
        self.add_text_btn.clicked.connect(self._on_add_text)
        self.add_field_btn.clicked.connect(self._on_add_field)
        self.del_seg_btn.clicked.connect(self._on_delete_seg)
        self.up_seg_btn.clicked.connect(self._on_move_up)
        self.down_seg_btn.clicked.connect(self._on_move_down)
        seg_toolbar.addWidget(self.add_text_btn)
        seg_toolbar.addWidget(self.add_field_btn)
        seg_toolbar.addWidget(self.del_seg_btn)
        seg_toolbar.addWidget(self.up_seg_btn)
        seg_toolbar.addWidget(self.down_seg_btn)
        seg_layout.addLayout(seg_toolbar)

        self.seg_list = QListWidget()
        self.seg_list.currentRowChanged.connect(self._on_seg_select)
        seg_layout.addWidget(self.seg_list, 1)
        left_layout.addWidget(seg_group, 1)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)

        edit_group = QGroupBox('编辑选中片段')
        edit_form = QVBoxLayout(edit_group)

        self.field_type_cb = QComboBox()
        self.field_type_cb.addItem('纯文本', 'text')
        for field, esc, desc in BASIC_FIELDS:
            self.field_type_cb.addItem(f'{desc} ({esc})', field)
        self.field_type_cb.currentIndexChanged.connect(self._on_field_change)
        edit_form.addWidget(QLabel('类型:'))
        edit_form.addWidget(self.field_type_cb)

        self.text_edit = QLineEdit()
        self.text_edit.textChanged.connect(self._on_text_change)
        edit_form.addWidget(QLabel('文本内容 (仅纯文本):'))
        edit_form.addWidget(self.text_edit)

        self.fg_color_cb = QComboBox()
        for color_name in list(ANSI_COLORS.keys()):
            cn = COLOR_NAME_CN.get(color_name, color_name)
            self.fg_color_cb.addItem(cn, color_name)
            self._set_combo_color(self.fg_color_cb, color_name)
        self.fg_color_cb.currentIndexChanged.connect(self._on_color_change)
        edit_form.addWidget(QLabel('前景色:'))
        edit_form.addWidget(self.fg_color_cb)

        self.bg_color_cb = QComboBox()
        for color_name in ['none'] + list(ANSI_BG_COLORS.keys()):
            if color_name == 'none':
                self.bg_color_cb.addItem('无', 'none')
            else:
                cn = COLOR_NAME_CN.get(color_name, color_name)
                self.bg_color_cb.addItem(cn, color_name)
                self._set_combo_color(self.bg_color_cb, color_name, is_bg=True)
        self.bg_color_cb.currentIndexChanged.connect(self._on_color_change)
        edit_form.addWidget(QLabel('背景色:'))
        edit_form.addWidget(self.bg_color_cb)

        self.bold_cb = QCheckBox('加粗')
        self.bold_cb.stateChanged.connect(self._on_color_change)
        edit_form.addWidget(self.bold_cb)

        right_layout.addWidget(edit_group)

        ps1_group = QGroupBox('生成的 PS1 值')
        ps1_layout = QVBoxLayout(ps1_group)
        self.ps1_preview = QTextEdit()
        self.ps1_preview.setReadOnly(True)
        self.ps1_preview.setFontFamily('Consolas, Monaco, monospace')
        self.ps1_preview.setMaximumHeight(100)
        ps1_layout.addWidget(self.ps1_preview)
        right_layout.addWidget(ps1_group)

        right_layout.addStretch()

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([400, 350])
        layout.addWidget(splitter, 1)

    def _set_combo_color(self, combo, color_name, is_bg=False):
        fg_hex = {
            'black': '#555555', 'red': '#ff5555', 'green': '#50fa7b', 'yellow': '#f1fa8c',
            'blue': '#6272a4', 'magenta': '#bd93f9', 'cyan': '#8be9fd', 'white': '#f8f8f2',
            'bright_black': '#6272a4', 'bright_red': '#ff6e6e', 'bright_green': '#69ff94',
            'bright_yellow': '#ffffa5', 'bright_blue': '#d6acff', 'bright_magenta': '#ff92df',
            'bright_cyan': '#a4ffff', 'bright_white': '#ffffff',
        }
        hex_color = fg_hex.get(color_name, '#000000')
        if is_bg:
            combo.setItemData(combo.count() - 1, f'background-color: {hex_color}; color: #ffffff;', Qt.BackgroundRole)
        else:
            combo.setItemData(combo.count() - 1, hex_color, Qt.DecorationRole)

    def _reload_from_disk(self):
        self.mgr.load()
        self._refresh_ui()

    def _on_reload(self):
        self._reload_from_disk()

    def _refresh_ui(self):
        self._rebuild_seg_list()
        self._update_preview()

    def _rebuild_seg_list(self):
        self.seg_list.clear()
        for seg in self.mgr.segments:
            label = self._seg_display(seg)
            item = QListWidgetItem(label)
            self.seg_list.addItem(item)
        if self.mgr.segments:
            self.seg_list.setCurrentRow(0)

    def _seg_display(self, seg: PS1Segment) -> str:
        field_map = {f[0]: f[2] for f in BASIC_FIELDS}
        if seg.field == 'text':
            name = f'文本: "{seg.text}"'
        elif seg.field == 'newline':
            name = '换行'
        else:
            name = field_map.get(seg.field, seg.field)
        fg_cn = COLOR_NAME_CN.get(seg.fg_color, seg.fg_color)
        style = f'[fg={fg_cn}'
        if seg.bg_color and seg.bg_color != 'none':
            bg_cn = COLOR_NAME_CN.get(seg.bg_color, seg.bg_color)
            style += f', bg={bg_cn}'
        if seg.bold:
            style += ', bold'
        style += ']'
        return f'{name} {style}'

    def _update_preview(self):
        self.preview_label.setText(self.mgr.generate_preview_html())
        self.ps1_preview.setPlainText(f'export PS1="{self.mgr.generate_ps1()}"')

    def _apply_template(self, tpl_key):
        self.mgr.apply_template(tpl_key)
        self._rebuild_seg_list()
        self._update_preview()

    def _on_seg_select(self, row):
        if row < 0 or row >= len(self.mgr.segments):
            return
        seg = self.mgr.segments[row]
        self.field_type_cb.blockSignals(True)
        for i in range(self.field_type_cb.count()):
            if self.field_type_cb.itemData(i) == seg.field:
                self.field_type_cb.setCurrentIndex(i)
        self.field_type_cb.blockSignals(False)
        self.text_edit.blockSignals(True)
        self.text_edit.setText(seg.text if seg.field == 'text' else '')
        self.text_edit.blockSignals(False)
        self.text_edit.setEnabled(seg.field == 'text')
        self.fg_color_cb.blockSignals(True)
        for i in range(self.fg_color_cb.count()):
            if self.fg_color_cb.itemData(i) == seg.fg_color:
                self.fg_color_cb.setCurrentIndex(i)
        self.fg_color_cb.blockSignals(False)
        self.bg_color_cb.blockSignals(True)
        for i in range(self.bg_color_cb.count()):
            if self.bg_color_cb.itemData(i) == seg.bg_color:
                self.bg_color_cb.setCurrentIndex(i)
        self.bg_color_cb.blockSignals(False)
        self.bold_cb.blockSignals(True)
        self.bold_cb.setChecked(seg.bold)
        self.bold_cb.blockSignals(False)

    def _on_field_change(self, _):
        row = self.seg_list.currentRow()
        if row < 0:
            return
        field = self.field_type_cb.currentData()
        self.text_edit.setEnabled(field == 'text')
        if field != 'text':
            esc_map = {f[0]: f[1] for f in BASIC_FIELDS}
            self.mgr.segments[row].field = field
            self.mgr.segments[row].text = esc_map.get(field, '')
        else:
            self.mgr.segments[row].field = 'text'
            self.mgr.segments[row].text = self.text_edit.text()
        self._rebuild_seg_list()
        self.seg_list.setCurrentRow(row)
        self._update_preview()

    def _on_text_change(self, text):
        row = self.seg_list.currentRow()
        if row < 0:
            return
        if self.mgr.segments[row].field == 'text':
            self.mgr.segments[row].text = text
            self._rebuild_seg_list()
            self.seg_list.setCurrentRow(row)
            self._update_preview()

    def _on_color_change(self, _):
        row = self.seg_list.currentRow()
        if row < 0:
            return
        self.mgr.segments[row].fg_color = self.fg_color_cb.currentData()
        self.mgr.segments[row].bg_color = self.bg_color_cb.currentData()
        self.mgr.segments[row].bold = self.bold_cb.isChecked()
        self._rebuild_seg_list()
        self.seg_list.setCurrentRow(row)
        self._update_preview()

    def _on_add_text(self):
        seg = PS1Segment(field='text', text=' new text ', fg_color='white')
        self.mgr.add_segment(seg)
        self._rebuild_seg_list()
        self.seg_list.setCurrentRow(self.seg_list.count() - 1)
        self._update_preview()

    def _on_add_field(self):
        seg = PS1Segment(field='user', text='\\u', fg_color='green', bold=True)
        self.mgr.add_segment(seg)
        self._rebuild_seg_list()
        self.seg_list.setCurrentRow(self.seg_list.count() - 1)
        self._update_preview()

    def _on_delete_seg(self):
        row = self.seg_list.currentRow()
        if row < 0:
            QMessageBox.information(self, '提示', '请先选择一个片段')
            return
        self.mgr.remove_segment(row)
        self._rebuild_seg_list()
        self._update_preview()

    def _on_move_up(self):
        row = self.seg_list.currentRow()
        if row > 0:
            self.mgr.move_segment(row, -1)
            self._rebuild_seg_list()
            self.seg_list.setCurrentRow(row - 1)
            self._update_preview()

    def _on_move_down(self):
        row = self.seg_list.currentRow()
        if row < self.seg_list.count() - 1:
            self.mgr.move_segment(row, 1)
            self._rebuild_seg_list()
            self.seg_list.setCurrentRow(row + 1)
            self._update_preview()
