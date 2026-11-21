from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QTreeWidget, QTreeWidgetItem,
    QStackedWidget, QLabel, QVBoxLayout, QPushButton, QGraphicsDropShadowEffect,
    QMessageBox, QDialog,QLineEdit
)
from PyQt6.QtGui import QFont, QColor, QPixmap
from PyQt6.QtCore import Qt, QTimer
import time

import database.connect_db
from config.menu import MENU_TREE, SUPER_ROLES
from ui.router import Router
from all_pages import PAGE_REGISTRY
from login_dialog import LoginDialog
from translator import I18n
from common.safe import safe_slot, logger
from common.state import bind_checkable, state
from businessclass_lx import RolePermission
from common.opc_service import OpcService
import redis
from database.connect_db import REDIS_TABLENAME1


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        try:
            #创建redis连接池
            self.pool = redis.ConnectionPool(host=database.connect_db.REDIS_HOST, password=database.connect_db.REDIS_PASSWORD, decode_responses=True)
            self.redis_conn = redis.StrictRedis(connection_pool=self.pool)
            state.conn = self.redis_conn
            # 1. 初始化 OPC 服务
            self.opc_service = OpcService()
            self.opc_service.task_finished.connect(self._on_opc_finished)

            # 2. 构建界面与路由
            self._build_ui()
            self._register_pages()
            self._bind_events()

            # 3. 全局状态定时器 (MES 状态)
            self.mes_status_timer = QTimer(self)
            self.mes_status_timer.timeout.connect(self._update_mes_status)
            self.mes_status_timer.start(1000)
            self._update_mes_status()

            # 4. 语言与初始化显示
            I18n.on_changed(self._retranslate)
            self._retranslate()
            self.router.go("monitor")
            self._update_user_btn()

        except Exception:
            logger.critical("MainWindow 初始化失败", exc_info=True)
            raise

    def _build_ui(self):
        self.setWindowTitle(I18n.t("app.title"))#设置窗口标题栏文字
        self.resize(1400, 900)#初始大小宽1400像素x900像素
        central = QWidget()#创建一个空白的窗口部件
        self.setCentralWidget(central)#设置中央窗口部件
        root = QHBoxLayout(central)#水平布局
        root.setContentsMargins(0, 0, 0, 0)#设置内容边距左上右下
        root.setSpacing(0)#设置控件之间的间距为0

        # ================= 左侧包装器（Logo + 树） =================
        left_widget = QWidget()#窗口部件
        left_widget.setFixedWidth(240)
        left_layout = QVBoxLayout(left_widget)#垂直布局
        left_layout.setContentsMargins(0, 10, 0, 0)#设置内容边距
        left_layout.setSpacing(10)#设置间距

        # 1. 顶部 Logo 图片
        self.lbl_logo = QLabel()#标签控件
        self.lbl_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)#设置对齐(对齐标志.居中对齐)
        self.lbl_logo.setFixedHeight(50)#设置固定高度
        self.lbl_logo.setStyleSheet("background: transparent;")#设置样式表{背景:透明}

        pixmap = QPixmap(r"D:\Taniland_qingxi\icon\log.png")#log绝对路径！！
        if not pixmap.isNull():#如果log不为空
            self.lbl_logo.setPixmap(pixmap.scaledToHeight(50, Qt.TransformationMode.SmoothTransformation))
            #设置像素图，按高度缩放50，转换模式，平滑转换
        else:
            self.lbl_logo.setText("LOGO")
            self.lbl_logo.setStyleSheet("font-size: 16px; font-weight: bold;")#字大小:16个像素，字体粗细:粗体
        left_layout.addWidget(self.lbl_logo)#把log添加到左侧布局

        # 2. 树菜单
        self.tree = QTreeWidget()#菜单数部件
        self.tree.setHeaderHidden(True)#设置隐藏标题
        self.tree.setIndentation(20)#设置缩进
        self.tree.setFont(QFont("Microsoft YaHei UI", 11))#设置字体雅黑11号
        left_layout.addWidget(self.tree)#把菜单添加到左侧布局
        root.addWidget(left_widget)

        # ================= 右侧主体 =================
        right = QWidget()#右侧窗口部件
        right_layout = QVBoxLayout(right)#垂直布局
        right_layout.setContentsMargins(0, 0, 0, 0)#设置内容边距
        right_layout.setSpacing(0)#设置间距

        title_bar = QWidget()#标题窗口
        title_bar.setObjectName("titleBar")#设置标题名字
        title_layout = QHBoxLayout(title_bar)#水平布局
        title_layout.setContentsMargins(0, 0, 16, 0)#内容边距右边留16给像素
        title_layout.setSpacing(10)#控件之间间隔10

        self.title_label = QLabel()#添加一个标题文字标签
        self.title_label.setObjectName("pageTitle")#设置控件名字
        self.title_label.setFixedHeight(48)#设置固定高度，和标题栏等高
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignVCenter)#文字垂直居中
        title_layout.addWidget(self.title_label)
        title_layout.addStretch(1)#往布局里面塞个弹簧
        # ================= 新增：天车参数 (只读) =================
        # 1. 设定周期 (蓝色)
        self.lbl_cycle = QLabel("设定周期(秒)：")#创建一个文字标签，显示设定周期(秒)
        self.lbl_cycle.setObjectName("title_param_label")#设置控件名字
        self.input_cycle_time = QLineEdit()#创建一个编辑框
        self.input_cycle_time.setObjectName("title_param_input_blue")  # 蓝色专属ID
        self.input_cycle_time.setFixedSize(70, 32)  # 设置控件宽70，高32
        self.input_cycle_time.setAlignment(Qt.AlignmentFlag.AlignCenter)#设置对齐，对齐标志，居中对齐
        self.input_cycle_time.setReadOnly(True)#只读

        title_layout.addWidget(self.lbl_cycle)#放入标题栏，水平布局
        title_layout.addWidget(self.input_cycle_time)#放入标题，栏水平布局
        title_layout.addSpacing(5)  # 控件添加间距为5

        # 2. 运行时间 (绿色)
        self.lbl_run = QLabel("运行时间(秒)：")#创建一个文字标签，显示运行时间(秒)
        self.lbl_run.setObjectName("title_param_label")#设置控件名字
        self.input_run_time = QLineEdit()#创建一个编辑框
        self.input_run_time.setObjectName("title_param_input_green")  # 绿色专属ID
        self.input_run_time.setFixedSize(70, 32)#设置控件高70，宽32
        self.input_run_time.setAlignment(Qt.AlignmentFlag.AlignCenter)#设置第七，对齐标志，居中对齐
        self.input_run_time.setReadOnly(True)#只读

        title_layout.addWidget(self.lbl_run)#放入标题栏，水平布局
        title_layout.addWidget(self.input_run_time)#放入标题栏，水平布局
        title_layout.addSpacing(2)#添加控件间距

        # 3. 复位按钮
        self.btn_fault_reset = QPushButton()#创建一个按钮
        self.btn_fault_reset.setObjectName("btn_fault_reset")#设置控件名字
        self.btn_fault_reset.setMinimumWidth(90)#设置最小宽度，内容多了可以撑开
        self.btn_fault_reset.setFixedHeight(32)#设置固定高度，和输入框齐平
        title_layout.addWidget(self.btn_fault_reset)#放入标题栏，水平布局

        # 4. 静音按钮
        self.btn_mute = QPushButton()#创建按钮
        self.btn_mute.setObjectName("btn_mute")#设置控件名字
        self.btn_mute.setMinimumWidth(80)#设置最小宽度
        self.btn_mute.setFixedHeight(32)#设置固定高度
        title_layout.addWidget(self.btn_mute)#放入标题栏

        # 5. PLC状态按钮 (默认红色)
        self.btn_plc_status = QPushButton("PLC：离线")  #创建一个按钮，设置默认显示PLC：离线
        self.btn_plc_status.setMinimumWidth(100)#设置最小宽度
        self.btn_plc_status.setFixedHeight(32)#设置固定高度
        # 初始默认给个红色样式，等定时器读到数据后会自动变绿
        self.btn_plc_status.setStyleSheet(
            "background-color: #ef4444; color: white; border-radius: 6px; font-weight: bold;")
        #background-color按钮背景颜色；color字体颜色：white白色；圆角；字体粗体
        title_layout.addWidget(self.btn_plc_status)#添加到标题栏

        # 6. MES状态按钮 (绿色)
        self.btn_mes_status = QPushButton()#创建一个按钮
        self.btn_mes_status.setObjectName("ghostBtn")#设置控件名字
        self.btn_mes_status.setMinimumWidth(100)#设置最小宽度
        self.btn_mes_status.setFixedHeight(32)#设置固定高度
        self.btn_mes_status.clicked.connect(lambda: self.router.go("mes_config"))#点击跳转到MES配置管理页面
        title_layout.addWidget(self.btn_mes_status)#添加到标题栏

        # 7. language按钮 (绿色)
        self.btn_lang = QPushButton()#创建一个按钮
        self.btn_lang.setObjectName("ghostBtn")#设置控件名字
        self.btn_lang.setMinimumWidth(90)#设置最小宽度
        self.btn_lang.setFixedHeight(32)#设置固定高度
        self.btn_lang.setCheckable(True)#设置为开关形式
        title_layout.addWidget(self.btn_lang)#添加到标题栏

        # 8. 登录按钮 (绿色)
        self.btn_user = QPushButton()#创建一个按钮
        self.btn_user.setObjectName("ghostBtn")#设置名字
        self.btn_user.setMinimumWidth(100)#设置最小宽度
        self.btn_user.setFixedHeight(32)#设置固定高度
        self.btn_user.clicked.connect(self._on_user_btn_clicked)#点击
        title_layout.addWidget(self.btn_user)#添加到标题栏

        shadow = QGraphicsDropShadowEffect(self.btn_lang)
        shadow.setBlurRadius(12)
        shadow.setOffset(0, 2)
        shadow.setColor(QColor(80, 100, 130, 110))
        self.btn_lang.setGraphicsEffect(shadow)

        bind_checkable(self.btn_lang, "sys_config", "language_en")


        right_layout.addWidget(title_bar)
        self.stack = QStackedWidget()
        right_layout.addWidget(self.stack, 1)
        root.addWidget(right, 1)

    def _register_pages(self):
        self.router = Router(self.stack)
        for key, factory in PAGE_REGISTRY.items():
            try:
                self.router.register(key, factory())
            except Exception:
                logger.error(f"页面 {key} 创建失败", exc_info=True)

    def _bind_events(self):
        self.tree.itemClicked.connect(self._on_tree_clicked)
        self.tree.itemExpanded.connect(self._on_tree_expanded)
        self.router.on_changed(self._on_page_changed)
        self.btn_fault_reset.clicked.connect(self._on_fault_reset)
        self.btn_mute.clicked.connect(self._on_mute)
        self.btn_lang.toggled.connect(self._on_lang_toggled)

    @safe_slot
    def _on_lang_toggled(self, checked, *args):
        I18n.set_language("en" if checked else "zh")

    @safe_slot
    def _on_tree_clicked(self, item, column):
        key = item.data(0, Qt.ItemDataRole.UserRole)
        if key:
            self.router.go(key)
        else:
            item.setExpanded(not item.isExpanded())

    @safe_slot
    def _on_tree_expanded(self, item):
        """★ 实现手风琴效果：展开一个节点时，收起其他的顶层节点"""
        # 获取当前展开的顶层父节点
        parent = item.parent()
        current_top = item if parent is None else parent

        # 遍历所有顶层节点，把不是当前展开的节点折叠起来
        for i in range(self.tree.topLevelItemCount()):
            top_item = self.tree.topLevelItem(i)
            if top_item != current_top:
                top_item.setExpanded(False)

    @safe_slot
    def _on_page_changed(self, key: str):
        page = self.router.pages.get(key)
        self.title_label.setText(I18n.t(getattr(page, "title_key", key), key))

    @safe_slot
    def _retranslate(self, lang=None):
        self.setWindowTitle(I18n.t("app.title"))
        self.btn_fault_reset.setText(I18n.t("titlebar.fault_reset", "故障复位"))
        self.btn_mute.setText(I18n.t("titlebar.mute", "静音"))
        self.btn_lang.setText(I18n.t("home.lang_btn", "中 / EN"))
        if hasattr(self, 'lbl_cycle'):
            self.lbl_cycle.setText(I18n.t("titlebar.cycle_time", "设定周期(秒)："))
        if hasattr(self, 'lbl_run'):
            self.lbl_run.setText(I18n.t("titlebar.run_time", "运行时间(秒)："))
        if hasattr(self, 'btn_plc_status'):
            self._update_plc_status()

        self._update_user_btn()

        self._build_tree()
        current_key = self.router.current_key()
        if current_key: self._on_page_changed(current_key)

        self.btn_lang.blockSignals(True)
        self.btn_lang.setChecked(I18n.language() == "en")
        self.btn_lang.blockSignals(False)

        self.btn_lang.setText(I18n.t("home.lang_btn", "中 / EN"))
        self._update_mes_status()

    def _update_user_btn(self):
        user = state.hget("current_user", "username", "")
        font = self.btn_user.font()
        if user:
            font.setUnderline(True)
            self.btn_user.setFont(font)
            self.btn_user.setText(user)
        else:
            font.setUnderline(False)
            self.btn_user.setFont(font)
            self.btn_user.setText(I18n.t("btn.login", "登录"))

    @safe_slot
    def _on_user_btn_clicked(self, *args):
        user = state.hget("current_user", "username", "")
        if not user:
            dialog = LoginDialog(self)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self._update_user_btn()
                self._build_tree()
                self._go_first_available_page()
            else:
                self._go_first_available_page()
        else:
            title = I18n.t("user.logout_title", "退出登录")
            msg = I18n.t("user.logout_msg", "当前登录用户：{user}\n是否确认退出登录？").format(user=user)
            reply = QMessageBox.question(self, title, msg,
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                state.hset("current_user", "username", "")
                state.hset("current_user", "role", "")
                state.hset("current_user", "workno", "")
                self._update_user_btn()
                self._build_tree()
                self.router.go("monitor")
                logger.info("[用户] 已退出登录")

    def _go_first_available_page(self):
        """跳到当前用户第一个有权限的页面"""
        current_user = state.hget("current_user", "username", "").strip()
        current_role = state.hget("current_user", "role", "").strip()

        # admin / 系统管理员直接跳 monitor
        if current_user.lower() == "admin" or current_role in SUPER_ROLES:
            self.router.go("monitor")
            return

        # 普通用户：查权限，按菜单顺序找第一个有权限的
        from businessclass_lx import RolePermission
        allowed = set(RolePermission().get_permissions(current_role) or [])

        for group_key, children in MENU_TREE:
            for child_key, page_key in children:
                if page_key in allowed:
                    self.router.go(page_key)
                    return

        # 一个页面权限都没有
        QMessageBox.warning(self, "提示", "该账号没有任何页面访问权限，请联系管理员。")

    def _build_tree(self):
        current_key = self.router.current_key()
        self.tree.clear()

        current_user = state.hget("current_user", "username", "").strip()
        current_role = state.hget("current_user", "role", "").strip()

        # 没登录直接返回
        if not current_user:
            return

        # 如果角色丢失，给个最低默认值
        if not current_role:
            logger.warning("【权限告警】未获取到用户角色，已降级为默认操作员！")
            current_role = "操作员"

        if current_role in SUPER_ROLES:
            allowed_pages = None
        else:
            perm_manager = RolePermission()
            allowed_pages = perm_manager.get_permissions(current_role)

        for group_key, children in MENU_TREE:
            group_name = I18n.t(group_key, group_key)
            node = QTreeWidgetItem(self.tree, [group_name])
            node.setExpanded(True)
            has_visible_child = False

            for child in children:
                child_key, page_key = child[0], child[1]
                if allowed_pages is not None and page_key not in allowed_pages:
                    continue

                item = QTreeWidgetItem(node, [I18n.t(child_key, child_key)])
                item.setData(0, Qt.ItemDataRole.UserRole, page_key)
                # item.setIcon(0, QIcon())

                if page_key == current_key:
                    self.tree.setCurrentItem(item)
                    item.setSelected(True)
                has_visible_child = True

            if not has_visible_child:
                node.setHidden(True)

    @safe_slot
    def _on_fault_reset(self, *args):
        # ★ 3秒冷却，防止连点
        if hasattr(self, '_last_reset_time') and time.time() - self._last_reset_time < 3.0:
            return
        self._last_reset_time = time.time()

        self.opc_service.write_tag("system", "reset", True, task_name="reset")
        logger.info("[主窗口] 已发送复位指令")

    @safe_slot
    def _on_mute(self, *args):
        # ★ 1秒冷却，防止连点
        if hasattr(self, '_last_mute_time') and time.time() - self._last_mute_time < 1.0:
            return
        self._last_mute_time = time.time()

        self.opc_service.write_tag("system", "mute", True, task_name="mute")
        logger.info("[主窗口] 已发送静音指令")

    @safe_slot
    def _on_opc_finished(self, task_type, success):
        """OPC 写入完成后的回调"""
        if task_type == "reset":
            self.btn_fault_reset.setEnabled(True)
            self.btn_fault_reset.setText(I18n.t("titlebar.fault_reset", "故障复位"))
            if success:
                logger.info("[主窗口] 故障复位成功！")
            else:
                # ★ 新增：失败时提示
                logger.warning("[主窗口] 复位失败，请检查 Kepware 或 PLC 状态")
                QMessageBox.warning(self, I18n.t("msg.error", "失败"),
                                    I18n.t("msg.fault_reset_fail",
                                           "故障复位指令写入失败！请检查网络或 PLC 连接。"))

        elif task_type == "mute":
            self.btn_mute.setEnabled(True)
            self.btn_mute.setText(I18n.t("titlebar.mute", "静音"))
            if success:
                logger.info("[主窗口] 静音指令发送成功！")
            else:
                # ★ 新增：失败时提示
                logger.warning("[主窗口] 静音指令写入失败，请检查 Kepware 或 PLC 状态")
                QMessageBox.warning(self, I18n.t("msg.error", "失败"),
                                    I18n.t("msg.mute_fail",
                                           "静音指令写入失败！请检查网络或 PLC 连接。"))

    @safe_slot
    def _update_mes_status(self):
        """定时刷新 MES 状态 & 天车时间数据"""
        # 1. 原有的 MES 状态刷新
        mes_status = str(state.hget("mes_status", "status", "offline")).strip().lower()
        if mes_status == "online":
            self.btn_mes_status.setText(I18n.t("mes.status_online", "MES：在线"))
            self.btn_mes_status.setStyleSheet(
                "background-color: #10b981; color: white; border-radius: 6px; font-weight: bold;")
        else:
            self.btn_mes_status.setText(I18n.t("mes.status_offline", "MES：离线"))
            self.btn_mes_status.setStyleSheet(
                "background-color: #ef4444; color: white; border-radius: 6px; font-weight: bold;")

        # 2. ★ 新增：刷新 PLC 通讯状态按钮颜色
        self._update_plc_status()

        # 3. 原有的：从 Redis 刷新天车时间
        self._update_crane_time_data()

    def _update_plc_status(self):
        """★ 专门用于从 Redis 读取 D1000 的值，并刷新 PLC 通讯状态按钮的颜色"""
        try:
            # 如果 Redis 连接断开，直接跳过
            if not state.conn:
                return
            plc_val = state.conn.hget(REDIS_TABLENAME1, "PLC1.DD1.D1000")

            if plc_val is None or str(plc_val).strip() in ("None", "init", "NULL", ""):
                self.btn_plc_status.setText(I18n.t("status.plc_off", "PLC：离线"))
                # 设置成红色背景
                self.btn_plc_status.setStyleSheet(
                    "background-color: #ef4444; color: white; border-radius: 6px; font-weight: bold;")
            else:
                # 读到正常值，说明在线
                self.btn_plc_status.setText(I18n.t("status.plc_on", "PLC：在线"))
                # 设置成绿色背景
                self.btn_plc_status.setStyleSheet(
                    "background-color: #10b981; color: white; border-radius: 6px; font-weight: bold;")

        except Exception as e:
            # 如果 Redis 报错，记录日志，防止程序崩溃
            logger.error(f"获取PLC通讯状态失败: {e}")

    def _update_crane_time_data(self):
        """从 Redis 读取天车时间和运行时间并刷新到 UI"""
        try:
            # 获取 Redis 连接
            conn = state.conn
            if not conn:
                return
            # ================= 设定周期 =================
            # 假设你的 key 叫 crane_cycle_time，如果叫别的请替换字符串
            cycle_val = self.redis_conn.hget(REDIS_TABLENAME1, "PLC1.DD1.D500")
            # 如果找不到，也可以尝试 state.hget("ui_params", "crane_cycle_time")

            if cycle_val and str(cycle_val) not in ("None", "NULL", "init", ""):
                self.input_cycle_time.setText(str(cycle_val))
            else:
                self.input_cycle_time.setText("-")  # 没数据时显示横杠

            # ================= 运行时间 =================
            run_val = self.redis_conn.hget(REDIS_TABLENAME1, "PLC1.DD1.D501")

            if run_val and str(run_val) not in ("None", "NULL", "init", ""):
                self.input_run_time.setText(str(run_val))
            else:
                self.input_run_time.setText("-")

        except Exception as e:
            logger.error(f"获取天车时间数据失败: {e}")
