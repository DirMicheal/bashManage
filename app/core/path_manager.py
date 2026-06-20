import re
import os
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class PathEntry:
    path: str
    position: str = 'append'
    enabled: bool = True
    scope: str = 'terminal'


PATH_SECTION_HEADER = '# === PATH Configuration ==='


class PathManager:
    def __init__(self, config_manager):
        self.config_manager = config_manager
        self.entries: List[PathEntry] = []

    def parse_from_content(self, content: str) -> List[PathEntry]:
        entries = []
        if not content:
            return entries
        in_section = False
        for line in content.split('\n'):
            stripped = line.strip()
            if stripped == PATH_SECTION_HEADER:
                in_section = True
                continue
            if in_section and stripped.startswith('# === End PATH'):
                break
            if not in_section:
                continue
            if stripped.startswith('#') or not stripped:
                continue
            if 'PATH=' in stripped:
                path_value = self._extract_path_value(stripped)
                if path_value:
                    if stripped.startswith('PATH=') or 'export PATH=' in stripped:
                        if '$PATH' in path_value:
                            parts = path_value.split(':')
                            prepend_parts = []
                            append_parts = []
                            found_path_var = False
                            for p in parts:
                                p = p.strip().strip('"').strip("'")
                                if p == '$PATH':
                                    found_path_var = True
                                    continue
                                if p:
                                    if not found_path_var:
                                        prepend_parts.append(p)
                                    else:
                                        append_parts.append(p)
                            for p in prepend_parts:
                                entries.append(PathEntry(path=p, position='prepend'))
                            for p in append_parts:
                                entries.append(PathEntry(path=p, position='append'))
                        else:
                            for p in path_value.split(':'):
                                p = p.strip().strip('"').strip("'")
                                if p and p != '$PATH':
                                    entries.append(PathEntry(path=p, position='append'))
        return entries

    def _extract_path_value(self, line: str) -> str:
        match = re.search(r'PATH\s*=\s*["\']?(.+?)["\']?\s*$', line)
        if match:
            return match.group(1)
        return ''

    def load(self, scope: str = 'terminal'):
        files = self.config_manager.get_target_files(scope)
        self.entries = []
        for f in files:
            content = self.config_manager.extract_managed_section(f)
            self.entries.extend(self.parse_from_content(content))

    def load_all_scopes(self):
        all_entries = []
        for scope in ['terminal', 'ssh', 'root']:
            files = self.config_manager.get_target_files(scope)
            for f in files:
                content = self.config_manager.extract_managed_section(f)
                entries = self.parse_from_content(content)
                for e in entries:
                    e.scope = scope
                all_entries.extend(entries)
        self.entries = all_entries

    def _dedup(self, entries: List[PathEntry]) -> List[PathEntry]:
        seen = set()
        result = []
        for e in entries:
            normalized = os.path.normpath(os.path.expanduser(e.path)) if hasattr(os.path, 'normpath') else e.path
            if normalized not in seen:
                seen.add(normalized)
                result.append(e)
        return result

    def add_path(self, path: str, position: str = 'append') -> bool:
        for e in self.entries:
            if e.path == path:
                return False
        self.entries.append(PathEntry(path=path, position=position))
        self.entries = self._dedup(self.entries)
        return True

    def remove_path(self, path: str):
        self.entries = [e for e in self.entries if e.path != path]

    def move_up(self, index: int):
        if index > 0:
            self.entries[index], self.entries[index - 1] = self.entries[index - 1], self.entries[index]

    def move_down(self, index: int):
        if index < len(self.entries) - 1:
            self.entries[index], self.entries[index + 1] = self.entries[index + 1], self.entries[index]

    def generate_section(self, scope: str = 'terminal') -> str:
        prepend = [e for e in self.entries if e.scope == scope and e.position == 'prepend' and e.enabled]
        append = [e for e in self.entries if e.scope == scope and e.position == 'append' and e.enabled]
        lines = [PATH_SECTION_HEADER]
        if prepend or append:
            parts = []
            if prepend:
                parts.extend([e.path for e in prepend])
            parts.append('$PATH')
            if append:
                parts.extend([e.path for e in append])
            path_str = ':'.join(parts)
            lines.append(f'export PATH="{path_str}"')
        lines.append('# === End PATH Configuration ===')
        return '\n'.join(lines)

    def save(self, scope: str = 'terminal'):
        section = self.generate_section(scope)
        files = self.config_manager.get_target_files(scope)
        for f in files:
            old_content = self.config_manager.extract_managed_section(f)
            other_sections = self._remove_path_section(old_content)
            if other_sections:
                new_section = other_sections + '\n\n' + section
            else:
                new_section = section
            self.config_manager.replace_managed_section(f, new_section)

    def save_all_scopes(self):
        for scope in ['terminal', 'ssh', 'root']:
            self.save(scope)

    def _remove_path_section(self, content: str) -> str:
        if not content:
            return ''
        lines = content.split('\n')
        result = []
        skip = False
        for line in lines:
            stripped = line.strip()
            if stripped == PATH_SECTION_HEADER:
                skip = True
                continue
            if skip and stripped.startswith('# === End PATH'):
                skip = False
                continue
            if not skip:
                result.append(line)
        return '\n'.join(result).strip()
