import re
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class EnvVariable:
    name: str
    value: str
    export: bool = True
    scope: str = 'terminal'
    comment: str = ''
    is_custom: bool = True

    def to_line(self) -> str:
        line = ''
        if self.comment:
            line += f'# {self.comment}\n'
        if self.export:
            line += f'export {self.name}="{self.value}"'
        else:
            line += f'{self.name}="{self.value}"'
        return line


ENV_SECTION_HEADER = '# === Environment Variables ==='
ENV_PATTERN = re.compile(
    r'^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*["\']?(.*?)["\']?\s*$'
)


class EnvManager:
    def __init__(self, config_manager):
        self.config_manager = config_manager
        self.variables: List[EnvVariable] = []

    def parse_from_content(self, content: str) -> List[EnvVariable]:
        variables = []
        if not content:
            return variables
        in_env_section = False
        last_comment = ''
        for line in content.split('\n'):
            stripped = line.strip()
            if stripped == ENV_SECTION_HEADER:
                in_env_section = True
                last_comment = ''
                continue
            if in_env_section and stripped.startswith('# ===') and stripped != ENV_SECTION_HEADER:
                in_env_section = False
            if not in_env_section:
                continue
            if stripped.startswith('#') and not stripped.startswith('# ==='):
                last_comment = stripped.lstrip('#').strip()
                continue
            match = ENV_PATTERN.match(stripped)
            if match:
                name = match.group(1)
                value = match.group(2)
                is_export = stripped.startswith('export')
                variables.append(EnvVariable(
                    name=name,
                    value=value,
                    export=is_export,
                    comment=last_comment,
                    is_custom=True
                ))
            last_comment = ''
        return variables

    def parse_from_full_content(self, content: str) -> List[EnvVariable]:
        variables = []
        if not content:
            return variables
        last_comment = ''
        skip_until_endif = False
        for line in content.split('\n'):
            stripped = line.strip()
            if 'bashManage' in stripped:
                continue
            if stripped.startswith('if ') or stripped.startswith('case '):
                skip_until_endif = True
                continue
            if skip_until_endif and (stripped == 'fi' or stripped == 'esac'):
                skip_until_endif = False
                continue
            if skip_until_endif:
                continue
            if stripped.startswith('#') and not stripped.startswith('#!'):
                comment_text = stripped.lstrip('#').strip()
                if comment_text and not comment_text.startswith('==='):
                    last_comment = comment_text
                continue
            if not stripped or stripped.startswith('PATH=') or stripped.startswith('export PATH='):
                if stripped:
                    last_comment = ''
                continue
            match = ENV_PATTERN.match(stripped)
            if match:
                name = match.group(1)
                value = match.group(2)
                is_export = stripped.startswith('export')
                if name in ('PATH', 'PS1', 'HOME', 'USER', 'HOSTNAME', 'SHELL', 'LANG', 'LC_ALL'):
                    last_comment = ''
                    continue
                variables.append(EnvVariable(
                    name=name,
                    value=value,
                    export=is_export,
                    comment=last_comment,
                    is_custom=True
                ))
            last_comment = ''
        return variables

    def import_from_system(self, scope: str = 'terminal') -> int:
        files = self.config_manager.get_target_files(scope)
        count = 0
        for f in files:
            content = self.config_manager.read_file(f)
            entries = self.parse_from_full_content(content)
            for entry in entries:
                entry.scope = scope
                if not any(v.name == entry.name and v.scope == scope for v in self.variables):
                    self.variables.append(entry)
                    count += 1
        return count

    def load(self, scope: str = 'terminal'):
        files = self.config_manager.get_target_files(scope)
        self.variables = []
        for f in files:
            content = self.config_manager.extract_managed_section(f)
            self.variables.extend(self.parse_from_content(content))

    def load_all_scopes(self):
        all_vars = []
        for scope in ['terminal', 'ssh', 'root']:
            files = self.config_manager.get_target_files(scope)
            for f in files:
                content = self.config_manager.extract_managed_section(f)
                vars_in_file = self.parse_from_content(content)
                for v in vars_in_file:
                    v.scope = scope
                    all_vars.append(v)
        self.variables = all_vars

    def add_variable(self, var: EnvVariable):
        self.variables.append(var)

    def update_variable(self, old_name: str, new_var: EnvVariable):
        for i, v in enumerate(self.variables):
            if v.name == old_name:
                self.variables[i] = new_var
                break

    def delete_variable(self, name: str, scope: str = None):
        self.variables = [
            v for v in self.variables
            if not (v.name == name and (scope is None or v.scope == scope))
        ]

    def generate_section(self, scope: str = 'terminal') -> str:
        lines = [ENV_SECTION_HEADER]
        for v in self.variables:
            if v.scope == scope:
                lines.append(v.to_line())
        lines.append('# === End Environment Variables ===')
        return '\n'.join(lines)

    def save(self, scope: str = 'terminal'):
        section = self.generate_section(scope)
        files = self.config_manager.get_target_files(scope)
        for f in files:
            old_content = self.config_manager.extract_managed_section(f)
            other_sections = self._remove_env_section(old_content)
            if other_sections:
                new_section = other_sections + '\n\n' + section
            else:
                new_section = section
            self.config_manager.replace_managed_section(f, new_section)

    def save_all_scopes(self):
        for scope in ['terminal', 'ssh', 'root']:
            self.save(scope)

    def _remove_env_section(self, content: str) -> str:
        if not content:
            return ''
        lines = content.split('\n')
        result = []
        skip = False
        for line in lines:
            stripped = line.strip()
            if stripped == ENV_SECTION_HEADER:
                skip = True
                continue
            if skip and stripped.startswith('# === End Environment Variables ==='):
                skip = False
                continue
            if not skip:
                result.append(line)
        return '\n'.join(result).strip()
