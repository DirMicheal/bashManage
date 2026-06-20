from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLineEdit, QComboBox, QLabel, QHeaderView, QMessageBox,
    QAbstractItemView, QRadioButton, QButtonGroup
)
from PySide6.QtCore import Qt


class PathPanel(QWidget):
    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        self.mgr = service.path_mgr
        self._dirty = False
        self._build_ui()
        self._reload_from_disk()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        title_bar = QHBoxLayout()
        title = QLabel('PATH 环境变量管理')
        title.setStyleSheet('font-size: 16px; font-weight: bold;')
        self.status_label = QLabel('● 已同步')
        self.status_label.setStyleSheet('color: #27ae60; font-size: 12px;')
        title_bar.addWidget(title)
        title_bar.addWidget(self.status_label)
        title_bar.addStretch()
        layout.addLayout(title_bar)

        desc = QLabel('自动去重，杜绝重复叠加。可选择路径添加到 PATH 的前面或后面。')
        desc.setStyleSheet('color: #666; margin-bottom: 10px;')
        layout.addWidget(desc)

        add_layout = QHBoxLayout()
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText('输入要添加的路径，例如: /usr/local/bin 或 $HOME/.local/bin')
        self.prepend_rb = QRadioButton('前置 (优先搜索)')
        self.append_rb = QRadioButton('后置 (最后搜索)')
        self.append_rb.setChecked(True)
        self.pos_group = QButtonGroup(self)
        self.pos_group.addButton(self.prepend_rb)
        self.pos_group.addButton(self.append_rb)
        self.add_btn = QPushButton('添加')
        self.add_btn.clicked.connect(self._on_add)
        add_layout.addWidget(self.path_edit, 3)
        add_layout.addWidget(self.prepend_rb)
        add_layout.addWidget(self.append_rb)
        add_layout.addWidget(self.add_btn)
        layout.addLayout(add_layout)

        toolbar = QHBoxLayout()
        self.up_btn = QPushButton('上移')
        self.down_btn = QPushButton('下移')
        self.delete_btn = QPushButton('删除')
        self.save_btn = QPushButton('保存到文件')
        self.save_btn.setStyleSheet('background-color: #3498db; color: white; border: none;')
        self.reload_btn = QPushButton('从文件加载')
        self.up_btn.clicked.connect(self._on_up)
        self.down_btn.clicked.connect(self._on_down)
        self.delete_btn.clicked.connect(self._on_delete)
        self.save_btn.clicked.connect(self._on_save)
        self.reload_btn.clicked.connect(self._on_reload)
        toolbar.addWidget(self.up_btn)
        toolbar.addWidget(self.down_btn)
        toolbar.addWidget(self.delete_btn)
        toolbar.addStretch()
        toolbar.addWidget(self.save_btn)
        toolbar.addWidget(self.reload_btn)
        layout.addLayout(toolbar)

        self.table = QTableWidget()
        self.table.setColumnCount(2)
        self.table.setHorizontalHeaderLabels(['路径', '位置'])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.table)

        preview_label = QLabel('当前生成的 PATH 值:')
        preview_label.setStyleSheet('margin-top: 10px; font-weight: bold;')
        layout.addWidget(preview_label)
        self.preview = QLineEdit()
        self.preview.setReadOnly(True)
        self.preview.setStyleSheet('background: #f5f5f5; padding: 6px;')
        layout.addWidget(self.preview)

    def _set_dirty(self, dirty: bool):
        self._dirty = dirty
        if dirty:
            self.status_label.setText('● 有未保存修改')
            self.status_label.setStyleSheet('color: #e67e22; font-size: 12px;')
        else:
            self.status_label.setText('● 已同步')
            self.status_label.setStyleSheet('color: #27ae60; font-size: 12px;')

    def _reload_from_disk(self):
        self.mgr.load_all_scopes()
        self._refresh_ui()
        self._set_dirty(False)

    def _on_reload(self):
        if self._dirty:
            reply = QMessageBox.question(
                self, '确认',
                '存在未保存的修改，从文件加载会丢弃所有未保存的修改，确定继续吗？',
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return
        self._reload_from_disk()

    def _on_save(self):
        try:
            self.mgr.save_all_scopes()
            self._set_dirty(False)
            QMessageBox.information(self, '成功', 'PATH 配置已保存到配置文件。\n\n提示: 需在终端执行 source ~/.bashrc 或重新打开终端才能生效。')
        except Exception as e:
            QMessageBox.critical(self, '失败', f'保存失败: {str(e)}')

    def _refresh_ui(self):
        self.table.setRowCount(len(self.mgr.entries))
        for row, entry in enumerate(self.mgr.entries):
            self.table.setItem(row, 0, QTableWidgetItem(entry.path))
            pos_item = QTableWidgetItem('前置' if entry.position == 'prepend' else '后置')
            pos_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 1, pos_item)
        self._update_preview()

    def _update_preview(self):
        prepend = [e.path for e in self.mgr.entries if e.position == 'prepend']
        append = [e.path for e in self.mgr.entries if e.position == 'append']
        parts = prepend + ['$PATH'] + append
        self.preview.setText(':'.join(parts))

    def _on_add(self):
        path = self.path_edit.text().strip()
        if not path:
            QMessageBox.information(self, '提示', '请输入路径')
            return
        position = 'prepend' if self.prepend_rb.isChecked() else 'append'
        success = self.mgr.add_path(path, position)
        if not success:
            QMessageBox.warning(self, '提示', '该路径已存在，已自动去重')
        else:
            self.path_edit.clear()
        self._set_dirty(True)
        self._refresh_ui()

    def _on_up(self):
        row = self.table.currentRow()
        if row > 0:
            self.mgr.move_up(row)
            self._set_dirty(True)
            self._refresh_ui()
            self.table.selectRow(row - 1)

    def _on_down(self):
        row = self.table.currentRow()
        if row < self.table.rowCount() - 1:
            self.mgr.move_down(row)
            self._set_dirty(True)
            self._refresh_ui()
            self.table.selectRow(row + 1)

    def _on_delete(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, '提示', '请先选择一行')
            return
        entry = self.mgr.entries[row]
        self.mgr.remove_path(entry.path)
        self._set_dirty(True)
        self._refresh_ui()
