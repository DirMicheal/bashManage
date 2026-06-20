from typing import List, Dict, Any
from app.core.config_manager import ConfigFileManager
from app.core.env_manager import EnvManager
from app.core.path_manager import PathManager
from app.core.alias_manager import AliasManager
from app.core.lang_manager import LangManager
from app.core.function_manager import FunctionManager
from app.core.ps1_manager import PS1Manager


class ApplicationService:
    def __init__(self):
        self.config_mgr = ConfigFileManager()
        self.env_mgr = EnvManager(self.config_mgr)
        self.path_mgr = PathManager(self.config_mgr)
        self.alias_mgr = AliasManager(self.config_mgr)
        self.lang_mgr = LangManager(self.config_mgr)
        self.func_mgr = FunctionManager(self.config_mgr)
        self.ps1_mgr = PS1Manager(self.config_mgr)

    def load_all(self):
        self.env_mgr.load_all_scopes()
        self.path_mgr.load_all_scopes()
        self.alias_mgr.load_all_scopes()
        self.lang_mgr.load('terminal')
        self.func_mgr.load_all_scopes()
        self.ps1_mgr.load('terminal')

    def get_scope_description(self, scope: str) -> str:
        descriptions = {
            'terminal': '桌面终端 (~/.bashrc)',
            'ssh': 'SSH登录 (~/.bash_profile)',
            'root': '全局root (/etc/profile.d/bashmanage.sh)',
            'all': '所有场景',
        }
        return descriptions.get(scope, scope)

    def validate_scope_permission(self, scope: str) -> tuple:
        import os
        if scope in ('root', 'all'):
            profile_d = self.config_mgr.profile_d
            if os.path.exists(profile_d):
                if not os.access(profile_d, os.W_OK):
                    return False, f'没有写入权限: {profile_d}，请使用 sudo 运行或调整权限'
            else:
                parent = os.path.dirname(profile_d)
                if not os.path.exists(parent):
                    return False, f'目录不存在: {parent}'
                if not os.access(parent, os.W_OK):
                    return False, f'没有写入权限: {parent}，请使用 sudo 运行'
        return True, ''

    def save_all_to_scope(self, scope: str) -> tuple:
        ok, msg = self.validate_scope_permission(scope)
        if not ok:
            return False, msg

        results = []
        try:
            if scope in ('terminal', 'ssh', 'all'):
                if scope in ('ssh', 'all'):
                    self.config_mgr.ensure_bash_profile_links_bashrc()

            if scope in ('root', 'all'):
                self.config_mgr.ensure_profile_d_exists()

            self.env_mgr.save(scope)
            results.append('环境变量已保存')

            self.path_mgr.save(scope)
            results.append('PATH配置已保存')

            self.alias_mgr.save(scope)
            results.append('别名配置已保存')

            self.lang_mgr.save(scope)
            results.append('LANG编码已保存')

            self.func_mgr.save(scope)
            results.append('自定义函数已保存')

            self.ps1_mgr.save(scope)
            results.append('PS1提示符已保存')

            return True, '\n'.join(results)
        except PermissionError as e:
            return False, f'权限不足: {str(e)}'
        except Exception as e:
            return False, f'保存失败: {str(e)}'

    def get_target_files_info(self, scope: str) -> List[Dict[str, Any]]:
        files = self.config_mgr.get_target_files(scope)
        result = []
        import os
        for f in files:
            result.append({
                'path': f,
                'exists': os.path.exists(f),
                'writable': os.access(f, os.W_OK) if os.path.exists(f) else os.access(os.path.dirname(f) if os.path.dirname(f) else '.', os.W_OK),
            })
        return result
