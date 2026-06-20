import os
import shutil
from pathlib import Path
from typing import Optional


MARKER_START = '# >>> bashManage config start >>>'
MARKER_END = '# <<< bashManage config end <<<'


class ConfigFileManager:
    def __init__(self):
        self.home = str(Path.home())
        self.bashrc = os.path.join(self.home, '.bashrc')
        self.bash_profile = os.path.join(self.home, '.bash_profile')
        self.profile = os.path.join(self.home, '.profile')
        self.profile_d = '/etc/profile.d/bashmanage.sh'
        self.backup_dir = os.path.join(self.home, '.bashmanage_backups')

    def _ensure_backup_dir(self):
        if not os.path.exists(self.backup_dir):
            os.makedirs(self.backup_dir, exist_ok=True)

    def _backup_file(self, filepath: str):
        if not os.path.exists(filepath):
            return
        self._ensure_backup_dir()
        basename = os.path.basename(filepath)
        import time
        backup_name = f"{basename}.{int(time.time())}.bak"
        backup_path = os.path.join(self.backup_dir, backup_name)
        shutil.copy2(filepath, backup_path)

    def read_file(self, filepath: str) -> str:
        if not os.path.exists(filepath):
            return ''
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return f.read()
        except (UnicodeDecodeError, PermissionError):
            with open(filepath, 'r', encoding='latin-1') as f:
                return f.read()

    def write_file(self, filepath: str, content: str):
        parent = os.path.dirname(filepath)
        if parent and not os.path.exists(parent):
            os.makedirs(parent, exist_ok=True)
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)

    def extract_managed_section(self, filepath: str) -> str:
        content = self.read_file(filepath)
        if MARKER_START not in content or MARKER_END not in content:
            return ''
        start = content.index(MARKER_START) + len(MARKER_START)
        end = content.index(MARKER_END)
        return content[start:end].strip('\n')

    def replace_managed_section(self, filepath: str, new_section: str) -> bool:
        self._backup_file(filepath)
        content = self.read_file(filepath)

        if new_section:
            wrapped = f"\n{MARKER_START}\n{new_section}\n{MARKER_END}\n"
        else:
            wrapped = ''

        if MARKER_START in content and MARKER_END in content:
            start = content.index(MARKER_START)
            end = content.index(MARKER_END) + len(MARKER_END)
            while start > 0 and content[start - 1] == '\n':
                start -= 1
            while end < len(content) and content[end] == '\n':
                end += 1
            new_content = content[:start] + wrapped + content[end:]
        else:
            if content and not content.endswith('\n'):
                content += '\n'
            new_content = content + wrapped

        self.write_file(filepath, new_content)
        return True

    def ensure_bash_profile_links_bashrc(self) -> bool:
        linker_code = (
            '\n# >>> bashManage profile linkage >>>\n'
            'if [ -f ~/.bashrc ]; then\n'
            '    . ~/.bashrc\n'
            'fi\n'
            '# <<< bashManage profile linkage <<<\n'
        )
        link_marker_start = '# >>> bashManage profile linkage >>>'
        link_marker_end = '# <<< bashManage profile linkage <<<'

        content = self.read_file(self.bash_profile)
        if link_marker_start in content and link_marker_end in content:
            return True

        self._backup_file(self.bash_profile)
        if content and not content.endswith('\n'):
            content += '\n'
        content += linker_code
        self.write_file(self.bash_profile, content)
        return True

    def ensure_profile_d_exists(self) -> bool:
        try:
            content = (
                '#!/bin/bash\n'
                f'{MARKER_START}\n'
                f'{MARKER_END}\n'
            )
            self.write_file(self.profile_d, content)
            os.chmod(self.profile_d, 0o644)
            return True
        except PermissionError:
            return False

    def get_target_files(self, scope: str) -> list:
        files = []
        if scope in ('terminal', 'all'):
            files.append(self.bashrc)
        if scope in ('ssh', 'all'):
            files.append(self.bash_profile)
        if scope in ('root', 'all'):
            files.append(self.profile_d)
        return files
