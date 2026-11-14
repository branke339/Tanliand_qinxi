import hmac  # ★ 常数时间比较

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QMessageBox
)
from PyQt6.QtCore import Qt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError

from common.state import state
from common.safe import logger
from i18n.translator import I18n

# ============================================================
# 密码哈希器（与注册端参数保持一致）
# ============================================================
_PH = PasswordHasher(time_cost=3, memory_cost=131072, parallelism=1)


def _verify_pwd(stored: str, pwd: str) -> bool:
    """安全地验证密码，任何异常都返回 False。"""
    if not stored:
        _PH.hash("dummy")  # 无密码时也跑一次，保持耗时一致
        return False

    # 兼容旧明文数据（迁移期临时用，全部哈希后可删）
    if not stored.startswith("$argon2"):
        return hmac.compare_digest(
            stored.encode("utf-8"),
            pwd.encode("utf-8"),
        )

    try:
        return _PH.verify(stored, pwd)
    except VerificationError:
        return False


class LoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        # 强制移除右上角的问号，保持整洁
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)
        # ★ 调整高度，为新增的标签留出空间
        self.setFixedSize(350, 380)

        self._build_ui()

    def _build_ui(self):
        self.setWindowTitle(I18n.t("login.title", "系统登录"))

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(30, 30, 30, 20)
        main_layout.setSpacing(10)  # 稍微减小整体间距

        # ---- 1. 标题 ----
        self.lbl_title = QLabel(I18n.t("login.header", "用户登录"))
        self.lbl_title.setObjectName("login_title")
        self.lbl_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_title.setStyleSheet("font-size: 20px; font-weight: bold; color: #1e293b; margin-bottom: 10px;")
        main_layout.addWidget(self.lbl_title)

        # ---- 2. 工号输入框 ----
        # ★ 新增：工号标签（带红 *）
        lbl_user = QLabel(f'{I18n.t("login.label_user", "工号")} <span style="color:#ef4444;">*</span>')
        lbl_user.setStyleSheet("font-size: 13px; color: #475569; font-weight: bold; margin-left: 2px;")
        main_layout.addWidget(lbl_user)

        self.input_user = QLineEdit()
        self.input_user.setPlaceholderText(I18n.t("login.ph_user", "请输入工号"))
        self.input_user.setFixedHeight(42)
        self.input_user.setStyleSheet("""
            QLineEdit {
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                padding-left: 10px;
                font-size: 14px;
                background-color: #f8fafc;
            }
            QLineEdit:focus {
                border: 2px solid #3b82f6;
                background-color: #ffffff;
            }
        """)
        main_layout.addWidget(self.input_user)

        main_layout.addSpacing(5)  # 输入框之间的间距

        # ---- 3. 密码输入框 ----
        # ★ 新增：密码标签（带红 *）
        lbl_pwd = QLabel(f'{I18n.t("login.label_pwd", "密码")} <span style="color:#ef4444;">*</span>')
        lbl_pwd.setStyleSheet("font-size: 13px; color: #475569; font-weight: bold; margin-left: 2px;")
        main_layout.addWidget(lbl_pwd)

        self.input_pwd = QLineEdit()
        self.input_pwd.setPlaceholderText(I18n.t("login.ph_pwd", "请输入密码"))
        self.input_pwd.setFixedHeight(42)
        self.input_pwd.setEchoMode(QLineEdit.EchoMode.Password)  # 隐藏密码
        self.input_pwd.setStyleSheet(self.input_user.styleSheet())  # 复用输入框样式
        self.input_pwd.returnPressed.connect(self._on_login)
        main_layout.addWidget(self.input_pwd)

        main_layout.addSpacing(5)

        # ---- 4. 底部链接 ----
        h_links = QHBoxLayout()
        link_style = "color:#3b82f6; text-decoration:none; font-size: 13px;"

        self.lbl_register = QLabel(f'<a href="reg" style="{link_style}">{I18n.t("login.reg", "注册？")}</a>')
        self.lbl_forgot = QLabel(f'<a href="forgot" style="{link_style}">{I18n.t("login.forgot", "忘记密码？")}</a>')

        self.lbl_register.setOpenExternalLinks(False)
        self.lbl_forgot.setOpenExternalLinks(False)

        self.lbl_forgot.linkActivated.connect(self._on_forgot_click)
        self.lbl_register.linkActivated.connect(self._on_register_click)

        h_links.addWidget(self.lbl_register)
        h_links.addStretch(1)
        h_links.addWidget(self.lbl_forgot)
        main_layout.addLayout(h_links)

        main_layout.addSpacing(5)

        # ---- 5. 按钮区域 ----
        h_btns = QHBoxLayout()
        h_btns.setSpacing(15)

        # 取消按钮
        self.btn_cancel = QPushButton(I18n.t("login.btn_cancel", "取 消"))
        self.btn_cancel.setFixedHeight(42)
        self.btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cancel.setStyleSheet("""
            QPushButton {
                background-color: #f1f5f9;
                color: #475569;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                font-size: 15px;
            }
            QPushButton:hover {
                background-color: #e2e8f0;
            }
        """)
        self.btn_cancel.clicked.connect(self.reject)

        # 登录按钮
        self.btn_login = QPushButton(I18n.t("login.btn_ok", "登 录"))
        self.btn_login.setObjectName("primaryBtn")
        self.btn_login.setFixedHeight(42)
        self.btn_login.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_login.setStyleSheet("""
            QPushButton#primaryBtn {
                background-color: #2563eb;
                color: white;
                border-radius: 6px;
                font-size: 15px;
                font-weight: bold;
                border: none;
            }
            QPushButton#primaryBtn:hover {
                background-color: #1d4ed8;
            }
            QPushButton#primaryBtn:pressed {
                background-color: #1e40af;
            }
            QPushButton#primaryBtn:disabled {
                background-color: #93c5fd;
            }
        """)
        self.btn_login.clicked.connect(self._on_login)

        h_btns.addWidget(self.btn_cancel)
        h_btns.addWidget(self.btn_login)
        main_layout.addLayout(h_btns)

    # ============================================================
    # 登录逻辑
    # ============================================================
    def _on_login(self):
        user_input = self.input_user.text().strip()
        pwd_input = self.input_pwd.text().strip()

        if not user_input or not pwd_input:
            QMessageBox.warning(self, I18n.t("msg.warning", "提示"), I18n.t("login.msg_empty", "工号和密码不能为空！"))
            return

        try:
            from businessclass_lx import User
            user_manager = User()
            users = user_manager.query_user(Awork_number=user_input)

            if not users:
                _PH.hash("dummy")
                QMessageBox.critical(self, I18n.t("msg.error", "失败"), I18n.t("login.msg_user_none", "工号不存在！"))
                return

            user_data = users[0]

            # Argon2 验证
            stored_pwd = user_data.get("password") or ""
            if not _verify_pwd(stored_pwd, pwd_input):
                QMessageBox.critical(self, I18n.t("msg.error", "失败"), I18n.t("login.msg_pwd_err", "密码错误！"))
                return

            # 密码哈希升级
            if not stored_pwd.startswith("$argon2") or _PH.check_needs_rehash(stored_pwd):
                try:
                    new_hash = _PH.hash(pwd_input)
                    user_manager.update_user(user_data["ID"], {"password": new_hash})
                    logger.info(f"用户 {user_data['name']} 的密码哈希已升级")
                except Exception as e:
                    logger.warning(f"密码哈希升级失败（不影响登录）: {e}")

            # ★ 修复：检查账号状态（兼容数字 1/0 和 中文 '在职'/'离职'）
            raw_status = user_data.get("user_status", 1)
            if raw_status is None:
                raw_status = 1

            status_str = str(raw_status).strip()
            if status_str in ("在职", "1", "True", "true"):
                is_disabled = False
            elif status_str in ("离职", "0", "False", "false", "禁用"):
                is_disabled = True
            else:
                logger.warning(f"用户 {user_data.get('name')} 的 user_status 未知值: {raw_status!r}，已默认放行。")
                is_disabled = False

            if is_disabled:
                QMessageBox.warning(self, I18n.t("msg.warning", "提示"),
                                    I18n.t("login.msg_disabled", "该账号已被禁用，请联系管理员！"))
                return

            # 写入 Redis
            state.hset("current_user", "username", user_data["name"])
            state.hset("current_user", "workno", user_data["work_number"])
            state.hset("current_user", "role", user_data["role_name"])

            logger.info(f"用户 {user_data['name']} 登录成功")
            self.accept()

        except Exception as e:
            logger.error(f"登录发生异常: {e}", exc_info=True)
            QMessageBox.critical(self, I18n.t("msg.error", "失败"),
                                 I18n.t("login.msg_db_err", "查询数据库失败，请检查网络或配置！"))

    def _on_forgot_click(self):
        QMessageBox.information(
            self,
            I18n.t("login.forgot_title", "提示"),
            I18n.t("login.forgot_msg", "请联系系统管理员重置密码"),
        )

    def _on_register_click(self):
        from ui.pages.all_pages import UserEditDialog
        dialog = UserEditDialog(self, is_register=True)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            QMessageBox.information(self, I18n.t("login.msg_reg_title", "注册成功"),
                                    I18n.t("login.msg_reg_ok", "账号注册成功，请直接登录！"))