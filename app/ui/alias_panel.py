from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLineEdit, QCheckBox, QDialog, QFormLayout,
    QDialogButtonBox, QLabel, QHeaderView, QMessageBox, QAbstractItemView,
    QGroupBox, QListWidget, QListWidgetItem
)
from PySide6.QtCore import Qt
from app.core.alias_manager import AliasEntry


class AliasDialog(QDialog):
    def __init__(self, parent=None, alias: AliasEntry = None):
        super().__init__(parent)
        self.setWindowTitle('编辑别名' if alias else '新增别名')
        self.alias = alias

        layout = QFormLayout(self)

        self.name_edit = QLineEdit()
        self.cmd_edit = QLineEdit()
        self.interactive_cb = QCheckBox('仅交互式终端生效 (推荐)')
        self.interactive_cb.setChecked(True)
        self.comment_edit = QLineEdit()

        layout.addRow('别名名称:', self.name_edit)
        layout.addRow('实际命令:', self.cmd_edit)
        layout.addRow('', self.interactive_cb)
        layout.addRow('备注:', self.comment_edit)

        if alias:
            self.name_edit.setText(alias.name)
            self.cmd_edit.setText(alias.command)
            self.interactive_cb.setChecked(alias.interactive_only)
            self.comment_edit.setText(alias.comment)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addRow(self.buttons)

    def get_alias(self) -> AliasEntry:
        return AliasEntry(
            name=self.name_edit.text().strip(),
            command=self.cmd_edit.text(),
            interactive_only=self.interactive_cb.isChecked(),
            comment=self.comment_edit.text().strip(),
            enabled=True,
        )

    def accept(self):
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, '错误', '别名名称不能为空')
            return
        if not self.cmd_edit.text():
            QMessageBox.warning(self, '错误', '实际命令不能为空')
            return
        super().accept()


class AliasPanel(QWidget):
    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        self.mgr = service.alias_mgr
        self._dirty = False
        self._build_ui()
        self._reload_from_disk()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        title_bar = QHBoxLayout()
        title = QLabel('Alias 别名管理')
        title.setStyleSheet('font-size: 16px; font-weight: bold;')
        self.status_label = QLabel('● 已同步')
        self.status_label.setStyleSheet('color: #27ae60; font-size: 12px;')
        title_bar.addWidget(title)
        title_bar.addWidget(self.status_label)
        title_bar.addStretch()
        layout.addLayout(title_bar)

        top_layout = QHBoxLayout()
        self.sudo_cb = QCheckBox('启用 sudo 兼容 (sudo 可识别别名)')
        self.sudo_cb.stateChanged.connect(self._on_sudo_toggle)
        top_layout.addWidget(self.sudo_cb)
        top_layout.addStretch()
        layout.addLayout(top_layout)

        toolbar = QHBoxLayout()
        self.add_btn = QPushButton('新增')
        self.edit_btn = QPushButton('编辑')
        self.delete_btn = QPushButton('删除')
        self.batch_btn = QPushButton('批量删除')
        self.import_btn = QPushButton('导入系统已有')
        self.import_btn.setStyleSheet('background-color: #27ae60; color: white; border: none;')
        self.save_btn = QPushButton('保存到文件')
        self.save_btn.setStyleSheet('background-color: #3498db; color: white; border: none;')
        self.reload_btn = QPushButton('从文件加载')
        self.add_btn.clicked.connect(self._on_add)
        self.edit_btn.clicked.connect(self._on_edit)
        self.delete_btn.clicked.connect(self._on_delete)
        self.batch_btn.clicked.connect(self._on_batch_delete)
        self.import_btn.clicked.connect(self._on_import)
        self.save_btn.clicked.connect(self._on_save)
        self.reload_btn.clicked.connect(self._on_reload)
        toolbar.addWidget(self.add_btn)
        toolbar.addWidget(self.edit_btn)
        toolbar.addWidget(self.delete_btn)
        toolbar.addWidget(self.batch_btn)
        toolbar.addWidget(self.import_btn)
        toolbar.addStretch()
        toolbar.addWidget(self.save_btn)
        toolbar.addWidget(self.reload_btn)
        layout.addLayout(toolbar)

        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(['别名', '命令', '仅交互', '备注'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.itemDoubleClicked.connect(lambda _: self._on_edit())
        layout.addWidget(self.table)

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
            QMessageBox.information(self, '成功', '别名配置已保存到配置文件。\n\n提示: 需在终端执行 source ~/.bashrc 或重新打开终端才能生效。')
        except Exception as e:
            QMessageBox.critical(self, '失败', f'保存失败: {str(e)}')

    def _on_import(self):
        reply = QMessageBox.question(
            self, '导入系统已有别名',
            '将扫描系统配置文件（.bashrc 等），导入已存在的别名定义。\n'
            '已有的重复别名将被跳过。是否继续？',
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes
        )
        if reply != QMessageBox.Yes:
            return
        count = 0
        for scope in ['terminal', 'ssh', 'root']:
            try:
                count += self.mgr.import_from_system(scope)
            except Exception as e:
                QMessageBox.warning(self, '警告', f'导入 {scope} 时出错: {str(e)}')
        self._set_dirty(True)
        self._refresh_ui()
        if count > 0:
            QMessageBox.information(self, '导入完成', f'成功导入 {count} 个系统已有别名。\n\n注意: 请点击"保存到文件"将导入的别名写入 bashManage 管理区。')
        else:
            QMessageBox.information(self, '导入完成', '没有发现新的可导入别名。')

    def _refresh_ui(self):
        self.sudo_cb.blockSignals(True)
        self.sudo_cb.setChecked(self.mgr.sudo_compatible)
        self.sudo_cb.blockSignals(False)
        self.table.setRowCount(len(self.mgr.aliases))
        for row, alias in enumerate(self.mgr.aliases):
            self.table.setItem(row, 0, QTableWidgetItem(alias.name))
            self.table.setItem(row, 1, QTableWidgetItem(alias.command))
            inter_item = QTableWidgetItem('是' if alias.interactive_only else '否')
            inter_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 2, inter_item)
            self.table.setItem(row, 3, QTableWidgetItem(alias.comment))

    def _on_sudo_toggle(self, state):
        self.mgr.set_sudo_compatible(state == Qt.Checked)
        self._set_dirty(True)

    def _on_add(self):
        dlg = AliasDialog(self)
        if dlg.exec() == QDialog.Accepted:
            alias = dlg.get_alias()
            alias.scope = 'terminal'
            if not self.mgr.add_alias(alias):
                QMessageBox.warning(self, '错误', f'已存在别名 {alias.name}')
                return
            self._set_dirty(True)
            self._refresh_ui()

    def _on_edit(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, '提示', '请先选择一行')
            return
        old_alias = self.mgr.aliases[row]
        dlg = AliasDialog(self, old_alias)
        if dlg.exec() == QDialog.Accepted:
            new_alias = dlg.get_alias()
            new_alias.scope = getattr(old_alias, 'scope', 'terminal')
            self.mgr.update_alias(old_alias.name, new_alias)
            self._set_dirty(True)
            self._refresh_ui()

    def _on_delete(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, '提示', '请先选择一行')
            return
        alias = self.mgr.aliases[row]
        if QMessageBox.question(self, '确认', f'确定删除别名 {alias.name}?') == QMessageBox.Yes:
            self.mgr.delete_alias(alias.name)
            self._set_dirty(True)
            self._refresh_ui()

    def _on_batch_delete(self):
        if not self.mgr.aliases:
            QMessageBox.information(self, '提示', '暂无可删除的别名')
            return
        dlg = QDialog(self)
        dlg.setWindowTitle('批量删除别名')
        v = QVBoxLayout(dlg)
        label = QLabel('勾选要删除的别名:')
        v.addWidget(label)
        list_widget = QListWidget()
        for alias in self.mgr.aliases:
            item = QListWidgetItem(f'{alias.name} = "{alias.command}"')
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked)
            item.setData(Qt.UserRole, alias.name)
            list_widget.addItem(item)
        v.addWidget(list_widget)
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        v.addWidget(btns)
        if dlg.exec() == QDialog.Accepted:
            to_delete = []
            for i in range(list_widget.count()):
                item = list_widget.item(i)
                if item.checkState() == Qt.Checked:
                    to_delete.append(item.data(Qt.UserRole))
            if to_delete:
                self.mgr.delete_batch(to_delete)
                self._set_dirty(True)
                self._refresh_ui()
                QMessageBox.information(self, '完成', f'已删除 {len(to_delete)} 个别名')
