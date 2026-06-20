from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
    QPushButton, QLineEdit, QDialog, QFormLayout, QDialogButtonBox,
    QLabel, QMessageBox, QTextEdit, QSplitter, QGroupBox, QTableWidget,
    QTableWidgetItem, QHeaderView, QAbstractItemView
)
from PySide6.QtCore import Qt
from app.core.function_manager import FunctionDef


class FunctionDialog(QDialog):
    def __init__(self, parent=None, func: FunctionDef = None):
        super().__init__(parent)
        self.setWindowTitle('编辑函数' if func else '新增函数')
        self.resize(600, 500)
        self.func = func

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.name_edit = QLineEdit()
        self.comment_edit = QLineEdit()
        form.addRow('函数名:', self.name_edit)
        form.addRow('备注:', self.comment_edit)
        layout.addLayout(form)

        body_label = QLabel('函数体 (无需写 function name() { 和 })')
        layout.addWidget(body_label)

        self.body_edit = QTextEdit()
        self.body_edit.setFontFamily('Consolas, Monaco, monospace')
        self.body_edit.setPlaceholderText('例如:\n    echo "Hello $1"\n    return 0')
        layout.addWidget(self.body_edit, 1)

        self.validate_btn = QPushButton('语法校验')
        self.validate_btn.clicked.connect(self._on_validate)
        layout.addWidget(self.validate_btn)

        self.validation_result = QLabel()
        self.validation_result.setWordWrap(True)
        self.validation_result.setStyleSheet('padding: 8px; background: #f5f5f5;')
        layout.addWidget(self.validation_result)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        self.buttons.accepted.connect(self._on_ok)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

        if func:
            self.name_edit.setText(func.name)
            self.comment_edit.setText(func.comment)
            self.body_edit.setPlainText(func.body)

    def _on_validate(self):
        from app.core.function_manager import FunctionManager
        mgr = FunctionManager(None)
        errors = mgr.validate_syntax(self.body_edit.toPlainText())
        if not errors:
            self.validation_result.setText('✅ 语法校验通过')
            self.validation_result.setStyleSheet('padding: 8px; background: #d4edda; color: #155724;')
        else:
            lines = []
            for e in errors:
                icon = '❌' if e.severity == 'error' else '⚠️'
                lines.append(f'{icon} 第{e.line}行: {e.message}')
            self.validation_result.setText('\n'.join(lines))
            self.validation_result.setStyleSheet('padding: 8px; background: #f8d7da; color: #721c24;')

    def _on_ok(self):
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, '错误', '函数名不能为空')
            return
        if not self.body_edit.toPlainText().strip():
            QMessageBox.warning(self, '错误', '函数体不能为空')
            return
        from app.core.function_manager import FunctionManager
        mgr = FunctionManager(None)
        errors = mgr.validate_syntax(self.body_edit.toPlainText())
        fatal = [e for e in errors if e.severity == 'error']
        if fatal:
            self._on_validate()
            QMessageBox.warning(self, '错误', '存在语法错误，请修正后再保存')
            return
        super().accept()

    def get_function(self) -> FunctionDef:
        return FunctionDef(
            name=self.name_edit.text().strip(),
            body=self.body_edit.toPlainText().strip('\n'),
            comment=self.comment_edit.text().strip(),
            enabled=True,
            scope='terminal',
        )


class FunctionPanel(QWidget):
    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        self.mgr = service.func_mgr
        self._dirty = False
        self._build_ui()
        self._reload_from_disk()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        title_bar = QHBoxLayout()
        title = QLabel('自定义函数管理')
        title.setStyleSheet('font-size: 16px; font-weight: bold;')
        self.status_label = QLabel('● 已同步')
        self.status_label.setStyleSheet('color: #27ae60; font-size: 12px;')
        title_bar.addWidget(title)
        title_bar.addWidget(self.status_label)
        title_bar.addStretch()
        layout.addLayout(title_bar)

        splitter = QSplitter(Qt.Horizontal)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)

        toolbar = QHBoxLayout()
        self.add_btn = QPushButton('新增')
        self.edit_btn = QPushButton('编辑')
        self.delete_btn = QPushButton('删除')
        self.save_btn = QPushButton('保存到文件')
        self.save_btn.setStyleSheet('background-color: #3498db; color: white; border: none;')
        self.reload_btn = QPushButton('从文件加载')
        self.add_btn.clicked.connect(self._on_add)
        self.edit_btn.clicked.connect(self._on_edit)
        self.delete_btn.clicked.connect(self._on_delete)
        self.save_btn.clicked.connect(self._on_save)
        self.reload_btn.clicked.connect(self._on_reload)
        toolbar.addWidget(self.add_btn)
        toolbar.addWidget(self.edit_btn)
        toolbar.addWidget(self.delete_btn)
        toolbar.addWidget(self.save_btn)
        toolbar.addWidget(self.reload_btn)
        left_layout.addLayout(toolbar)

        self.func_list = QListWidget()
        self.func_list.itemSelectionChanged.connect(self._on_select)
        self.func_list.itemDoubleClicked.connect(lambda _: self._on_edit())
        left_layout.addWidget(self.func_list, 1)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)

        detail_group = QGroupBox('函数详情')
        detail_layout = QVBoxLayout(detail_group)
        self.detail_label = QLabel('请选择左侧函数查看详情')
        self.detail_label.setWordWrap(True)
        self.detail_label.setStyleSheet('font-family: monospace; padding: 10px; background: #f5f5f5;')
        detail_layout.addWidget(self.detail_label)
        right_layout.addWidget(detail_group)

        test_group = QGroupBox('运行测试')
        test_layout = QVBoxLayout(test_group)
        arg_layout = QHBoxLayout()
        arg_layout.addWidget(QLabel('参数:'))
        self.args_edit = QLineEdit()
        self.args_edit.setPlaceholderText('可选参数，空格分隔')
        arg_layout.addWidget(self.args_edit)
        self.test_btn = QPushButton('运行测试')
        self.test_btn.clicked.connect(self._on_test)
        arg_layout.addWidget(self.test_btn)
        test_layout.addLayout(arg_layout)
        self.test_output = QTextEdit()
        self.test_output.setReadOnly(True)
        self.test_output.setFontFamily('Consolas, Monaco, monospace')
        self.test_output.setPlaceholderText('运行输出将显示在这里...')
        test_layout.addWidget(self.test_output, 1)
        right_layout.addWidget(test_group, 1)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([250, 450])
        layout.addWidget(splitter, 1)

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
            QMessageBox.information(self, '成功', '函数已保存到配置文件。\n\n提示: 需在终端执行 source ~/.bashrc 或重新打开终端才能生效。')
        except Exception as e:
            QMessageBox.critical(self, '失败', f'保存失败: {str(e)}')

    def _refresh_ui(self):
        self.func_list.clear()
        for f in self.mgr.functions:
            item = QListWidgetItem(f.name)
            if f.comment:
                item.setToolTip(f.comment)
            self.func_list.addItem(item)

    def _on_select(self):
        row = self.func_list.currentRow()
        if row < 0:
            return
        func = self.mgr.functions[row]
        lines = []
        if func.comment:
            lines.append(f'# {func.comment}')
        lines.append(f'{func.name}() {{')
        for bl in func.body.split('\n'):
            lines.append(f'    {bl}')
        lines.append('}')
        self.detail_label.setText('\n'.join(lines))

    def _on_add(self):
        dlg = FunctionDialog(self)
        if dlg.exec() == QDialog.Accepted:
            func = dlg.get_function()
            if not self.mgr.add_function(func):
                QMessageBox.warning(self, '错误', f'已存在函数 {func.name}')
                return
            self._set_dirty(True)
            self._refresh_ui()

    def _on_edit(self):
        row = self.func_list.currentRow()
        if row < 0:
            QMessageBox.information(self, '提示', '请先选择一个函数')
            return
        old_func = self.mgr.functions[row]
        dlg = FunctionDialog(self, old_func)
        if dlg.exec() == QDialog.Accepted:
            new_func = dlg.get_function()
            new_func.scope = getattr(old_func, 'scope', 'terminal')
            self.mgr.update_function(old_func.name, new_func)
            self._set_dirty(True)
            self._refresh_ui()

    def _on_delete(self):
        row = self.func_list.currentRow()
        if row < 0:
            QMessageBox.information(self, '提示', '请先选择一个函数')
            return
        func = self.mgr.functions[row]
        if QMessageBox.question(self, '确认', f'确定删除函数 {func.name}?') == QMessageBox.Yes:
            self.mgr.delete_function(func.name)
            self._set_dirty(True)
            self._refresh_ui()
            self.detail_label.setText('请选择左侧函数查看详情')

    def _on_test(self):
        row = self.func_list.currentRow()
        if row < 0:
            QMessageBox.information(self, '提示', '请先选择一个函数')
            return
        func = self.mgr.functions[row]
        args = self.args_edit.text()
        self.test_output.append(f'$ {func.name} {args}\n')
        returncode, stdout, stderr = self.mgr.test_function(func, args)
        if stdout:
            self.test_output.append(stdout)
        if stderr:
            self.test_output.append(f'[stderr] {stderr}')
        self.test_output.append(f'\n[退出码: {returncode}]\n{"="*40}\n')
