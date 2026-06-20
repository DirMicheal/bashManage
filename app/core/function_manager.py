import re
import subprocess
import tempfile
import os
from dataclasses import dataclass
from typing import List, Tuple, Optional


@dataclass
class FunctionDef:
    name: str
    body: str
    comment: str = ''
    enabled: bool = True
    scope: str = 'terminal'


FUNCTION_SECTION_HEADER = '# === Custom Functions ==='
FUNCTION_PATTERN = re.compile(
    r'^([A-Za-z_][A-Za-z0-9_]*)\s*\(\s*\)\s*\{?\s*$'
)


@dataclass
class SyntaxError:
    line: int
    message: str
    severity: str = 'error'


class FunctionManager:
    def __init__(self, config_manager):
        self.config_manager = config_manager
        self.functions: List[FunctionDef] = []

    def parse_from_content(self, content: str) -> List[FunctionDef]:
        functions = []
        if not content:
            return functions
        lines = content.split('\n')
        in_section = False
        in_function = False
        current_func = None
        current_body = []
        brace_count = 0
        last_comment = ''
        for i, line in enumerate(lines):
            stripped = line.strip()
            if stripped == FUNCTION_SECTION_HEADER:
                in_section = True
                last_comment = ''
                continue
            if in_section and stripped.startswith('# === End Custom Functions'):
                break
            if not in_section:
                continue
            if stripped.startswith('#') and not stripped.startswith('# ==='):
                if not in_function:
                    last_comment = stripped.lstrip('#').strip()
                continue
            func_match = FUNCTION_PATTERN.match(stripped)
            if func_match and not in_function:
                in_function = True
                current_func = FunctionDef(
                    name=func_match.group(1),
                    body='',
                    comment=last_comment,
                    enabled=True
                )
                current_body = []
                brace_count = 0
                if '{' in stripped:
                    brace_count += stripped.count('{')
                    brace_count -= stripped.count('}')
                last_comment = ''
                continue
            if in_function:
                if '{' in line:
                    brace_count += line.count('{')
                if '}' in line:
                    brace_count -= line.count('}')
                if brace_count <= 0 and stripped == '}':
                    current_func.body = '\n'.join(current_body).strip('\n')
                    functions.append(current_func)
                    in_function = False
                    current_func = None
                    current_body = []
                else:
                    current_body.append(line)
            last_comment = ''
        return functions

    def load(self, scope: str = 'terminal'):
        files = self.config_manager.get_target_files(scope)
        self.functions = []
        for f in files:
            content = self.config_manager.extract_managed_section(f)
            self.functions.extend(self.parse_from_content(content))

    def load_all_scopes(self):
        all_funcs = []
        for scope in ['terminal', 'ssh', 'root']:
            files = self.config_manager.get_target_files(scope)
            for f in files:
                content = self.config_manager.extract_managed_section(f)
                funcs = self.parse_from_content(content)
                for fn in funcs:
                    fn.scope = scope
                all_funcs.extend(funcs)
        self.functions = all_funcs

    def add_function(self, func: FunctionDef) -> bool:
        for f in self.functions:
            if f.name == func.name:
                return False
        self.functions.append(func)
        return True

    def update_function(self, old_name: str, new_func: FunctionDef):
        for i, f in enumerate(self.functions):
            if f.name == old_name:
                self.functions[i] = new_func
                break

    def delete_function(self, name: str):
        self.functions = [f for f in self.functions if f.name != name]

    def validate_syntax(self, body: str) -> List[SyntaxError]:
        errors = []
        lines = body.split('\n')
        single_quote_open = False
        double_quote_open = False
        paren_count = 0
        brace_count = 0
        bracket_count = 0
        backtick_count = 0
        for i, line in enumerate(lines, 1):
            stripped = line.strip()
            if stripped.startswith('#'):
                continue
            for ch in line:
                if ch == "'" and not double_quote_open:
                    single_quote_open = not single_quote_open
                elif ch == '"' and not single_quote_open:
                    double_quote_open = not double_quote_open
                elif ch == '`' and not single_quote_open and not double_quote_open:
                    backtick_count += 1
                if not single_quote_open and not double_quote_open:
                    if ch == '(':
                        paren_count += 1
                    elif ch == ')':
                        paren_count -= 1
                    elif ch == '{':
                        brace_count += 1
                    elif ch == '}':
                        brace_count -= 1
                    elif ch == '[':
                        bracket_count += 1
                    elif ch == ']':
                        bracket_count -= 1
            if 'return' in stripped:
                match = re.search(r'return\s+(\S+)', stripped)
                if match:
                    val = match.group(1)
                    try:
                        num = int(val)
                        if num < 0 or num > 255:
                            errors.append(SyntaxError(
                                line=i,
                                message=f'return 值 {num} 超出范围 (0-255)',
                                severity='warning'
                            ))
                    except ValueError:
                        errors.append(SyntaxError(
                            line=i,
                            message=f'return 值必须为整数，不能是 "{val}"',
                            severity='error'
                        ))
        if single_quote_open:
            errors.append(SyntaxError(line=len(lines), message='存在未闭合的单引号', severity='error'))
        if double_quote_open:
            errors.append(SyntaxError(line=len(lines), message='存在未闭合的双引号', severity='error'))
        if paren_count != 0:
            errors.append(SyntaxError(line=len(lines), message=f'括号未闭合 (不平衡: {paren_count})', severity='error'))
        if backtick_count % 2 != 0:
            errors.append(SyntaxError(line=len(lines), message='反引号未闭合', severity='error'))
        return errors

    def _find_bash(self) -> Optional[str]:
        import shutil
        bash = shutil.which('bash')
        if bash:
            return bash
        sh = shutil.which('sh')
        if sh:
            return sh
        candidates = [
            '/usr/bin/bash',
            '/bin/bash',
            '/usr/bin/sh',
            '/bin/sh',
            'C:/Program Files/Git/bin/bash.exe',
            'C:/Program Files (x86)/Git/bin/bash.exe',
        ]
        for c in candidates:
            if os.path.exists(c):
                return c
        return None

    def test_function(self, func: FunctionDef, args: str = '') -> Tuple[int, str, str]:
        bash_path = self._find_bash()
        if not bash_path:
            return -1, '', '未找到 bash 解释器，请确保系统已安装 bash（如 Git Bash、WSL 等）'
        script_content = f'#!/usr/bin/env bash\n\n{func.name}() {{\n{func.body}\n}}\n\n{func.name} {args}\n'
        tmp_path = None
        try:
            fd, tmp_path = tempfile.mkstemp(suffix='.sh', text=True)
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                f.write(script_content)
            try:
                os.chmod(tmp_path, 0o755)
            except (OSError, PermissionError):
                pass
            result = subprocess.run(
                [bash_path, tmp_path],
                capture_output=True,
                text=True,
                timeout=10
            )
            return result.returncode, result.stdout, result.stderr
        except subprocess.TimeoutExpired:
            return -1, '', '执行超时 (10秒)'
        except FileNotFoundError as e:
            return -1, '', f'找不到 bash 可执行文件: {str(e)}'
        except Exception as e:
            return -1, '', f'执行失败: {str(e)}'
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except (OSError, PermissionError):
                    pass

    def generate_section(self, scope: str = 'terminal') -> str:
        lines = [FUNCTION_SECTION_HEADER]
        for f in self.functions:
            if f.scope != scope:
                continue
            if not f.enabled:
                continue
            if f.comment:
                lines.append(f'# {f.comment}')
            lines.append(f'{f.name}() {{')
            for body_line in f.body.split('\n'):
                if body_line.strip():
                    lines.append(f'    {body_line}')
            lines.append('}')
            lines.append('')
        lines.append('# === End Custom Functions ===')
        return '\n'.join(lines)

    def save(self, scope: str = 'terminal'):
        section = self.generate_section(scope)
        files = self.config_manager.get_target_files(scope)
        for f in files:
            old_content = self.config_manager.extract_managed_section(f)
            other_sections = self._remove_function_section(old_content)
            if other_sections:
                new_section = other_sections + '\n\n' + section
            else:
                new_section = section
            self.config_manager.replace_managed_section(f, new_section)

    def save_all_scopes(self):
        for scope in ['terminal', 'ssh', 'root']:
            self.save(scope)

    def _remove_function_section(self, content: str) -> str:
        if not content:
            return ''
        lines = content.split('\n')
        result = []
        skip = False
        for line in lines:
            stripped = line.strip()
            if stripped == FUNCTION_SECTION_HEADER:
                skip = True
                continue
            if skip and stripped.startswith('# === End Custom Functions'):
                skip = False
                continue
            if not skip:
                result.append(line)
        return '\n'.join(result).strip()
