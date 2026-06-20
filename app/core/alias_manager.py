import re
from dataclasses import dataclass
from typing import List


@dataclass
class AliasEntry:
    name: str
    command: str
    interactive_only: bool = True
    comment: str = ''
    enabled: bool = True
    scope: str = 'terminal'


ALIAS_SECTION_HEADER = '# === Aliases ==='
INTERACTIVE_MARKER = '# interactive-only'
ALIAS_PATTERN = re.compile(r'^alias\s+([A-Za-z0-9_\-]+)\s*=\s*["\'](.*?)["\']\s*(.*)$')


class AliasManager:
    def __init__(self, config_manager):
        self.config_manager = config_manager
        self.aliases: List[AliasEntry] = []
        self.sudo_compatible: bool = False

    def parse_from_content(self, content: str) -> List[AliasEntry]:
        aliases = []
        if not content:
            return aliases
        in_section = False
        last_comment = ''
        for line in content.split('\n'):
            stripped = line.strip()
            if stripped == ALIAS_SECTION_HEADER:
                in_section = True
                last_comment = ''
                continue
            if in_section and stripped.startswith('# === End Aliases'):
                break
            if not in_section:
                continue
            if stripped.startswith('alias sudo='):
                self.sudo_compatible = True
                continue
            if stripped.startswith('#') and not stripped.startswith('# ==='):
                if INTERACTIVE_MARKER not in stripped:
                    last_comment = stripped.lstrip('#').strip()
                continue
            if not stripped.startswith('alias '):
                continue
            match = ALIAS_PATTERN.match(stripped)
            if match:
                name = match.group(1)
                command = match.group(2)
                rest = match.group(3)
                interactive_only = INTERACTIVE_MARKER in rest or INTERACTIVE_MARKER in last_comment
                aliases.append(AliasEntry(
                    name=name,
                    command=command,
                    interactive_only=interactive_only,
                    comment=last_comment if INTERACTIVE_MARKER not in last_comment else '',
                    enabled=True
                ))
            last_comment = ''
        return aliases

    def parse_from_full_content(self, content: str) -> List[AliasEntry]:
        aliases = []
        if not content:
            return aliases
        last_comment = ''
        in_if_interactive = False
        for line in content.split('\n'):
            stripped = line.strip()
            if stripped.startswith('# ==='):
                continue
            if '[[ $- == *i* ]]' in stripped or '[ -z "$PS1" ]' in stripped:
                if stripped.startswith('if'):
                    in_if_interactive = True
                continue
            if in_if_interactive and stripped == 'fi':
                in_if_interactive = False
                continue
            if stripped.startswith('#') and not stripped.startswith('#!'):
                comment_text = stripped.lstrip('#').strip()
                if comment_text and not comment_text.startswith('==='):
                    last_comment = comment_text
                continue
            if not stripped.startswith('alias '):
                if stripped:
                    last_comment = ''
                continue
            if 'bashManage' in stripped:
                continue
            match = ALIAS_PATTERN.match(stripped)
            if match:
                name = match.group(1)
                command = match.group(2)
                interactive_only = in_if_interactive
                aliases.append(AliasEntry(
                    name=name,
                    command=command,
                    interactive_only=interactive_only,
                    comment=last_comment,
                    enabled=True
                ))
            last_comment = ''
        return aliases

    def import_from_system(self, scope: str = 'terminal') -> int:
        files = self.config_manager.get_target_files(scope)
        count = 0
        for f in files:
            content = self.config_manager.read_file(f)
            entries = self.parse_from_full_content(content)
            for entry in entries:
                entry.scope = scope
                if not any(a.name == entry.name for a in self.aliases):
                    self.aliases.append(entry)
                    count += 1
        return count

    def load(self, scope: str = 'terminal'):
        files = self.config_manager.get_target_files(scope)
        self.aliases = []
        for f in files:
            content = self.config_manager.extract_managed_section(f)
            self.aliases.extend(self.parse_from_content(content))

    def load_all_scopes(self):
        all_aliases = []
        for scope in ['terminal', 'ssh', 'root']:
            files = self.config_manager.get_target_files(scope)
            for f in files:
                content = self.config_manager.extract_managed_section(f)
                aliases = self.parse_from_content(content)
                for a in aliases:
                    a.scope = scope
                all_aliases.extend(aliases)
        self.aliases = all_aliases

    def add_alias(self, alias: AliasEntry) -> bool:
        for a in self.aliases:
            if a.name == alias.name:
                return False
        self.aliases.append(alias)
        return True

    def update_alias(self, old_name: str, new_alias: AliasEntry):
        for i, a in enumerate(self.aliases):
            if a.name == old_name:
                self.aliases[i] = new_alias
                break

    def delete_alias(self, name: str):
        self.aliases = [a for a in self.aliases if a.name != name]

    def delete_batch(self, names: List[str]):
        self.aliases = [a for a in self.aliases if a.name not in names]

    def set_sudo_compatible(self, enabled: bool):
        self.sudo_compatible = enabled

    def generate_section(self, scope: str = 'terminal') -> str:
        lines = [ALIAS_SECTION_HEADER]
        if self.sudo_compatible:
            lines.append('alias sudo="sudo "')
        lines.append('')
        for a in self.aliases:
            if a.scope != scope:
                continue
            if not a.enabled:
                continue
            if a.comment:
                lines.append(f'# {a.comment}')
            suffix = f'  {INTERACTIVE_MARKER}' if a.interactive_only else ''
            if a.interactive_only:
                lines.append(f'if [[ $- == *i* ]]; then')
                lines.append(f'    alias {a.name}="{a.command}"{suffix}')
                lines.append(f'fi')
            else:
                lines.append(f'alias {a.name}="{a.command}"{suffix}')
            lines.append('')
        lines.append('# === End Aliases ===')
        return '\n'.join(lines)

    def save(self, scope: str = 'terminal'):
        section = self.generate_section(scope)
        files = self.config_manager.get_target_files(scope)
        for f in files:
            old_content = self.config_manager.extract_managed_section(f)
            other_sections = self._remove_alias_section(old_content)
            if other_sections:
                new_section = other_sections + '\n\n' + section
            else:
                new_section = section
            self.config_manager.replace_managed_section(f, new_section)

    def save_all_scopes(self):
        for scope in ['terminal', 'ssh', 'root']:
            self.save(scope)

    def _remove_alias_section(self, content: str) -> str:
        if not content:
            return ''
        lines = content.split('\n')
        result = []
        skip = False
        for line in lines:
            stripped = line.strip()
            if stripped == ALIAS_SECTION_HEADER:
                skip = True
                continue
            if skip and stripped.startswith('# === End Aliases'):
                skip = False
                continue
            if not skip:
                result.append(line)
        return '\n'.join(result).strip()
