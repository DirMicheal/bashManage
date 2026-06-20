from dataclasses import dataclass
from typing import Optional


LANG_SECTION_HEADER = '# === LANG Configuration ==='

LANG_OPTIONS = [
    ('zh_CN.UTF-8', '中文 UTF-8 (推荐)'),
    ('en_US.UTF-8', '英文 UTF-8'),
    ('zh_CN.GB18030', '中文 GB18030'),
    ('zh_CN.GBK', '中文 GBK'),
    ('C.UTF-8', 'POSIX C UTF-8'),
    ('C', 'POSIX C (ASCII)'),
]


@dataclass
class LangConfig:
    lang: str = 'zh_CN.UTF-8'
    lc_all: str = ''
    enabled: bool = False


class LangManager:
    def __init__(self, config_manager):
        self.config_manager = config_manager
        self.config = LangConfig()

    def load(self, scope: str = 'terminal'):
        files = self.config_manager.get_target_files(scope)
        for f in files:
            content = self.config_manager.extract_managed_section(f)
            self._parse_content(content)
            if self.config.enabled:
                break

    def _parse_content(self, content: str):
        if not content:
            return
        in_section = False
        for line in content.split('\n'):
            stripped = line.strip()
            if stripped == LANG_SECTION_HEADER:
                in_section = True
                continue
            if in_section and stripped.startswith('# === End LANG'):
                break
            if not in_section:
                continue
            if stripped.startswith('export LANG='):
                self.config.lang = stripped.split('=', 1)[1].strip('"').strip("'")
                self.config.enabled = True
            elif stripped.startswith('export LC_ALL='):
                self.config.lc_all = stripped.split('=', 1)[1].strip('"').strip("'")

    def set_lang(self, lang: str, lc_all: str = ''):
        self.config.lang = lang
        self.config.lc_all = lc_all
        self.config.enabled = True

    def disable(self):
        self.config.enabled = False

    def generate_section(self) -> str:
        lines = [LANG_SECTION_HEADER]
        if self.config.enabled:
            lines.append(f'export LANG="{self.config.lang}"')
            if self.config.lc_all:
                lines.append(f'export LC_ALL="{self.config.lc_all}"')
        lines.append('# === End LANG Configuration ===')
        return '\n'.join(lines)

    def save(self, scope: str = 'terminal'):
        section = self.generate_section()
        files = self.config_manager.get_target_files(scope)
        for f in files:
            old_content = self.config_manager.extract_managed_section(f)
            other_sections = self._remove_lang_section(old_content)
            if other_sections:
                new_section = other_sections + '\n\n' + section
            else:
                new_section = section
            self.config_manager.replace_managed_section(f, new_section)

    def _remove_lang_section(self, content: str) -> str:
        if not content:
            return ''
        lines = content.split('\n')
        result = []
        skip = False
        for line in lines:
            stripped = line.strip()
            if stripped == LANG_SECTION_HEADER:
                skip = True
                continue
            if skip and stripped.startswith('# === End LANG'):
                skip = False
                continue
            if not skip:
                result.append(line)
        return '\n'.join(result).strip()
