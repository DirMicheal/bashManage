from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLineEdit, QCheckBox, QComboBox, QDialog, QFormLayout,
    QDialogButtonBox, QLabel, QHeaderView, QMessageBox, QAbstractItemView
)
from PySide6.QtCore import Qt
from app.core.env_manager import EnvVariable


class EnvDialog(QDialog):
    def __init__(self, parent=None, var: EnvVariable = None):
        super().__init__(parent)
        self.setWindowTitle('编辑环境变量' if var else '新增环境变量')
        self.var = var

        layout = QFormLayout(self)

        self.name_edit = QLineEdit()
        self.value_edit = QLineEdit()
        self.export_cb = QCheckBox('导出 (export)')
        self.export_cb.setChecked(True)
        self.scope_cb = QComboBox()
        self.scope_cb.addItems([
            ('terminal', '桌面终端'),
            ('ssh', 'SSH登录'),
            ('root', '全局root'),
        ])
        self.scope_cb.setItemData(0, 'terminal')
        self.scope_cb.setItemData(1, 'ssh')
        self.scope_cb.setItemData(2, 'root')
        self.comment_edit = QLineEdit()

        layout.addRow('变量名:', self.name_edit)
        layout.addRow('变量值:', self.value_edit)
        layout.addRow('作用域:', self.scope_cb)
        layout.addRow('', self.export_cb)
        layout.addRow('备注:', self.comment_edit)

        if var:
            self.name_edit.setText(var.name)
            self.value_edit.setText(var.value)
            self.export_cb.setChecked(var.export)
            for i in range(self.scope_cb.count()):
                if self.scope_cb.itemData(i) == var.scope:
                    self.scope_cb.setCurrentIndex(i)
            self.comment_edit.setText(var.comment)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addRow(self.buttons)

    def get_variable(self) -> EnvVariable:
        return EnvVariable(
            name=self.name_edit.text().strip(),
            value=self.value_edit.text(),
            export=self.export_cb.isChecked(),
            scope=self.scope_cb.currentData(),
            comment=self.comment_edit.text().strip(),
        )

    def accept(self):
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, '错误', '变量名不能为空')
            return
        if not self.name_edit.text().strip().replace('_', '').isalnum():
            QMessageBox.warning(self, '错误', '变量名只能包含字母、数字和下划线')
            return
        super().accept()


class EnvPanel(QWidget):
    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        self.mgr = service.env_mgr
        self._build_ui()
        self._refresh()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        title = QLabel('环境变量管理')
        title.setStyleSheet('font-size: 16px; font-weight: bold; margin-bottom: 10px;')
        layout.addWidget(title)

        toolbar = QHBoxLayout()
        self.add_btn = QPushButton('新增')
        self.edit_btn = QPushButton('编辑')
        self.delete_btn = QPushButton('删除')
        self.refresh_btn = QPushButton('刷新')
        self.add_btn.clicked.connect(self._on_add)
        self.edit_btn.clicked.connect(self._on_edit)
        self.delete_btn.clicked.connect(self._on_delete)
        self.refresh_btn.clicked.connect(self._refresh)
        toolbar.addWidget(self.add_btn)
        toolbar.addWidget(self.edit_btn)
        toolbar.addWidget(self.delete_btn)
        toolbar.addStretch()
        toolbar.addWidget(self.refresh_btn)
        layout.addLayout(toolbar)

        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(['变量名', '变量值', '导出', '作用域', '备注'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.itemDoubleClicked.connect(lambda _: self._on_edit())
        layout.addWidget(self.table)

        hint = QLabel('提示: 勾选"导出"后子进程也能继承该变量。作用域决定配置写入哪个文件。')
        hint.setStyleSheet('color: #666; margin-top: 8px;')
        layout.addWidget(hint)

    def _refresh(self):
        self.mgr.load_all_scopes()
        self.table.setRowCount(len(self.mgr.variables))
        scope_cn = {'terminal': '桌面终端', 'ssh': 'SSH登录', 'root': '全局root'}
        for row, var in enumerate(self.mgr.variables):
            self.table.setItem(row, 0, QTableWidgetItem(var.name))
            self.table.setItem(row, 1, QTableWidgetItem(var.value))
            export_item = QTableWidgetItem('是' if var.export else '否')
            export_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 2, export_item)
            scope_item = QTableWidgetItem(scope_cn.get(var.scope, var.scope))
            scope_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 3, scope_item)
            self.table.setItem(row, 4, QTableWidgetItem(var.comment))

    def _on_add(self):
        dlg = EnvDialog(self)
        if dlg.exec() == QDialog.Accepted:
            var = dlg.get_variable()
            if any(v.name == var.name and v.scope == var.scope for v in self.mgr.variables):
                QMessageBox.warning(self, '错误', f'该作用域下已存在变量 {var.name}')
                return
            self.mgr.add_variable(var)
            self._refresh()

    def _on_edit(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, '提示', '请先选择一行')
            return
        old_var = self.mgr.variables[row]
        dlg = EnvDialog(self, old_var)
        if dlg.exec() == QDialog.Accepted:
            new_var = dlg.get_variable()
            self.mgr.update_variable(old_var.name, new_var)
            self._refresh()

    def _on_delete(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, '提示', '请先选择一行')
            return
        var = self.mgr.variables[row]
        if QMessageBox.question(self, '确认', f'确定删除变量 {var.name}?') == QMessageBox.Yes:
            self.mgr.delete_variable(var.name, var.scope)
            self._refresh()
