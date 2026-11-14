from typing import Optional
from PyQt6.QtWidgets import QStackedWidget, QMessageBox
from common.safe import logger
from common.state import state
from config.menu import SUPER_ROLES


class Router:
    def __init__(self, stack: QStackedWidget):
        self.stack = stack
        self.pages: dict = {}
        self._current_key: Optional[str] = None
        self._listeners = []

    def register(self, key, page):
        self.pages[key] = page
        self.stack.addWidget(page)

    def go(self, key: str):
        # ==================== ★ 权限检查 ====================
        current_user = state.hget("current_user", "username", "").strip()

        # 未登录：放行（程序启动时 router.go("monitor") 在登录前调用）
        if current_user:
            current_role = state.hget("current_user", "role", "").strip()
            is_super = current_role in SUPER_ROLES
            if not is_super:
                try:
                    from businessclass_lx import RolePermission
                    allowed = RolePermission().get_permissions(current_role) or []
                    if key not in allowed:
                        logger.warning(
                            f"[路由拦截] 用户【{current_user}】角色【{current_role}】"
                            f"无权限访问页面: {key}"
                        )
                        QMessageBox.warning(
                            self.stack.window(),
                            "无权限",
                            f"您没有访问【{key}】页面的权限。"
                        )
                        return
                except Exception as e:
                    logger.error(f"[路由拦截] 权限检查异常，默认拦截: {e}")
                    return
        # ==================== 权限检查结束 ====================

        if key not in self.pages:
            logger.warning(f"[Router] 未注册的页面: {key}")
            return

        if self._current_key and self._current_key in self.pages:
            old = self.pages[self._current_key]
            if hasattr(old, "on_leave"):
                try: old.on_leave()
                except Exception: pass

        self._current_key = key
        try: self.stack.setCurrentWidget(self.pages[key])
        except Exception: return

        new = self.pages[key]
        if hasattr(new, "on_enter"):
            try: new.on_enter()
            except Exception: logger.error(f"on_enter({key}) 异常", exc_info=True)

        for fn in self._listeners:
            try: fn(key)
            except Exception: pass

    def current_key(self) -> Optional[str]: return self._current_key
    def on_changed(self, fn): self._listeners.append(fn)