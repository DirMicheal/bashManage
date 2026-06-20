from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QMessageBox,
    QGroupBox, QRadioButton, QButtonGroup, QTextEdit, QCheckBox,
    QProgressBar
)
from PySide6.QtCore import Qt


class DeployPanel(QWidget):
    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        self._build_ui()
        self._refresh_files_info()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        title = QLabel('配置生效分发')
        title.setStyleSheet('font-size: 16px; font-weight: bold; margin-bottom: 10px;')
        layout.addWidget(title)

        desc = QLabel(
            '选择配置生效的场景，工具会自动将配置写入对应的Bash配置文件。\n'
            '无需理解复杂的shell加载顺序规则，一切自动处理。'
        )
        desc.setStyleSheet('color: #666; margin-bottom: 15px;')
        layout.addWidget(desc)

        scope_group = QGroupBox('选择生效场景')
        scope_layout = QVBoxLayout(scope_group)

        self.rb_terminal = QRadioButton('桌面终端 (写入 ~/.bashrc)')
        self.rb_terminal.setToolTip('仅在打开桌面终端时生效')
        self.rb_ssh = QRadioButton('SSH 登录 (写入 ~/.bash_profile)')
        self.rb_ssh.setToolTip('通过SSH远程登录时生效，自动联动bashrc确保配置统一')
        self.rb_root = QRadioButton('全局所有用户 (写入 /etc/profile.d/bashmanage.sh)')
        self.rb_root.setToolTip('需要root权限，系统所有用户登录时均生效')
        self.rb_all = QRadioButton('所有场景 (推荐)')
        self.rb_all.setToolTip('桌面终端 + SSH + 全局，保证多终端配置统一')
        self.rb_all.setChecked(True)

        self.scope_group = QButtonGroup(self)
        self.scope_group.addButton(self.rb_terminal, 0)
        self.scope_group.addButton(self.rb_ssh, 1)
        self.scope_group.addButton(self.rb_root, 2)
        self.scope_group.addButton(self.rb_all, 3)
        self.scope_group.buttonClicked.connect(self._refresh_files_info)

        scope_layout.addWidget(self.rb_terminal)
        scope_layout.addWidget(self.rb_ssh)
        scope_layout.addWidget(self.rb_root)
        scope_layout.addWidget(self.rb_all)
        layout.addWidget(scope_group)

        linkage_group = QGroupBox('自动联动说明')
        linkage_layout = QVBoxLayout(linkage_group)
        linkage_info = QLabel(
            '• 选择 SSH 或所有场景时，自动在 .bash_profile 中添加加载 .bashrc 的代码\n'
            '• 两行联动代码自动插入，保证桌面终端和SSH登录配置一致\n'
            '• 所有修改的文件都会自动备份到 ~/.bashmanage_backups/ 目录'
        )
        linkage_info.setStyleSheet('color: #555;')
        linkage_layout.addWidget(linkage_info)
        layout.addWidget(linkage_group)

        files_group = QGroupBox('将写入的文件')
        files_layout = QVBoxLayout(files_group)
        self.files_info = QTextEdit()
        self.files_info.setReadOnly(True)
        self.files_info.setFontFamily('Consolas, Monaco, monospace')
        self.files_info.setMaximumHeight(150)
        files_layout.addWidget(self.files_info)
        layout.addWidget(files_group)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        btn_layout = QHBoxLayout()
        self.apply_btn = QPushButton('一键应用并保存')
        self.apply_btn.setStyleSheet(
            'padding: 12px 32px; font-size: 15px; font-weight: bold; '
            'background-color: #2196F3; color: white; border: none; border-radius: 4px;'
        )
        self.apply_btn.clicked.connect(self._on_apply)
        btn_layout.addStretch()
        btn_layout.addWidget(self.apply_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        hint_label = QLabel('保存后需重新打开终端或执行 source 对应文件才能生效。')
        hint_label.setStyleSheet('color: #888; margin-top: 10px;')
        hint_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(hint_label)

        layout.addStretch()

    def _get_selected_scope(self) -> str:
        if self.rb_terminal.isChecked():
            return 'terminal'
        elif self.rb_ssh.isChecked():
            return 'ssh'
        elif self.rb_root.isChecked():
            return 'root'
        else:
            return 'all'

    def _refresh_files_info(self):
        scope = self._get_selected_scope()
        files = self.service.get_target_files_info(scope)
        lines = []
        for f in files:
            status_icon = '✅' if f['writable'] else '❌'
            exist_icon = '📄' if f['exists'] else '🆕'
            status = '可写入' if f['writable'] else '无权限'
            lines.append(f'{status_icon} {exist_icon} {f["path"]}')
            lines.append(f'   └─ 状态: {"已存在" if f["exists"] else "将创建"} / {status}')
        self.files_info.setPlainText('\n\n'.join(lines))

    def _on_apply(self):
        scope = self._get_selected_scope()
        ok, msg = self.service.validate_scope_permission(scope)
        if not ok:
            QMessageBox.warning(self, '权限不足', msg)
            return
        reply = QMessageBox.question(
            self, '确认保存',
            f'确定要将所有配置保存到{self.service.get_scope_description(scope)}吗？\n\n'
            '文件修改前会自动备份。',
            QMessageBox.Yes | QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return

        self.progress.setVisible(True)
        self.progress.setRange(0, 0)
        self.apply_btn.setEnabled(False)

        from PySide6.QtCore import QTimer
        QTimer.singleShot(100, self._do_apply)

    def _do_apply(self):
        scope = self._get_selected_scope()
        success, message = self.service.save_all_to_scope(scope)
        self.progress.setVisible(False)
        self.apply_btn.setEnabled(True)
        if success:
            source_hint = self._get_source_hint(scope)
            QMessageBox.information(
                self, '保存成功',
                f'{message}\n\n{source_hint}'
            )
        else:
            QMessageBox.critical(self, '保存失败', message)
        self._refresh_files_info()

    def _get_source_hint(self, scope: str) -> str:
        hints = []
        if scope in ('terminal', 'all'):
            hints.append('桌面终端: 重新打开终端或执行: source ~/.bashrc')
        if scope in ('ssh', 'all'):
            hints.append('SSH登录: 重新登录或执行: source ~/.bash_profile')
        if scope in ('root', 'all'):
            hints.append('全局用户: 其他用户需重新登录或执行: source /etc/profile')
        if hints:
            return '立即生效方法:\n' + '\n'.join(f'  • {h}' for h in hints)
        return ''
