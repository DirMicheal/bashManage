from dataclasses import dataclass
from typing import List, Tuple, Optional


PS1_SECTION_HEADER = '# === PS1 Prompt ==='

ANSI_COLORS = {
    'black': '30', 'red': '31', 'green': '32', 'yellow': '33',
    'blue': '34', 'magenta': '35', 'cyan': '36', 'white': '37',
    'bright_black': '90', 'bright_red': '91', 'bright_green': '92',
    'bright_yellow': '93', 'bright_blue': '94', 'bright_magenta': '95',
    'bright_cyan': '96', 'bright_white': '97',
}

ANSI_BG_COLORS = {
    'none': '', 'black': '40', 'red': '41', 'green': '42', 'yellow': '43',
    'blue': '44', 'magenta': '45', 'cyan': '46', 'white': '47',
}

BASIC_FIELDS = [
    ('user', '\\u', '用户名'),
    ('host', '\\h', '主机名'),
    ('fullhost', '\\H', '完整主机名'),
    ('dir', '\\w', '完整工作目录'),
    ('basenamedir', '\\W', '当前目录名'),
    ('date', '\\d', '日期'),
    ('time24', '\\t', '时间 24h'),
    ('time12', '\\@', '时间 12h'),
    ('newline', '\\n', '换行'),
    ('dollar', '\\$', '$ 提示符'),
    ('hash', '\\#', '命令编号'),
    ('jobs', '\\j', '后台任务数'),
]

COLOR_NAME_CN = {
    'black': '黑', 'red': '红', 'green': '绿', 'yellow': '黄',
    'blue': '蓝', 'magenta': '品红', 'cyan': '青', 'white': '白',
    'bright_black': '亮灰', 'bright_red': '亮红', 'bright_green': '亮绿',
    'bright_yellow': '亮黄', 'bright_blue': '亮蓝', 'bright_magenta': '亮品红',
    'bright_cyan': '亮青', 'bright_white': '亮白',
    'none': '无',
}


@dataclass
class PS1Segment:
    field: str
    text: str
    fg_color: str = 'white'
    bg_color: str = 'none'
    bold: bool = False


PRESET_TEMPLATES = {
    'local': {
        'name': '本地开发',
        'segments': [
            PS1Segment(field='user', text='\\u', fg_color='green', bold=True),
            PS1Segment(field='text', text='@', fg_color='white'),
            PS1Segment(field='host', text='\\h', fg_color='green'),
            PS1Segment(field='text', text=':', fg_color='white'),
            PS1Segment(field='dir', text='\\w', fg_color='bright_blue', bold=True),
            PS1Segment(field='newline', text='\\n', fg_color='white'),
            PS1Segment(field='dollar', text='\\$ ', fg_color='bright_green', bold=True),
        ]
    },
    'test': {
        'name': '测试环境',
        'segments': [
            PS1Segment(field='text', text='[TEST]', fg_color='yellow', bg_color='magenta', bold=True),
            PS1Segment(field='text', text=' ', fg_color='white'),
            PS1Segment(field='user', text='\\u', fg_color='yellow'),
            PS1Segment(field='text', text='@', fg_color='white'),
            PS1Segment(field='host', text='\\h', fg_color='yellow'),
            PS1Segment(field='text', text=':', fg_color='white'),
            PS1Segment(field='basenamedir', text='\\W', fg_color='cyan', bold=True),
            PS1Segment(field='text', text=' ', fg_color='white'),
            PS1Segment(field='time24', text='\\t', fg_color='bright_black'),
            PS1Segment(field='newline', text='\\n', fg_color='white'),
            PS1Segment(field='dollar', text='\\$ ', fg_color='yellow', bold=True),
        ]
    },
    'prod': {
        'name': '生产环境',
        'segments': [
            PS1Segment(field='text', text='[PROD]', fg_color='bright_white', bg_color='red', bold=True),
            PS1Segment(field='text', text=' ', fg_color='white'),
            PS1Segment(field='user', text='\\u', fg_color='red', bold=True),
            PS1Segment(field='text', text='@', fg_color='white'),
            PS1Segment(field='fullhost', text='\\H', fg_color='red', bold=True),
            PS1Segment(field='text', text=':', fg_color='white'),
            PS1Segment(field='basenamedir', text='\\W', fg_color='bright_blue'),
            PS1Segment(field='text', text=' ', fg_color='white'),
            PS1Segment(field='date', text='\\d', fg_color='bright_black'),
            PS1Segment(field='text', text=' ', fg_color='white'),
            PS1Segment(field='time24', text='\\t', fg_color='bright_black'),
            PS1Segment(field='newline', text='\\n', fg_color='white'),
            PS1Segment(field='dollar', text='\\$ ', fg_color='red', bold=True),
        ]
    },
}


class PS1Manager:
    def __init__(self, config_manager):
        self.config_manager = config_manager
        self.segments: List[PS1Segment] = PRESET_TEMPLATES['local']['segments'].copy()

    def load(self, scope: str = 'terminal'):
        files = self.config_manager.get_target_files(scope)
        for f in files:
            content = self.config_manager.extract_managed_section(f)
            ps1 = self._parse_content(content)
            if ps1:
                return
        self.segments = PRESET_TEMPLATES['local']['segments'].copy()

    def _parse_content(self, content: str) -> bool:
        if not content:
            return False
        in_section = False
        for line in content.split('\n'):
            stripped = line.strip()
            if stripped == PS1_SECTION_HEADER:
                in_section = True
                continue
            if in_section and stripped.startswith('# === End PS1'):
                break
            if not in_section:
                continue
            if stripped.startswith('export PS1=') or stripped.startswith('PS1='):
                ps1_value = stripped.split('=', 1)[1].strip().strip('"').strip("'")
                segments = self._parse_ps1_string(ps1_value)
                if segments:
                    self.segments = segments
                    return True
        return False

    def _parse_ps1_string(self, ps1: str) -> List[PS1Segment]:
        segments = []
        i = 0
        current_fg = 'white'
        current_bg = 'none'
        current_bold = False
        current_text = ''
        while i < len(ps1):
            if ps1[i:i+2] == '\\[':
                if current_text:
                    segments.append(PS1Segment(
                        field='text' if not any(ps1.endswith(f[1]) or current_text.endswith(f[1]) for f in BASIC_FIELDS) else self._detect_field(current_text),
                        text=current_text,
                        fg_color=current_fg,
                        bg_color=current_bg,
                        bold=current_bold,
                    ))
                    current_text = ''
                end = ps1.find('\\]', i)
                if end == -1:
                    break
                code = ps1[i+2:end]
                self._apply_ansi_code(code)
                i = end + 2
            else:
                current_text += ps1[i]
                i += 1
        if current_text:
            segments.append(PS1Segment(
                field='text',
                text=current_text,
                fg_color=current_fg,
                bg_color=current_bg,
                bold=current_bold,
            ))
        return segments

    def _apply_ansi_code(self, code: str):
        pass

    def _detect_field(self, text: str) -> str:
        for field, esc, _ in BASIC_FIELDS:
            if text == esc:
                return field
        return 'text'

    def apply_template(self, template_name: str):
        if template_name in PRESET_TEMPLATES:
            self.segments = [PS1Segment(**s.__dict__) for s in PRESET_TEMPLATES[template_name]['segments']]

    def add_segment(self, segment: PS1Segment):
        self.segments.append(segment)

    def remove_segment(self, index: int):
        if 0 <= index < len(self.segments):
            self.segments.pop(index)

    def move_segment(self, index: int, direction: int):
        new_index = index + direction
        if 0 <= new_index < len(self.segments):
            self.segments[index], self.segments[new_index] = self.segments[new_index], self.segments[index]

    def update_segment(self, index: int, segment: PS1Segment):
        if 0 <= index < len(self.segments):
            self.segments[index] = segment

    def _segment_to_ps1(self, seg: PS1Segment) -> str:
        codes = []
        if seg.bold:
            codes.append('1')
        if seg.bg_color and seg.bg_color != 'none' and seg.bg_color in ANSI_BG_COLORS:
            codes.append(ANSI_BG_COLORS[seg.bg_color])
        if seg.fg_color and seg.fg_color in ANSI_COLORS:
            codes.append(ANSI_COLORS[seg.fg_color])
        if codes:
            return f'\\[\\e[{";".join(codes)}m\\]{seg.text}\\[\\e[0m\\]'
        return seg.text

    def generate_ps1(self) -> str:
        return ''.join(self._segment_to_ps1(s) for s in self.segments)

    def generate_preview_html(self) -> str:
        html_parts = ['<span style="font-family: monospace; font-size: 14px;">']
        for seg in self.segments:
            if seg.field == 'newline':
                html_parts.append('<br>')
                continue
            css = []
            fg_map = {
                'black': '#555555', 'red': '#ff5555', 'green': '#50fa7b', 'yellow': '#f1fa8c',
                'blue': '#6272a4', 'magenta': '#bd93f9', 'cyan': '#8be9fd', 'white': '#f8f8f2',
                'bright_black': '#6272a4', 'bright_red': '#ff6e6e', 'bright_green': '#69ff94',
                'bright_yellow': '#ffffa5', 'bright_blue': '#d6acff', 'bright_magenta': '#ff92df',
                'bright_cyan': '#a4ffff', 'bright_white': '#ffffff',
            }
            bg_map = {
                'none': '', 'black': '#282a36', 'red': '#ff5555', 'green': '#50fa7b',
                'yellow': '#f1fa8c', 'blue': '#6272a4', 'magenta': '#bd93f9',
                'cyan': '#8be9fd', 'white': '#f8f8f2',
            }
            if seg.fg_color in fg_map:
                css.append(f'color: {fg_map[seg.fg_color]}')
            if seg.bg_color and seg.bg_color != 'none' and seg.bg_color in bg_map:
                css.append(f'background-color: {bg_map[seg.bg_color]}; padding: 1px 3px;')
            if seg.bold:
                css.append('font-weight: bold')
            preview_text = self._preview_replace(seg)
            if css:
                html_parts.append(f'<span style="{"; ".join(css)}">{preview_text}</span>')
            else:
                html_parts.append(preview_text)
        html_parts.append('</span>')
        return ''.join(html_parts)

    def _preview_replace(self, seg: PS1Segment) -> str:
        replacements = {
            '\\u': 'developer',
            '\\h': 'myhost',
            '\\H': 'myhost.example.com',
            '\\w': '/home/developer/projects',
            '\\W': 'projects',
            '\\d': 'Sat Jun 20',
            '\\t': '14:30:42',
            '\\@': '02:30 PM',
            '\\n': '\n',
            '\\$': '$',
            '\\#': '42',
            '\\j': '1',
        }
        text = seg.text
        for k, v in replacements.items():
            text = text.replace(k, v)
        return text

    def generate_section(self) -> str:
        lines = [PS1_SECTION_HEADER]
        ps1 = self.generate_ps1()
        lines.append(f'export PS1="{ps1}"')
        lines.append('# === End PS1 Prompt ===')
        return '\n'.join(lines)

    def save(self, scope: str = 'terminal'):
        section = self.generate_section()
        files = self.config_manager.get_target_files(scope)
        for f in files:
            old_content = self.config_manager.extract_managed_section(f)
            other_sections = self._remove_ps1_section(old_content)
            if other_sections:
                new_section = other_sections + '\n\n' + section
            else:
                new_section = section
            self.config_manager.replace_managed_section(f, new_section)

    def _remove_ps1_section(self, content: str) -> str:
        if not content:
            return ''
        lines = content.split('\n')
        result = []
        skip = False
        for line in lines:
            stripped = line.strip()
            if stripped == PS1_SECTION_HEADER:
                skip = True
                continue
            if skip and stripped.startswith('# === End PS1'):
                skip = False
                continue
            if not skip:
                result.append(line)
        return '\n'.join(result).strip()
