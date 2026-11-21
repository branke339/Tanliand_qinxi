"""所有页面类集中在这里"""

from PyQt6.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QGridLayout, QFrame,
    QLineEdit, QPushButton, QTableWidget, QTreeWidget, QTreeWidgetItem,
    QListWidget, QComboBox, QMessageBox, QDialog, QHeaderView,
    QTableWidgetItem, QSizePolicy, QListWidgetItem, QAbstractItemView
)
from PyQt6.QtWidgets import QWidget, QLabel
from PyQt6.QtCore import (
    QAbstractAnimation,
)
from PyQt6.QtGui import (
    QPixmap, QColor, QBrush, QFont,
)

from PyQt6 import QtWidgets
from argon2 import PasswordHasher

from ui.pages.base_page import BasePage
from ui.pages.placeholder_page import PlaceholderPage
from translator import I18n
from database.connect_db import REDIS_TABLENAME1
from common.safe import safe_slot, logger, set_input_validator, require_permission, debug_thread, record_operation
from common.state import state, bind_lineedit
from PyQt6.QtCore import (Qt, QDateTime, QTime, QTimer, QThread,
                          pyqtSignal, QEasingCurve, QRunnable, QThreadPool, QObject, QPropertyAnimation, QPoint)

# UI 导入
from ui.pages.crane_status_ui import Ui_Form as CraneStatusUi
from ui.pages.conductivity_ui import Ui_Form as ConductivityUi
from ui.pages.alarm_ui import Ui_Form as AlarmUi
from ui.pages.water_ui import Ui_Form as WaterUi
from ui.pages.heater_ui import Ui_Form as HeaterUi
from ui.pages.drip_time_ui import Ui_Form as DripTimeUi
from common.opc_service import OpcService
from ui.pages.depth_ui import Ui_Form as DepthUi
from ui.pages.temp_ui import Ui_Form as TempUi
from ui.pages.opeartion_log_ui import Ui_Form as OpeartionLogUi

# 引入 PLC 字典
from plc_tags import PLC_TAGS
from config.menu import SUPER_ROLES

try:
    from businessclass_lx import Alarm_event_detail, export_xls, User, RolePermission, MesConfig, OperationLog
except Exception:
    logger.error("businessclass_lx 导入失败", exc_info=True)
    OperationLog = None

_PH = PasswordHasher(time_cost=3, memory_cost=131072, parallelism=1)


# ============================================================
# 自定义控件 & 线程类
# ============================================================
class ClickableLabel(QLabel):
    clicked = pyqtSignal()
    doubleClicked = pyqtSignal()  # ★ 新增双击信号

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    # ★ 新增：双击事件
    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.doubleClicked.emit()
        super().mouseDoubleClickEvent(event)


class CarPositionWidget(QWidget):
    MOVE_DURATION = 2500   # 平移时长
    LIFT_DURATION = 2500    # 升降时长

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(140)
        self.current_slot = int(state.conn.hget(REDIS_TABLENAME1, "PLC1.DD1.D13710"))
        self.num_slots = 7

        self._last_action = -1
        self.current_y_state = -1   # -1未知, 1上面, 0下面
        self.base_y = 20
        self.current_status = 0     # 0手动, 1半自动, 2自动

        self.car_label = QLabel(self)
        self.car_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.car_label.setFixedSize(80, 80)
        self._update_car_icon(0)

        self.anim_car = QPropertyAnimation(self.car_label, b"pos")
        self.anim_car.setEasingCurve(QEasingCurve.Type.OutQuad)

        # 初始归位（避免第一帧出现在 (0,0)）
        self.car_label.move(self._slot_target_x(self.current_slot), self.base_y)

    # ---------- 坐标计算（唯一真源） ----------
    def get_slot_center_x(self, slot_index):
        slot_width = self.width() / self.num_slots
        return int((slot_index - 1) * slot_width + slot_width / 2)

    def _slot_target_x(self, slot_index):
        return self.get_slot_center_x(slot_index) - self.car_label.width() // 2

    def _target_y(self):
        if self.current_y_state == 1:
            return self.base_y - 23
        if self.current_y_state == 0:
            return self.base_y + 35
        return self.base_y

    # ---------- 统一动画入口 ----------
    def _apply_animation(self, duration):
        target = QPoint(self._slot_target_x(self.current_slot), self._target_y())
        if self.car_label.pos() == target and self.anim_car.state() != QAbstractAnimation.State.Running:
            return
        self.anim_car.stop()
        self.anim_car.setDuration(duration)
        self.anim_car.setStartValue(self.car_label.pos())
        self.anim_car.setEndValue(target)
        self.anim_car.start()

    # ---------- 对外接口 ----------
    def set_car_position(self, slot_index):
        if not (1 <= slot_index <= self.num_slots):
            return
        # 只有“状态一致 + 实际位置已到位”才跳过；否则强制纠正（关键修复）
        if (self.current_slot == slot_index
                and self.car_label.x() == self._slot_target_x(slot_index)
                and self.anim_car.state() != QAbstractAnimation.State.Running):
            return
        self.current_slot = slot_index
        self._apply_animation(self.MOVE_DURATION)

    def set_car_action(self, action_code):
        if self._last_action == action_code:
            return
        self._last_action = action_code

        if action_code == 1:
            self.current_y_state = 1
        elif action_code == 2:
            self.current_y_state = 0
        # 3/4 平移时保留原 y_state

        self._update_car_icon(action_code)

        duration = self.LIFT_DURATION if action_code in (1, 2) else self.MOVE_DURATION
        self._apply_animation(duration)

    def set_car_status(self, status_code):
        if self.current_status != status_code:
            self.current_status = status_code
            self._update_car_icon(self._last_action if self._last_action != -1 else 0)

    # ---------- 尺寸变化 ----------
    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.car_label.width() == 0:
            return
        target = QPoint(self._slot_target_x(self.current_slot), self._target_y())
        if self.anim_car.state() == QAbstractAnimation.State.Running:
            # 动画在跑：只更新终点，别硬 move（否则下一帧就被动画覆盖）
            self.anim_car.setEndValue(target)
            return
        self.car_label.move(target)

    # ---------- 绘制 ----------
    def paintEvent(self, event):
        """画底部的 7 个槽位虚框"""
        from PyQt6.QtGui import QPainter, QPen, QBrush, QColor
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        slot_width = self.width() / self.num_slots

        for i in range(self.num_slots):
            # ★ 使用四舍五入，消除累积误差
            rect_x = round(i * slot_width) + 2
            rect_w = round((i + 1) * slot_width) - rect_x - 4
            rect_y = 5
            rect_h = 130

            painter.setPen(QPen(QColor("#e2e8f0"), 2, Qt.PenStyle.DashLine))
            painter.setBrush(QBrush(QColor("#f8fafc")))
            painter.drawRoundedRect(rect_x, rect_y, rect_w, rect_h, 8, 8)
        painter.end()

    def _update_car_icon(self, action_code):
        """核心：颜色由运行状态决定，动作由箭头表示"""
        from PyQt6.QtGui import QPainter, QColor, QBrush, QPen, QFont, QLinearGradient, QPolygonF
        from PyQt6.QtCore import QPointF, QRectF
        oy = -6
        pixmap = QPixmap(80, 80)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # painter.scale(0.75, 0.75)

        # 1. 决定颜色（只看运行状态）
        if self.current_status == 2:  # 自动
            theme_color = QColor("#22c55e")
        elif self.current_status == 1:  # 半自动
            theme_color = QColor("#3b82f6")
        else:  # 手动
            theme_color = QColor("#eab308")

        # 2. 绘制高级半透明底框 (尺寸适配 80x80)
        bg_rect = QRectF(5, 5, 70, 70)
        grad = QLinearGradient(bg_rect.topLeft(), bg_rect.bottomLeft())
        grad.setColorAt(0, QColor(255, 255, 255, 230))
        grad.setColorAt(1, QColor(241, 245, 249, 200))
        painter.setBrush(QBrush(grad))
        painter.setPen(QPen(QColor("#e2e8f0"), 2.0))
        painter.drawRoundedRect(bg_rect, 10, 10)

        # 3. 绘制桥式起重机 (按 80x80 画布重新排版)
        pen = QPen(theme_color)
        pen.setWidth(4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)

        # 横梁 (起点18，终点62，中心=40)
        painter.drawLine(18, 25 + oy, 62, 25 + oy)

        # 左支柱 (x=24)
        painter.drawLine(24, 25 + oy, 24, 55 + oy)

        # 右支柱 (x=56，和左边对称)
        painter.drawLine(56, 25 + oy, 56, 55 + oy)

        # 画小车（确保是实心的）
        painter.setBrush(QBrush(theme_color))  # 1. 设置内部填充为实心主题色
        painter.setPen(Qt.PenStyle.NoPen)  # 2. 取消边框线条
        painter.drawRect(30, 23 + oy, 20, 10)

        # 缆绳 (x=40，绝对中心)
        pen.setWidth(3)
        painter.setPen(pen)
        painter.drawLine(40, 33 + oy, 40, 45 + oy)

        # 吊物方块 (x=35，宽10，中心=40)
        painter.setBrush(QBrush(theme_color))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRect(35, 45 + oy, 10, 10)

        # ================= 替换到这里结束 =================

        # 下面是 A 字，保持原来的
        painter.setPen(QPen(theme_color))
        font = QFont("Microsoft YaHei UI", 10, QFont.Weight.Bold)
        painter.setFont(font)
        painter.drawText(0, 57 + oy, 80, 20, Qt.AlignmentFlag.AlignCenter, "A")

        # 4. 动作指示箭头
        painter.setBrush(QBrush(theme_color))
        painter.setPen(Qt.PenStyle.NoPen)
        if action_code == 1:  # 上
            painter.drawPolygon(QPolygonF([QPointF(35, 8), QPointF(45, 8), QPointF(40, 2)]))
        elif action_code == 2:  # 下
            painter.drawPolygon(QPolygonF([QPointF(35, 70), QPointF(45, 70), QPointF(40, 75)]))
        elif action_code == 3:  # 右
            painter.drawPolygon(QPolygonF([QPointF(66, 30), QPointF(66, 40), QPointF(72, 35)]))
        elif action_code == 4:  # 左
            painter.drawPolygon(QPolygonF([QPointF(14, 30), QPointF(14, 40), QPointF(8, 35)]))

        # 5. 标注 A 车
        # painter.setPen(QPen(theme_color))
        # font = QFont("Microsoft YaHei UI", 10, QFont.Weight.Bold)
        # painter.setFont(font)
        # painter.drawText(0, 55+oy, 80, 20+oy, Qt.AlignmentFlag.AlignCenter, "A")

        painter.end()
        self.car_label.setPixmap(pixmap)


class AlarmWorkerSignals(QObject):
    finished = pyqtSignal(object)

class AlarmQueryWorker(QRunnable):
    def __init__(self, model, hours=24):
        super().__init__()
        self.model = model
        self.hours = hours
        self.signals = AlarmWorkerSignals()

    @debug_thread
    def run(self):
        try:
            if self.model:
                data = self.model.get_recent_alarms(hours=self.hours)
                self.signals.finished.emit(data)
            else:
                self.signals.finished.emit(None)
        except Exception as e:
            logger.error(f"报警后台查询线程发生异常: {e}")
            self.signals.finished.emit(None)


# ============================================================
# 页面 1：天车状态
# ============================================================
class CraneStatusPage(BasePage):
    title_key = "page.crane_status"
    def setup_ui(self):
        self.ui = CraneStatusUi()
        self.ui.setupUi(self)
        self._rebuild_layout()
        self._bind_state()
        I18n.on_changed(self._refresh)
        self._refresh()

    def _rebuild_layout(self):
        u = self.ui
        widgets = [
            u.label_car_a, u.label_manual, u.label_semi_auto, u.label_auto, u.label_auto_run,
            u.label_step, u.input_step, u.label_pos_now, u.input_pos_now, u.label_pos_next, u.input_pos_next,
            u.label_act_now, u.input_act_now, u.label_act_next, u.input_act_next, u.label_status, u.input_status,
            u.label_car_status, u.indicator1, u.indicator2, u.indicator3, u.indicator4,
            u.label_cycle_time, u.input_cycle_time, u.label_sec1,
            u.label_run_time, u.input_run_time, u.label_sec2,
            u.label_wait_time, u.input_wait_time, u.label_sec3,
            u.btn_cycle_reset, u.btn_auto_allow, u.btn_modify, u.btn_manual_btn, u.btn_auto_start,
        ]
        for w in widgets:
            w.setParent(None)
            w.hide()

        old = self.layout()
        if old is not None:
            QWidget().setLayout(old)
            old.deleteLater()

        main = QVBoxLayout(self)
        main.setContentsMargins(20, 20, 20, 20)
        main.setSpacing(16)

        def make_panel(layout):
            frame = QFrame()
            frame.setObjectName("panel_frame")
            layout.setContentsMargins(15, 15, 15, 15)
            frame.setLayout(layout)
            frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            return frame

        row_a = QHBoxLayout()
        row_a.setSpacing(16)
        for w in (u.label_car_a, u.label_manual, u.label_semi_auto, u.label_auto, u.label_auto_run):
            w.setMinimumSize(100, 40)
            row_a.addWidget(w)
        row_a.addStretch(1)
        main.addWidget(make_panel(row_a))

        row_bc = QHBoxLayout()
        row_bc.setSpacing(20)
        for lbl, inp in [(u.label_step, u.input_step), (u.label_pos_now, u.input_pos_now),
                         (u.label_pos_next, u.input_pos_next), (u.label_act_now, u.input_act_now),
                         (u.label_act_next, u.input_act_next), (u.label_status, u.input_status)]:
            blk = QVBoxLayout()
            blk.setSpacing(6)
            lbl.setMinimumSize(100, 40)
            inp.setMinimumSize(110, 45)
            blk.addWidget(lbl)
            blk.addWidget(inp)
            row_bc.addLayout(blk)
        row_bc.addStretch(1)

        col_c = QVBoxLayout()
        col_c.addWidget(u.label_car_status)
        ind_row = QHBoxLayout()
        for ind in (u.indicator1, u.indicator2, u.indicator3, u.indicator4):
            ind.setFixedSize(50, 50)
            ind_row.addWidget(ind)
        col_c.addLayout(ind_row)
        col_c.addStretch(1)
        row_bc.addLayout(col_c)
        main.addWidget(make_panel(row_bc))

        row_de = QHBoxLayout()
        grid_d = QGridLayout()
        grid_d.addWidget(u.label_cycle_time, 0, 0)
        grid_d.addWidget(u.input_cycle_time, 0, 1)
        grid_d.addWidget(u.label_sec1, 0, 2)
        grid_d.addWidget(u.label_run_time, 1, 0)
        grid_d.addWidget(u.input_run_time, 1, 1)
        grid_d.addWidget(u.label_sec2, 1, 2)
        grid_d.addWidget(u.label_wait_time, 2, 0)
        grid_d.addWidget(u.input_wait_time, 2, 1)
        grid_d.addWidget(u.label_sec3, 2, 2)
        for inp in (u.input_cycle_time, u.input_run_time, u.input_wait_time):
            inp.setFixedHeight(36)
            inp.setMinimumWidth(150)
            inp.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        row_de.addLayout(grid_d)
        row_de.addStretch(1)

        col_e = QVBoxLayout()
        col_e.setSpacing(12)
        for btn in (u.btn_cycle_reset, u.btn_auto_allow, u.btn_modify, u.btn_manual_btn, u.btn_auto_start):
            btn.setMinimumSize(140, 45)
            col_e.addWidget(btn)
        col_e.addStretch(1)
        row_de.addLayout(col_e)
        main.addWidget(make_panel(row_de))
        main.addStretch(1)
        for w in widgets:
            w.show()

    def _bind_state(self):
        u = self.ui
        u.input_cycle_time.setReadOnly(False)
        bind_lineedit(u.input_cycle_time, "ui_params", "crane_cycle_time")
        set_input_validator(u.input_cycle_time, "int", 0, 9999)
        u.input_run_time.setReadOnly(True)
        u.input_wait_time.setReadOnly(False)
        bind_lineedit(u.input_wait_time, "ui_params", "crane_wait_time")
        set_input_validator(u.input_wait_time, "int", 0, 9999)

    @safe_slot
    def _refresh(self, lang=None):
        u = self.ui
        u.label_car_a.setText(I18n.t("crane.car_a", "A车"))
        u.label_manual.setText(I18n.t("crane.manual", "手动"))
        u.label_semi_auto.setText(I18n.t("crane.semi_auto", "半自动"))
        u.label_auto.setText(I18n.t("crane.auto", "自动"))
        u.label_auto_run.setText(I18n.t("crane.auto_run", "自动运行"))
        u.label_step.setText(I18n.t("crane.step", "运行步数"))
        u.label_pos_now.setText(I18n.t("crane.pos_now", "目前位置"))
        u.label_pos_next.setText(I18n.t("crane.pos_next", "下个位置"))
        u.label_act_now.setText(I18n.t("crane.act_now", "目前动作"))
        u.label_act_next.setText(I18n.t("crane.act_next", "下个动作"))
        u.label_status.setText(I18n.t("crane.status", "目前状态"))
        u.label_car_status.setText(I18n.t("crane.car_status", "天车状态"))
        u.label_cycle_time.setText(I18n.t("crane.cycle_time", "周期时间设定"))
        u.label_run_time.setText(I18n.t("crane.run_time", "运行时间"))
        u.label_wait_time.setText(I18n.t("crane.wait_time", "确认上料等待时间"))
        u.label_sec1.setText(I18n.t("crane.sec", "秒"))
        u.label_sec2.setText(I18n.t("crane.sec", "秒"))
        u.label_sec3.setText(I18n.t("crane.sec", "秒"))
        u.btn_cycle_reset.setText(I18n.t("crane.btn_cycle_reset", "周期复位"))
        u.btn_auto_allow.setText(I18n.t("crane.btn_auto_allow", "自动允许"))
        u.btn_modify.setText(I18n.t("crane.btn_modify", "修止设置"))
        u.btn_manual_btn.setText(I18n.t("crane.btn_manual_btn", "手动按钮"))
        u.btn_auto_start.setText(I18n.t("crane.btn_auto_start", "自动开始"))


# ============================================================
# 页面 2：电导率/PH
# ============================================================
class ConductivityPage(BasePage):
    title_key = "page.conductivity/PH"

    def setup_ui(self):
        self.btn_save_slot2 = None
        self.btn_save_slot4 = None
        self.ui = ConductivityUi()
        self.ui.setupUi(self)
        self._rebuild_layout()
        I18n.on_changed(self._refresh)
        self._refresh()

        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self._update_actual_values)

    def _rebuild_layout(self):
        u = self.ui
        widgets = [
            u.label_slot2_title, u.label_slot2_unit_title, u.label_slot2_upper, u.label_slot2_unit_upper,
            u.input_slot2_upper, u.label_slot2_actual, u.label_slot2_unit_actual, u.input_slot2_actual,
            u.label_slot2_lower, u.label_slot2_unit_lower, u.input_slot2_lower,
            u.label_slot4_title, u.label_slot4_unit_title, u.label_slot4_upper, u.label_slot4_unit_upper,
            u.input_slot4_upper, u.label_slot4_actual, u.label_slot4_unit_actual, u.input_slot4_actual,
            u.label_slot4_lower, u.label_slot4_unit_lower, u.input_slot4_lower,
        ]
        for w in widgets:
            w.setParent(None)
            # ★ 核心修复：去掉了 w.hide()，防止控件被永久隐藏

        old = self.layout()
        if old is not None:
            QWidget().setLayout(old)
            old.deleteLater()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(30, 20, 30, 30)
        outer.setSpacing(20)

        main = QHBoxLayout()
        main.setSpacing(20)

        left_card = self._make_card("slot2", "2#槽电导率", "μS/cm")
        right_card = self._make_card("slot4", "4#槽PH", "PH")

        main.addWidget(left_card, 1)
        main.addWidget(right_card, 1)
        outer.addLayout(main)
        outer.addStretch(1)

        bottom_layout = QHBoxLayout()
        bottom_layout.addStretch(1)
        self.btn_back = self.make_back_button(
            target="monitor",
            text=I18n.t("btn.back", "< 返回生产记录"),
        )
        bottom_layout.addWidget(self.btn_back)

        # ★ 核心修复：原来写的是 main.addLayout，改为 outer.addLayout
        outer.addLayout(bottom_layout)

        # ★ 核心修复：恢复显示
        for w in widgets:
            w.show()

    def _make_card(self, prefix, title_text, unit_text):
        u = self.ui
        frame = QFrame()
        frame.setObjectName("card_frame")
        col_box = QVBoxLayout(frame)
        col_box.setContentsMargins(0, 0, 0, 15)
        col_box.setSpacing(15)

        header_frame = QFrame()
        header_frame.setObjectName("card_header")
        header_box = QHBoxLayout(header_frame)
        header_box.setContentsMargins(15, 10, 15, 10)

        title_lbl = getattr(u, f"label_{prefix}_title")
        title_lbl.setText(title_text)
        title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_lbl.setObjectName("card_title")

        unit_lbl = getattr(u, f"label_{prefix}_unit_title")
        unit_lbl.setText(unit_text)
        unit_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        unit_lbl.setObjectName("card_unit_title")

        header_box.addWidget(title_lbl, 1)
        header_box.addWidget(unit_lbl, 0)
        col_box.addWidget(header_frame)

        inner_layout = QVBoxLayout()
        inner_layout.setContentsMargins(15, 5, 15, 0)
        inner_layout.setSpacing(12)
        col_box.addLayout(inner_layout)

        row_labels = {"upper": "上限值", "actual": "实际值", "lower": "下限值"}

        for rk in ("upper", "actual", "lower"):
            row_layout = QHBoxLayout()
            row_layout.setSpacing(8)

            lbl = getattr(u, f"label_{prefix}_{rk}")
            lbl.setText(row_labels[rk])
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setObjectName("card_row_label")

            unit2 = getattr(u, f"label_{prefix}_unit_{rk}")
            unit2.setText(unit_text)
            unit2.setAlignment(Qt.AlignmentFlag.AlignCenter)
            unit2.setObjectName("card_row_unit")

            inp = getattr(u, f"input_{prefix}_{rk}")
            inp.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            if rk == "actual":
                inp.setReadOnly(True)
                inp.setObjectName("card_input_actual")
            else:
                inp.setObjectName("card_input")

            row_layout.addWidget(lbl)
            row_layout.addWidget(unit2)
            row_layout.addWidget(inp)
            inner_layout.addLayout(row_layout)

        inner_layout.addSpacing(5)

        btn_save = QPushButton(I18n.t("btn.save_changes", "确定修改"))
        btn_save.setObjectName("primaryBtn")
        btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_save.clicked.connect(lambda: self.on_save_modify(prefix))
        setattr(self, f"btn_save_{prefix}", btn_save)
        inner_layout.addWidget(btn_save)
        inner_layout.addStretch(1)
        return frame


    @safe_slot
    def _update_actual_values(self):
        from common.state import state
        if not state.conn:
            return

        def get_val(alias_key):
            tag_info = PLC_TAGS.get("monitor", {}).get(alias_key)
            if not tag_info:
                return ""
            v = state.conn.hget(REDIS_TABLENAME1, tag_info["redis"])
            if v is None or v in ("None", "NULL", "init", ""):
                return ""
            try:
                return f"{float(v):.2f}"
            except:
                return ""

        self.ui.input_slot2_actual.setText(get_val("cond_2_actual"))
        self.ui.input_slot4_actual.setText(get_val("ph_4_actual"))

    def _get_cond_log_detail(self, prefix):
        if prefix == "slot2":
            new_upper = self.ui.input_slot2_upper.text()
            new_lower = self.ui.input_slot2_lower.text()
            old_upper = state.hget(REDIS_TABLENAME1, PLC_TAGS["monitor"]["cond_2_upper"]["redis"], "")
            old_lower = state.hget(REDIS_TABLENAME1, PLC_TAGS["monitor"]["cond_2_lower"]["redis"], "")
            return (f"上限:{old_upper}, 下限:{old_lower}", f"上限:{new_upper}, 下限:{new_lower}")
        else:
            new_upper = self.ui.input_slot4_upper.text()
            new_lower = self.ui.input_slot4_lower.text()
            old_upper = state.hget(REDIS_TABLENAME1, PLC_TAGS["monitor"]["ph_4_upper"]["redis"], "")
            old_lower = state.hget(REDIS_TABLENAME1, PLC_TAGS["monitor"]["ph_4_lower"]["redis"], "")
            return (f"上限:{old_upper}, 下限:{old_lower}", f"上限:{new_upper}, 下限:{new_lower}")

    @safe_slot
    @require_permission("conductivity.edit", "修改电导率参数")
    @record_operation("修改电导率参数", detail_builder=_get_cond_log_detail)
    def on_save_modify(self, prefix):
        if prefix == "slot2":
            upper_val = self.ui.input_slot2_upper.text().strip()
            lower_val = self.ui.input_slot2_lower.text().strip()
            target_name = "2#槽电导率"
            plc_upper_key = "cond_2_upper"
            plc_lower_key = "cond_2_lower"
        else:
            upper_val = self.ui.input_slot4_upper.text().strip()
            lower_val = self.ui.input_slot4_lower.text().strip()
            target_name = "4#槽PH"
            plc_upper_key = "ph_4_upper"
            plc_lower_key = "ph_4_lower"

        if not upper_val or not lower_val:
            QMessageBox.warning(self, I18n.t("msg.warning", "提示"),
                                I18n.t("msg.input_empty_upper_lower", "上限值和下限值不能为空！"))
            return False

        reply = QMessageBox.question(self, I18n.t("msg.confirm_modify", "确认修改"),
                                     I18n.t("msg.confirm_cond_modify",
                                            "确定要将【{name}】的上限设为 {upper}，下限设为 {lower} 并下发到 PLC 吗？"
                                            ).format(name=target_name, upper=upper_val, lower=lower_val),
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.No:
            return False

        try:
            OpcService().write_tags(
                "monitor",
                [(plc_upper_key, float(upper_val)), (plc_lower_key, float(lower_val))],
                task_name="cond_edit"
            )
            QMessageBox.information(self, I18n.t("msg.cmd_submitted", "指令已提交"),
                                    I18n.t("msg.cmd_cond_submitted", "【{name}】修改指令已下发至后台。").format(name=target_name))
            logger.info(f"用户修改了 {target_name}: 上限={upper_val}, 下限={lower_val}")
            return True
        except Exception as e:
            logger.error(f"下发 PLC 失败: {e}")
            QMessageBox.critical(self, I18n.t("msg.error", "失败"),
                                 I18n.t("msg.plc_write_fail", "下发 PLC 触发异常，请检查 OPC 连接！"))
            return False

    @safe_slot
    def _refresh(self, lang=None):
        u = self.ui
        u.label_slot2_title.setText(I18n.t("cond.slot2_title", "2#槽电导率"))
        u.label_slot4_title.setText(I18n.t("cond.slot4_title", "4#槽PH"))
        u.label_slot2_upper.setText(I18n.t("cond.upper", "上限值"))
        u.label_slot2_actual.setText(I18n.t("cond.actual", "实际值"))
        u.label_slot2_lower.setText(I18n.t("cond.lower", "下限值"))
        u.label_slot4_upper.setText(I18n.t("cond.upper", "上限值"))
        u.label_slot4_actual.setText(I18n.t("cond.actual", "实际值"))
        u.label_slot4_lower.setText(I18n.t("cond.lower", "下限值"))

        if hasattr(self, 'btn_back'):
            self.btn_back.setText(I18n.t("btn.back", "< 返回生产记录"))
        if hasattr(self, 'btn_save_slot2'):
            self.btn_save_slot2.setText(I18n.t("btn.save_changes", "确定修改"))
        if hasattr(self, 'btn_save_slot4'):
            self.btn_save_slot4.setText(I18n.t("btn.save_changes", "确定修改"))

    def on_leave(self):
        if hasattr(self, 'refresh_timer') and self.refresh_timer.isActive():
            self.refresh_timer.stop()

    def on_enter(self):
        if hasattr(self, 'refresh_timer') and not self.refresh_timer.isActive():
            self.refresh_timer.start(1000)

        self.apply_button_permissions({
            self.btn_save_slot2: "conductivity.edit",
            self.btn_save_slot4: "conductivity.edit",
        })


# ============================================================
# 页面 3：补水
# ============================================================
class WaterPage(BasePage):
    title_key = "page.water"
    SLOTS = ("2", "4", "5", "7")
    ROWS = ("upper", "actual", "lower")

    def setup_ui(self):
        # 提前声明，防止 IDE 报黄线
        self.btn_save_slot2 = None
        self.btn_save_slot4 = None
        self.btn_save_slot5 = None
        self.btn_save_slot7 = None

        self.ui = WaterUi()
        self.ui.setupUi(self)
        self._build_layout()
        self._bind_events()
        I18n.on_changed(self._refresh)
        self._refresh()

        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self._update_realtime_data)

    def _build_layout(self):
        u = self.ui
        ghost_names = ["label_unit_title", "label_row_upper", "label_row_actual", "label_row_lower",
                       "label_col_slot2", "label_col_slot4", "label_col_slot5", "label_col_slot7"]
        for name in ghost_names:
            w = getattr(u, name, None)
            if w:
                w.hide()
                w.deleteLater()

        old = self.layout()
        if old is not None:
            QWidget().setLayout(old)
            old.deleteLater()

        main = QVBoxLayout(self)
        main.setContentsMargins(30, 20, 30, 30)
        main.setSpacing(20)

        grid_layout = QGridLayout()
        grid_layout.setSpacing(20)

        for i, slot in enumerate(self.SLOTS):
            card = self._make_card(slot)
            if card:
                row = i // 2
                col = i % 2
                grid_layout.addWidget(card, row, col)

        main.addLayout(grid_layout)
        main.addStretch(1)

        bottom_layout = QHBoxLayout()
        bottom_layout.addStretch(1)
        self.btn_back = self.make_back_button(
            target="monitor",
            text=I18n.t("btn.back", "< 返回生产记录"),
        )
        bottom_layout.addWidget(self.btn_back)
        main.addLayout(bottom_layout)

    def _make_card(self, slot):
        u = self.ui
        title_lbl = getattr(u, f"label_card_slot{slot}_title", None)
        if not title_lbl:
            return None  # 如果没有标题，就不生成这张卡片，直接跳过

        frame = QFrame()
        frame.setObjectName("card_frame")
        col_box = QVBoxLayout(frame)
        col_box.setContentsMargins(0, 0, 0, 15)
        col_box.setSpacing(15)

        header_frame = QFrame()
        header_frame.setObjectName("card_header")
        header_box = QHBoxLayout(header_frame)
        header_box.setContentsMargins(15, 10, 15, 10)

        title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_lbl.setObjectName("card_title")

        unit_lbl = QLabel("L/min")
        unit_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        unit_lbl.setObjectName("card_unit_title")

        header_box.addWidget(title_lbl, 1)
        header_box.addWidget(unit_lbl, 0)
        col_box.addWidget(header_frame)

        inner_layout = QVBoxLayout()
        inner_layout.setContentsMargins(15, 5, 15, 0)
        inner_layout.setSpacing(12)
        col_box.addLayout(inner_layout)

        btn_m = getattr(u, f"btn_card_slot{slot}_manual", None)
        btn_c = getattr(u, f"btn_card_slot{slot}_close", None)
        if btn_m:
            btn_m.setCheckable(False)
            inner_layout.addWidget(btn_m)
        if btn_c:
            btn_c.setCheckable(False)
            inner_layout.addWidget(btn_c)

        row_labels = {"upper": I18n.t("cond.upper", "上限值"),
                      "actual": I18n.t("cond.actual", "实际值"),
                      "lower": I18n.t("cond.lower", "下限值")}

        if not hasattr(self, "_row_labels_dict"):
            self._row_labels_dict = {}

        for rk in self.ROWS:
            inp = getattr(u, f"input_slot{slot}_{rk}", None)
            if not inp:
                continue# 如果没有输入框，跳过

            row_layout = QHBoxLayout()
            row_layout.setSpacing(8)

            lbl = QLabel(row_labels[rk])
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setObjectName("card_row_label")
            self._row_labels_dict[f"{slot}_{rk}"] = lbl

            unit2 = QLabel("L/min")
            unit2.setAlignment(Qt.AlignmentFlag.AlignCenter)
            unit2.setObjectName("card_row_unit")

            inp.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            if rk == "actual":
                inp.setReadOnly(True)
                inp.setObjectName("card_input_actual")
            else:
                inp.setObjectName("card_input")

            row_layout.addWidget(lbl)
            row_layout.addWidget(unit2)
            row_layout.addWidget(inp)
            inner_layout.addLayout(row_layout)

        inner_layout.addSpacing(5)

        btn_save = QPushButton(I18n.t("btn.save_changes", "确定修改"))
        btn_save.setObjectName("primaryBtn")
        btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_save.clicked.connect(lambda checked, s=slot: self.on_save_modify(s))
        setattr(self, f"btn_save_slot{slot}", btn_save)
        inner_layout.addWidget(btn_save)

        inner_layout.addStretch(1)
        return frame

    def _bind_events(self):
        for slot in self.SLOTS:
            m = getattr(self.ui, f"btn_card_slot{slot}_manual", None)
            c = getattr(self.ui, f"btn_card_slot{slot}_close", None)
            if m: m.clicked.connect(lambda checked, s=slot: self.on_manual_clicked(s))
            if c: c.clicked.connect(lambda checked, s=slot: self.on_close_clicked(s))

            up_inp = getattr(self.ui, f"input_slot{slot}_upper", None)
            lo_inp = getattr(self.ui, f"input_slot{slot}_lower", None)
            if up_inp: set_input_validator(up_inp, "float", 0.0, 99.0, 1)
            if lo_inp: set_input_validator(lo_inp, "float", 0.0, 99.0, 1)

    @safe_slot
    def _update_realtime_data(self):
        from common.state import state
        if not state.conn:
            return

        def get_float(tag_cat, addr):
            tag_info = PLC_TAGS.get(tag_cat, {}).get(addr)
            if not tag_info:
                return None
            v = state.conn.hget(REDIS_TABLENAME1, tag_info["redis"])
            if v is None or v in ("None", "NULL", "init", ""):
                return None
            try:
                return float(v)
            except:
                return None

        manual_map = {"2": "slot2_manual", "4": "slot4_manual", "5": "slot5_manual", "7": "slot7_manual"}
        close_map = {"2": "slot2_close", "4": "slot4_close", "5": "slot5_close", "7": "slot7_close"}
        flow_map = {"2": "flow_2_actual", "4": "flow_4_actual", "5": "flow_5_actual", "7": "flow_7_actual"}

        for slot in self.SLOTS:
            actual_val = get_float("monitor", flow_map[slot])
            actual_str = f"{actual_val:.2f}" if actual_val is not None else ""

            actual_widget = getattr(self.ui, f"input_slot{slot}_actual", None)
            if actual_widget:
                actual_widget.setText(actual_str)

            val_m = get_float("water", manual_map[slot])
            btn_m = getattr(self.ui, f"btn_card_slot{slot}_manual", None)
            if btn_m and val_m is not None:
                if val_m == 1:
                    btn_m.setText(I18n.t("water.btn_auto", "自动"))
                    btn_m.setStyleSheet(
                        "background-color: #3b82f6; color: white; border-radius: 4px; font-weight: bold; border: none;")
                else:
                    btn_m.setText(I18n.t("water.btn_manual", "手动"))
                    btn_m.setStyleSheet("")

            val_c = get_float("water", close_map[slot])
            btn_c = getattr(self.ui, f"btn_card_slot{slot}_close", None)
            if btn_c and val_c is not None:
                if val_c == 1:
                    btn_c.setText(I18n.t("water.btn_open", "开启"))
                    btn_c.setStyleSheet(
                        "background-color: #22c55e; color: white; border-radius: 4px; font-weight: bold; border: none;")
                else:
                    btn_c.setText(I18n.t("water.btn_close", "关闭"))
                    btn_c.setStyleSheet("")

    def _get_manual_log_detail(self, slot):
        manual_map = {"2": "slot2_manual", "4": "slot4_manual", "5": "slot5_manual", "7": "slot7_manual"}
        tag_info = PLC_TAGS.get("water", {}).get(manual_map[slot])
        current_val = 0
        if state.conn and tag_info:
            val = state.conn.hget(REDIS_TABLENAME1, tag_info["redis"])
            if val and val not in ("None", "NULL"):
                current_val = int(float(val))
        old_txt = "自动" if current_val == 1 else "手动"
        new_txt = "手动" if current_val == 1 else "自动"
        return (old_txt, new_txt)

    @safe_slot
    @require_permission("water.control", "控制补水手动/自动")
    @record_operation("切换补水手动/自动", detail_builder=_get_manual_log_detail)
    def on_manual_clicked(self, slot):
        manual_map = {"2": "slot2_manual", "4": "slot4_manual", "5": "slot5_manual", "7": "slot7_manual"}
        addr = manual_map[slot]
        tag_info = PLC_TAGS.get("water", {}).get(addr)
        if not tag_info:
            return False
        val = state.conn.hget(REDIS_TABLENAME1, tag_info["redis"]) if state.conn else None
        current_val = int(float(val)) if val and val not in ("None", "NULL") else 0
        new_val = 0 if current_val == 1 else 1
        try:
            OpcService().write_tags("water", [(addr, new_val)], task_name="water_manual")
            return True
        except Exception as e:
            QMessageBox.critical(self, I18n.t("msg.error", "失败"),
                                 I18n.t("msg.plc_send_fail", "下发失败: {err}").format(err=e))
            return False

    def _get_close_log_detail(self, slot):
        close_map = {"2": "slot2_close", "4": "slot4_close", "5": "slot5_close", "7": "slot7_close"}
        tag_info = PLC_TAGS.get("water", {}).get(close_map[slot])
        current_val = 0
        if state.conn and tag_info:
            val = state.conn.hget(REDIS_TABLENAME1, tag_info["redis"])
            if val and val not in ("None", "NULL"):
                current_val = int(float(val))
        old_txt = "开启" if current_val == 1 else "关闭"
        new_txt = "关闭" if current_val == 1 else "开启"
        return (old_txt, new_txt)

    @safe_slot
    @require_permission("water.control", "控制补水开启/关闭")
    @record_operation("切换补水开启/关闭", detail_builder=_get_close_log_detail)
    def on_close_clicked(self, slot):
        close_map = {"2": "slot2_close", "4": "slot4_close", "5": "slot5_close", "7": "slot7_close"}
        addr = close_map[slot]
        tag_info = PLC_TAGS.get("water", {}).get(addr)
        if not tag_info:
            return False
        val = state.conn.hget(REDIS_TABLENAME1, tag_info["redis"]) if state.conn else None
        current_val = int(float(val)) if val and val not in ("None", "NULL") else 0
        new_val = 0 if current_val == 1 else 1
        try:
            OpcService().write_tags("water", [(addr, new_val)], task_name="water_close")
            return True
        except Exception as e:
            QMessageBox.critical(self, I18n.t("msg.error", "失败"),
                                 I18n.t("msg.plc_send_fail", "下发失败: {err}").format(err=e))
            return False


    def _get_water_log_detail(self, slot, *args):
        up_inp = getattr(self.ui, f'input_slot{slot}_upper', None)
        lo_inp = getattr(self.ui, f'input_slot{slot}_lower', None)
        if not up_inp or not lo_inp:
            return ("", "")

        new_upper = up_inp.text()
        new_lower = lo_inp.text()
        old_upper = state.hget(REDIS_TABLENAME1, PLC_TAGS["monitor"][f"flow_{slot}_upper"]["redis"], "0")
        old_lower = state.hget(REDIS_TABLENAME1, PLC_TAGS["monitor"][f"flow_{slot}_lower"]["redis"], "0")
        return (f"上限:{old_upper}, 下限:{old_lower}", f"上限:{new_upper}, 下限:{new_lower}")

    @safe_slot
    @require_permission("water.edit", "修改补水参数")
    @record_operation("修改补水参数", detail_builder=_get_water_log_detail)
    def on_save_modify(self, slot, *args):
        up_inp = getattr(self.ui, f"input_slot{slot}_upper", None)
        lo_inp = getattr(self.ui, f"input_slot{slot}_lower", None)
        if not up_inp or not lo_inp:
            return False

        upper_val = up_inp.text().strip()
        lower_val = lo_inp.text().strip()
        if not upper_val or not lower_val:
            QMessageBox.warning(self, I18n.t("msg.warning", "提示"),
                                I18n.t("msg.water_input_empty",
                                       "【{slot}#补水】的上限值和下限值不能为空！").format(slot=slot))
            return False

        try:
            upper_float = float(upper_val)
            lower_float = float(lower_val)
        except ValueError:
            QMessageBox.warning(self, I18n.t("msg.format_error", "格式错误"),
                                I18n.t("msg.water_format_error",
                                       "输入的【{upper}】或【{lower}】不是合法的数字，请检查！"
                                       ).format(upper=upper_val, lower=lower_val))
            return False

        reply = QMessageBox.question(self, I18n.t("msg.confirm_modify", "确认修改"),
                                    I18n.t("msg.water_confirm_modify",
                                           "确定下发【{slot}#补水】的上下限吗？").format(slot=slot),
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.No:
            return False

        upper_map = {"2": "flow_2_upper", "4": "flow_4_upper", "5": "flow_5_upper", "7": "flow_7_upper"}
        lower_map = {"2": "flow_2_lower", "4": "flow_4_lower", "5": "flow_5_lower", "7": "flow_7_lower"}
        try:
            OpcService().write_tags(
                "monitor",
                [(upper_map[slot], upper_float), (lower_map[slot], lower_float)],
                task_name="water_edit"
            )
            QMessageBox.information(self, I18n.t("msg.cmd_submitted", "指令已提交"),
                                    I18n.t("msg.water_cmd_submitted",
                                           "【{slot}#补水】修改指令已下发至后台。").format(slot=slot))
            return True
        except Exception as e:
            QMessageBox.critical(self, I18n.t("msg.error", "失败"),
                                 I18n.t("msg.plc_send_fail", "下发失败: {err}").format(err=e))
            return False

    @safe_slot
    def _refresh(self, lang=None):
        u = self.ui
        for slot in self.SLOTS:
            # ★ 核心防御：每个控件检查是否存在
            title_lbl = getattr(u, f"label_card_slot{slot}_title", None)
            if title_lbl:
                title_lbl.setText(I18n.t(f"water.title_slot{slot}", f"{slot}#补水"))

            btn_save = getattr(self, f"btn_save_slot{slot}", None)
            if btn_save:
                btn_save.setText(I18n.t("btn.save_changes", "确定修改"))

            btn_m = getattr(u, f"btn_card_slot{slot}_manual", None)
            if btn_m:
                btn_m.setText(I18n.t("water.btn_manual", "手动"))

            btn_c = getattr(u, f"btn_card_slot{slot}_close", None)
            if btn_c:
                btn_c.setText(I18n.t("water.btn_close", "关闭"))

            # ★ 核心修复：在这里把你存进去的 label 更新为中英文
            if hasattr(self, "_row_labels_dict"):
                for rk in self.ROWS:
                    lbl = self._row_labels_dict.get(f"{slot}_{rk}")
                    if lbl:
                        if rk == "upper":
                            lbl.setText(I18n.t("cond.upper", "上限值"))
                        elif rk == "actual":
                            lbl.setText(I18n.t("cond.actual", "实际值"))
                        elif rk == "lower":
                            lbl.setText(I18n.t("cond.lower", "下限值"))

        if hasattr(self, 'btn_back') and self.btn_back:
            self.btn_back.setText(I18n.t("btn.back", "< 返回生产记录"))
        self._update_realtime_data()

    def on_leave(self):
        if hasattr(self, 'refresh_timer') and self.refresh_timer.isActive():
            self.refresh_timer.stop()

    def on_enter(self):
        if hasattr(self, 'refresh_timer') and not self.refresh_timer.isActive():
            self.refresh_timer.start(1000)

        # 安全检查：把非 None 的按钮收集起来去校验权限
        perms = {}
        for slot in self.SLOTS:
            btn_save = getattr(self, f"btn_save_slot{slot}", None)
            if btn_save:
                perms[btn_save] = "water.edit"
        if perms:
            self.apply_button_permissions(perms)

        for slot in self.SLOTS:
            btn_m = getattr(self.ui, f"btn_card_slot{slot}_manual", None)
            btn_c = getattr(self.ui, f"btn_card_slot{slot}_close", None)
            if btn_m:
                self.apply_button_permissions({btn_m: "water.control"})
            if btn_c:
                self.apply_button_permissions({btn_c: "water.control"})


# ============================================================
# 页面 4：报警
# ============================================================
class AlarmPage(BasePage):
    title_key = "page.alarm"
    COLUMNS = [
        ("alarm.hdr_no", "No", "fixed", 70),
        ("alarm.hdr_msg", "报警信息", "stretch", 0),
        ("alarm.hdr_start", "开始时间", "fixed", 250),    # ★ 开始时间
        ("alarm.hdr_end", "结束时间", "fixed", 250),      # ★ 结束时间
        ("alarm.hdr_status", "处理状态", "fixed", 200)  # ★ 处理状态
    ]

    def setup_ui(self):
        self.ui = AlarmUi()
        self.ui.setupUi(self)
        self._build_layout()
        self._setup_columns()
        self._bind_events()
        if Alarm_event_detail:
            self.model = Alarm_event_detail()
        else:
            self.model = None
        self._raw_alarm_rows = []
        I18n.on_changed(self._refresh)
        self._refresh()
        now = QDateTime.currentDateTime()
        self.ui.date_start.setDateTime(QDateTime(now.date(), QTime(0, 0)))
        self.ui.date_end.setDateTime(now)

    def _build_layout(self):
        u = self.ui
        for w in (u.input_search, u.date_start, u.date_end, u.btn_query, u.btn_export, u.table_alarms):
            w.setParent(None)
        old = self.layout()
        if old is not None:
            QWidget().setLayout(old)
            old.deleteLater()
        main = QVBoxLayout(self)
        main.setContentsMargins(20, 20, 20, 20)
        main.setSpacing(16)

        def make_panel(layout):
            frame = QFrame()
            frame.setObjectName("panel_frame")
            layout.setContentsMargins(15, 15, 15, 15)
            frame.setLayout(layout)
            frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            return frame

        top = QHBoxLayout()
        top.setSpacing(10)
        top.addWidget(u.input_search)
        self.label_from = QLabel("从")
        top.addWidget(self.label_from)
        top.addWidget(u.date_start)
        self.label_to = QLabel("到")
        top.addWidget(self.label_to)
        top.addWidget(u.date_end)
        top.addWidget(u.btn_query)
        top.addWidget(u.btn_export)
        top.addStretch(1)
        main.addWidget(make_panel(top))
        main.addWidget(u.table_alarms, 1)
        for w in (u.input_search, u.date_start, u.date_end, u.btn_query, u.btn_export, u.table_alarms):
            w.show()

    def _setup_columns(self):
        t = self.ui.table_alarms
        t.setColumnCount(len(self.COLUMNS))
        t.verticalHeader().setVisible(False)
        t.verticalHeader().setDefaultSectionSize(32)
        t.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        t.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        t.setAlternatingRowColors(True)
        header = t.horizontalHeader()
        header.setStretchLastSection(False)
        for col, (_, _, mode, width) in enumerate(self.COLUMNS):
            if mode == "fixed":
                header.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
                t.setColumnWidth(col, width)
            else:
                header.setSectionResizeMode(col, QHeaderView.ResizeMode.Stretch)

    def _bind_events(self):
        self.ui.input_search.returnPressed.connect(self.on_query)
        self.ui.btn_query.clicked.connect(self.on_query)
        self.ui.btn_export.clicked.connect(self.on_export)

    @safe_slot
    def on_enter(self):
        self.apply_button_permissions({
            self.ui.btn_export: "alarm.export",
        })
        self.on_query()

    def on_query(self, *args):
        if not self.model:
            return
        keyword = self.ui.input_search.text().strip()
        start_str = self.ui.date_start.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        end_str = self.ui.date_end.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        rows = self.model.query_alarm_name(keyword, start_str, end_str)
        if not rows:
            self.clear_alarms()
            self._raw_alarm_rows = []
            return
        self._raw_alarm_rows = rows
        self._render_table_data()

    def _render_table_data(self):
        data = []
        for r in self._raw_alarm_rows:
            db_name = r["alarm_name"]
            # translated_name = I18n.t(f"alarm.name.{db_name}", default=db_name)

            # ★ 从数据库字典中提取新字段（防止数据库里是 None 导致报错，用 or "" 兜底）
            start_time = r.get("alarm_start_time") or ""
            end_time = r.get("alarm_end_time") or "未结束"  # 如果还没结束，可以显示“未结束”或留空
            status = r.get("alarm_status") or "未处理"
            translated_name = I18n.t(f"alarm.name.{db_name}", default=db_name)# 如果状态为空，默认显示“未处理”
            translated_status = I18n.t(f"alarm.alarm_status.{status}", default=status)# 如果状态为空，默认显示“未处理”

            # ★ 数据插入的顺序，必须和上面的 COLUMNS 顺序完全一致
            data.append((
                r["ID"],
                translated_name,
                start_time,
                end_time,
                translated_status
            ))

        self.set_alarms(data)

    @safe_slot
    @record_operation("导出报警记录")
    def on_export(self, *args):
        if export_xls and self.ui.table_alarms.rowCount() > 0:
            export_xls(self.ui.table_alarms, "报警记录")
            return True
        return False

    def add_alarm(self, *values):
        t = self.ui.table_alarms
        row = t.rowCount()
        t.insertRow(row)
        for col, val in enumerate(values):
            txt = str(val) if val is not None else ""
            item = QTableWidgetItem(txt)
            # 编号、时间居中；文本列靠左垂直居中
            if col in (0,1,2,3):
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            else:
                item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            # 操作内容悬浮提示完整内容
            if col == 1:
                item.setToolTip(txt)
            t.setItem(row, col, item)


    def clear_alarms(self): self.ui.table_alarms.setRowCount(0)
    def set_alarms(self, rows):
        self.clear_alarms()
        for r in rows:
            self.add_alarm(*r)

    @safe_slot
    def _refresh(self, lang=None):
        u = self.ui
        u.input_search.setPlaceholderText(I18n.t("alarm.search_ph", "搜索"))
        u.btn_query.setText(I18n.t("btn.query", "查询"))
        u.btn_export.setText(I18n.t("btn.export", "导出"))
        self.label_from.setText(I18n.t("alarm.from", "从"))
        self.label_to.setText(I18n.t("alarm.to", "到"))
        u.table_alarms.setHorizontalHeaderLabels([I18n.t(key, default) for key, default, _, _ in self.COLUMNS])
        if getattr(self, '_raw_alarm_rows', None):
            self._render_table_data()


# ============================================================
# 页面 5：操作日志
# ============================================================
class OperationLogPages(BasePage):
    title_key = "page.operation_log"
    COLUMNS = [
        ("operation_log.hdr_no", "No", "fixed", 70),
        ("operation_log.hdr_msg", "操作内容", "stretch", 0),
        ("operation_log.hdr_end", "操作者", "fixed", 200),
        ("operation_log.hdr_time", "操作时间", "fixed", 250),
    ]

    #fixed:固定长度；stretch：自动占满；

    def setup_ui(self):
        self.ui = OpeartionLogUi()
        self.ui.setupUi(self)
        self._build_layout()
        self._setup_columns()
        self._bind_events()
        if OperationLog:
            self.model = OperationLog()
        else:
            self.model = None
        self._raw_opeartion_log_rows = []
        I18n.on_changed(self._refresh)
        self._refresh()
        now = QDateTime.currentDateTime()
        self.ui.date_start.setDateTime(QDateTime(now.date(), QTime(0, 0)))
        self.ui.date_end.setDateTime(now)

    def _build_layout(self):
        u = self.ui
        for w in (u.date_start, u.date_end, u.btn_query, u.btn_export, u.table_opeartion_log):
            w.setParent(None)
        old = self.layout()
        if old is not None:
            QWidget().setLayout(old)
            old.deleteLater()
        main = QVBoxLayout(self)
        main.setContentsMargins(20, 20, 20, 20)
        main.setSpacing(16)

        def make_panel(layout):
            frame = QFrame()
            frame.setObjectName("panel_frame")
            layout.setContentsMargins(15, 15, 15, 15)
            frame.setLayout(layout)
            frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            return frame

        top = QHBoxLayout()
        top.setSpacing(10)
        self.label_from = QLabel("从")
        top.addWidget(self.label_from)
        top.addWidget(u.date_start)
        self.label_to = QLabel("到")
        top.addWidget(self.label_to)
        top.addWidget(u.date_end)
        top.addWidget(u.btn_query)
        top.addWidget(u.btn_export)
        top.addStretch(1)
        main.addWidget(make_panel(top))
        main.addWidget(u.table_opeartion_log, 1)
        for w in (u.date_start, u.date_end, u.btn_query, u.btn_export, u.table_opeartion_log):
            w.show()

    def _setup_columns(self):
        t = self.ui.table_opeartion_log
        t.setColumnCount(len(self.COLUMNS))
        t.verticalHeader().setVisible(False)
        t.verticalHeader().setDefaultSectionSize(32)
        t.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        t.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        t.setAlternatingRowColors(True)
        header = t.horizontalHeader()
        header.setStretchLastSection(False)
        for col, (_, _, mode, width) in enumerate(self.COLUMNS):
            if mode == "fixed":
                header.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
                t.setColumnWidth(col, width)
            else:
                # Interactive：允许用户拖动调整宽度
                header.setSectionResizeMode(col, QHeaderView.ResizeMode.Stretch)


    def _bind_events(self):
        self.ui.btn_query.clicked.connect(self.on_query)
        self.ui.btn_export.clicked.connect(self.on_export)

    @safe_slot
    def on_enter(self):
        self.apply_button_permissions({
            self.ui.btn_export: "alarm.export",
        })
        self.on_query()

    def on_query(self, *args):
        if not self.model:
            return
        start_str = self.ui.date_start.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        end_str = self.ui.date_end.dateTime().toString("yyyy-MM-dd HH:mm:ss")
        rows = self.model.query_log(start_str, end_str)
        if not rows:
            self.clear_alarms()
            self._raw_opeartion_log_rows = []
            return
        self._raw_opeartion_log_rows = rows
        self._render_table_data()

    def _render_table_data(self):
        data = []
        for r in self._raw_opeartion_log_rows:
            operate_content = r.get("operate_content")
            operator = r.get("operator") or ""
            operation_time = r.get("operate_time") or ""

            data.append((
                r["ID"],
                operate_content,
                operator,
                operation_time
            ))
        self.set_alarms(data)

    @safe_slot
    @record_operation("导出操作日志记录")
    def on_export(self, *args):
        if export_xls and self.ui.table_opeartion_log.rowCount() > 0:
            export_xls(self.ui.table_opeartion_log, "操作日志记录")
            return True
        return False

    def add_alarm(self, *values):
        t = self.ui.table_opeartion_log
        row = t.rowCount()
        t.insertRow(row)
        for col, val in enumerate(values):
            txt = str(val) if val is not None else ""
            item = QTableWidgetItem(txt)
            # 编号、时间居中；文本列靠左垂直居中
            if col in (0,1,2,3):
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            else:
                item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            # 操作内容悬浮提示完整内容
            if col == 1:
                item.setToolTip(txt)
            t.setItem(row, col, item)

    def clear_alarms(self): self.ui.table_opeartion_log.setRowCount(0)
    def set_alarms(self, rows):
        self.clear_alarms()
        for r in rows:
            self.add_alarm(*r)

    @safe_slot
    def _refresh(self, lang=None):
        u = self.ui
        u.btn_export.setText(I18n.t("btn.export", "导出"))
        self.label_from.setText(I18n.t("alarm.from", "从"))
        self.label_to.setText(I18n.t("alarm.to", "到"))
        u.table_opeartion_log.setHorizontalHeaderLabels([I18n.t(key, default) for key, default, _, _ in self.COLUMNS])
        if getattr(self, '_raw_opeartion_log_rows', None):
            self._render_table_data()

# ============================================================
# 页面 5：加热器
# ============================================================
class HeaterPage(BasePage):
    title_key = "page.heater"
    INPUTS = ("upper", "output", "range1", "range2", "reach", "manual", "lower")

    LABELS_TEXT = {
        "status": "当 前 状 态",
        "upper": "上    限    值",
        "output": "输    出    值",
        "range1": "一段范围设定值",
        "range2": "二段范围设定值",
        "reach": "到达温度设定值",
        "manual": "手 动 设 定 值",
        "lower": "下    限    值"
    }

    def setup_ui(self):
        self.ui = HeaterUi()
        self.ui.setupUi(self)
        self._rebuild_layout()
        self._bind_events()
        self._bind_state()
        I18n.on_changed(self._refresh)
        self._refresh()

        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self._update_heater_status)

    def _rebuild_layout(self):
        u = self.ui
        widgets = [u.heater_title, u.heater_btn_heat, u.heater_btn_auto]
        for key in self.LABELS_TEXT.keys():
            widgets.append(getattr(u, f"heater_{key}"))
        for name in self.INPUTS:
            widgets.append(getattr(u, f"heater_input_{name}"))

        for w in widgets:
            w.setParent(None)

        old = self.layout()
        if old is not None:
            QWidget().setLayout(old)
            old.deleteLater()

        main = QVBoxLayout(self)
        main.setContentsMargins(30, 20, 30, 30)

        card = QFrame()
        card.setObjectName("card_frame")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(0, 0, 0, 15)
        card_layout.setSpacing(15)

        header_frame = QFrame()
        header_frame.setObjectName("card_header")
        header_box = QHBoxLayout(header_frame)
        header_box.setContentsMargins(15, 10, 15, 10)
        u.heater_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        u.heater_title.setObjectName("card_title")
        header_box.addWidget(u.heater_title, 1)
        card_layout.addWidget(header_frame)

        inner = QVBoxLayout()
        inner.setContentsMargins(15, 5, 15, 0)
        card_layout.addLayout(inner)

        grid = QGridLayout()
        grid.setHorizontalSpacing(15)
        grid.setVerticalSpacing(12)

        lbl_status = u.heater_status
        lbl_status.setObjectName("card_row_label")
        lbl_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_status.setFixedWidth(150)

        u.heater_btn_heat.setObjectName("heater_btn_heat")
        u.heater_btn_heat.setCheckable(True)
        u.heater_btn_heat.setFixedHeight(36)
        u.heater_btn_heat.setMinimumWidth(200)

        grid.addWidget(lbl_status, 0, 0)
        grid.addWidget(u.heater_btn_heat, 0, 2)

        for i, name in enumerate(self.INPUTS, start=1):
            lbl = getattr(u, f"heater_{name}")
            lbl.setObjectName("card_row_label")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setFixedWidth(150)

            unit_lbl = QLabel("mA")
            unit_lbl.setObjectName("card_row_unit")
            unit_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            unit_lbl.setFixedWidth(40)

            inp = getattr(u, f"heater_input_{name}")
            inp.setObjectName("card_input")
            inp.setMinimumHeight(36)
            inp.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

            grid.addWidget(lbl, i, 0)
            grid.addWidget(unit_lbl, i, 1)
            grid.addWidget(inp, i, 2)

        grid.setColumnStretch(0, 0)
        grid.setColumnStretch(1, 0)
        grid.setColumnStretch(2, 1)
        inner.addLayout(grid)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch(1)

        u.heater_btn_auto.setObjectName("heater_btn_auto")
        u.heater_btn_auto.setCheckable(True)
        u.heater_btn_auto.setMinimumSize(120, 40)

        self.btn_save = QPushButton(I18n.t("btn.save_changes", "确定修改"))
        self.btn_save.setObjectName("primaryBtn")
        self.btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_save.setMinimumSize(120, 40)
        self.btn_save.clicked.connect(self.on_save_modify)

        btn_layout.addWidget(u.heater_btn_auto)
        btn_layout.addSpacing(15)
        btn_layout.addWidget(self.btn_save)

        inner.addSpacing(15)
        inner.addLayout(btn_layout)

        main.addWidget(card)
        main.addStretch(1)

        bottom_layout = QHBoxLayout()
        bottom_layout.addStretch(1)
        self.btn_back = self.make_back_button(
            target="monitor",
            text=I18n.t("btn.back", "< 返回生产记录"),
        )
        bottom_layout.addWidget(self.btn_back)
        main.addLayout(bottom_layout)

        for w in widgets:
            w.show()

        for name in self.INPUTS:
            set_input_validator(getattr(self.ui, f"heater_input_{name}"), "float", 0.0, 1000.0, 3)

    def _bind_events(self):
        self.ui.heater_btn_heat.toggled.connect(self.on_heat_toggled)
        self.ui.heater_btn_auto.toggled.connect(self.on_auto_toggled)

    def _bind_state(self):
        for name in self.INPUTS:
            bind_lineedit(getattr(self.ui, f"heater_input_{name}"), "ui_params", f"heater_slot7_input_{name}")


    @safe_slot
    def _update_heater_status(self):
        from common.state import state
        if not state.conn:
            return

        heat_val = state.hget("heater_status", "heat", "0")
        is_heating = str(heat_val) == "1"

        btn_heat = self.ui.heater_btn_heat
        btn_heat.blockSignals(True)
        btn_heat.setChecked(is_heating)
        btn_heat.setText(
            I18n.t("heater.btn_heat_stop", "停止加热") if is_heating else I18n.t("heater.btn_heat_start", "开始加热"))
        btn_heat.blockSignals(False)

        auto_val = state.hget("heater_status", "auto", "0")
        is_auto = str(auto_val) == "1"

        btn_auto = self.ui.heater_btn_auto
        btn_auto.blockSignals(True)
        btn_auto.setChecked(is_auto)
        btn_auto.setText(I18n.t("heater.btn_auto", "自动"))
        btn_auto.blockSignals(False)

    def _get_heat_log_detail(self, checked):
        old_val = state.hget("heater_status", "heat", "0")
        old_txt = "开始加热" if old_val == "1" else "停止加热"
        new_txt = "开始加热" if checked else "停止加热"
        return (old_txt, new_txt)

    @safe_slot
    @require_permission("heater.heat", "控制加热")
    @record_operation("切换加热器加热状态", detail_builder=_get_heat_log_detail)
    def on_heat_toggled(self, checked):
        target_val = 1 if checked else 0
        try:
            if state.conn:
                state.hset("heater_status", "heat", str(target_val))
            self._update_heater_status()
            return True
        except Exception as e:
            logger.error(f"加热控制下发失败: {e}")
            return False

    def _get_auto_log_detail(self, checked):
        old_val = state.hget("heater_status", "auto", "0")
        old_txt = "自动" if old_val == "1" else "手动"
        new_txt = "自动" if checked else "手动"
        return (old_txt, new_txt)

    @safe_slot
    @require_permission("heater.auto", "控制自动")
    @record_operation("切换加热器自动状态", detail_builder=_get_auto_log_detail)
    def on_auto_toggled(self, checked):
        target_val = 1 if checked else 0
        try:
            if state.conn:
                state.hset("heater_status", "auto", str(target_val))
            self._update_heater_status()
            return True
        except Exception as e:
            logger.error(f"自动控制下发失败: {e}")
            return False

    @safe_slot
    @require_permission("heater.edit", "修改加热器参数")
    @record_operation("修改加热器参数")
    def on_save_modify(self, *args):
        QMessageBox.information(self, I18n.t("msg.warning", "提示"),
                                I18n.t("msg.heater_placeholder", "加热器参数已下发（需补充实际 PLC 地址）"))
        return True

    @safe_slot
    def _refresh(self, lang=None):
        u = self.ui
        u.heater_title.setText(I18n.t("heater.title", "7#槽温度"))

        status_text = I18n.t("heater.status", self.LABELS_TEXT["status"]).replace("/mA", "").strip()
        u.heater_status.setText(status_text)

        for name in self.INPUTS:
            lbl_text = I18n.t(f"heater.{name}", self.LABELS_TEXT[name]).replace("/mA", "").strip()
            getattr(u, f"heater_{name}").setText(lbl_text)

        u.heater_btn_auto.setText(I18n.t("heater.btn_auto", "自动"))
        self.btn_save.setText(I18n.t("btn.save_changes", "确定修改"))
        if hasattr(self, 'btn_back'):
            self.btn_back.setText(I18n.t("btn.back", "< 返回生产记录"))

        self._update_heater_status()

    def on_leave(self):
        if hasattr(self, 'refresh_timer') and self.refresh_timer.isActive():
            self.refresh_timer.stop()

    def on_enter(self):
        if hasattr(self, 'refresh_timer') and not self.refresh_timer.isActive():
            self.refresh_timer.start(1000)

        self.apply_button_permissions({
            self.ui.heater_btn_heat: "heater.heat",
            self.ui.heater_btn_auto: "heater.auto",
            self.btn_save: "heater.edit"
        })


# ============================================================
# 页面 6：滴水时间
# ============================================================
class DripTimePage(BasePage):
    title_key = "page.drip_time"
    SLOTS = ("2", "3", "4", "5", "6", "7")

    def setup_ui(self):
        self.ui = DripTimeUi()
        self.ui.setupUi(self)
        self._rebuild_layout()
        self._bind_state()
        I18n.on_changed(self._refresh)
        self._refresh()

    def _rebuild_layout(self):
        u = self.ui
        old = self.layout()
        if old is not None:
            QWidget().setLayout(old)
            old.deleteLater()

        main_v = QVBoxLayout(self)
        main_v.setContentsMargins(30, 30, 30, 30)
        main_h = QHBoxLayout()
        main_h.setSpacing(40)
        frame_style = "QFrame { background-color: #f1f5f9; border: 2px solid #94a3b8; border-radius: 8px; }"
        label_style = "QLabel { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 0; padding: 8px; font-size: 15px; color: #2c3e50; }"
        hdr_style = "QLabel { background: #e2e8f0; border: 1px solid #cbd5e1; border-radius: 0; padding: 8px; font-size: 15px; font-weight: bold; color: #1e3a8a; }"
        input_style = "QLineEdit { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 0; padding: 8px; font-size: 15px; font-weight: bold; color: #2563eb; }"

        def build_side(side):
            frame = QFrame()
            frame.setObjectName(f"frame_drip_{side}")
            frame.setStyleSheet(frame_style)
            frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            box = QVBoxLayout(frame)
            box.setContentsMargins(15, 15, 15, 15)
            box.setSpacing(0)
            hdr = QHBoxLayout()
            hdr.setSpacing(0)
            h_no = getattr(u, f"{side}_hdr_no")
            h_name = getattr(u, f"{side}_hdr_name")
            h_value = getattr(u, f"{side}_hdr_value")
            for w in (h_no, h_name, h_value):
                w.setStyleSheet(hdr_style)
                w.setAlignment(Qt.AlignmentFlag.AlignCenter)
                w.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            hdr.addWidget(h_no, 1)
            hdr.addWidget(h_name, 2)
            hdr.addWidget(h_value, 2)
            box.addLayout(hdr)
            for slot in self.SLOTS:
                row = QHBoxLayout()
                row.setSpacing(0)
                no = getattr(u, f"{side}_no_{slot}")
                name = getattr(u, f"{side}_name_{slot}")
                inp = getattr(u, f"{side}_value_{slot}")
                no.setStyleSheet(label_style)
                no.setAlignment(Qt.AlignmentFlag.AlignCenter)
                name.setStyleSheet(label_style)
                name.setAlignment(Qt.AlignmentFlag.AlignCenter)
                inp.setStyleSheet(input_style)
                inp.setAlignment(Qt.AlignmentFlag.AlignCenter)
                for w in (no, name, inp):
                    w.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
                row.addWidget(no, 1)
                row.addWidget(name, 2)
                row.addWidget(inp, 2)
                box.addLayout(row)
            return frame

        main_h.addWidget(build_side("left"), 1)
        main_h.addWidget(build_side("right"), 1)
        main_v.addLayout(main_h)
        main_v.addStretch(1)

        for slot in self.SLOTS:
            set_input_validator(getattr(self.ui, f"left_value_{slot}"), "float", 0.0, 999.0, 1)
            set_input_validator(getattr(self.ui, f"right_value_{slot}"), "float", 0.0, 999.0, 1)

    def _bind_state(self):
        for slot in self.SLOTS:
            bind_lineedit(getattr(self.ui, f"left_value_{slot}"), "ui_params", f"drip_left_{slot}", default="")
            bind_lineedit(getattr(self.ui, f"right_value_{slot}"), "ui_params", f"drip_right_{slot}", default="")

    @safe_slot
    def _refresh(self, lang=None):
        u = self.ui
        u.left_hdr_no.setText(I18n.t("drip.hdr_no", "槽号"))
        u.left_hdr_name.setText(I18n.t("drip.hdr_name", "槽名称"))
        u.left_hdr_value.setText(I18n.t("drip.hdr_drip", "滴水/秒"))
        u.right_hdr_no.setText(I18n.t("drip.hdr_no", "槽号"))
        u.right_hdr_name.setText(I18n.t("drip.hdr_name", "槽名称"))
        u.right_hdr_value.setText(I18n.t("drip.hdr_plat", "镀液/秒"))


# ============================================================
# 页面 7：监控大屏
# ============================================================
class MonitorPage(BasePage):
    title_key = "page.monitor"
    SLOT_NAMES = {1: "上下料", 2: "水洗4", 3: "水洗3", 4: "粗化", 5: "水洗2", 6: "水洗1", 7: "脱脂"}

    # ★ 修改：字典里存的直接是 I18n 的 Key
    ACTION_MAP = {
        "": "car.action.stop", "0": "car.action.stop", "1": "car.action.up", "2": "car.action.down",
        "3": "car.action.forward", "4": "car.action.backward", "5": "car.action.drip_open",
        "6": "car.action.drip_close", "7": "car.action.blow", "8": "car.action.fault"
    }
    STATUS_MAP = {
        "": "car.status.manual", "0": "car.status.manual",
        "1": "car.status.semi_auto", "2": "car.status.auto"
    }

    def setup_ui(self):
        if Alarm_event_detail:
            self.alarm_model = Alarm_event_detail()
        else:
            self.alarm_model = None
        self.thread_pool = QThreadPool.globalInstance()
        self._last_alarm_ids = []
        self.alarm_fail_count = 0
        self.is_alarm_paused = False

        self._build_layout()
        I18n.on_changed(self._refresh)
        self._refresh()

        self.update_timer = QTimer(self)
        self.update_timer.timeout.connect(self._update_car_pos_from_redis)

        self.slot_timer = QTimer(self)
        self.slot_timer.timeout.connect(self._update_slot_data_from_redis)

        self.alarm_timer = QTimer(self)
        self.alarm_timer.timeout.connect(self._trigger_alarm_query)

    def _build_layout(self):
        old_layout = self.layout()
        if old_layout is not None:
            QWidget().setLayout(old_layout)
            old_layout.deleteLater()

        main = QVBoxLayout(self)
        main.setContentsMargins(20, 20, 20, 20)
        main.setSpacing(15)

        car_frame = QFrame()
        car_frame.setObjectName("panel_frame")
        car_frame.setStyleSheet(
            "QFrame#panel_frame { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; }")
        car_h_layout = QHBoxLayout(car_frame)
        car_h_layout.setContentsMargins(10, 10, 10, 10)
        car_h_layout.setSpacing(0)

        self.lbl_car_pos_title = QLabel("天车位置")
        self.lbl_car_pos_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_car_pos_title.setStyleSheet(
            "font-weight: bold; color: #1e3a8a; border: none; background: transparent;")
        car_h_layout.addWidget(self.lbl_car_pos_title, 1)

        self.car_widget = CarPositionWidget()
        car_h_layout.addWidget(self.car_widget, 7)
        main.addWidget(car_frame)

        grid_container = QWidget()
        grid_container.setStyleSheet("background-color: #e2e8f0;")

        grid = QGridLayout(grid_container)
        grid.setSpacing(1)  # 间隙 1px，露出底部的灰色
        grid.setContentsMargins(0, 0, 0, 0)
        self.header_labels = []
        headers = [
            ("monitor.seq", "序号"), ("monitor.dev_name", "工艺名称"),
            ("monitor.batch_no", "批号"), ("monitor.set_time", "设定时间"),
            ("monitor.actual_time", "实际时间"), ("monitor.flow", "流量"),
            ("monitor.depth", "深度"), ("monitor.temp", "温度"),
            ("monitor.ph", "电导率|PH"), ("monitor.drum_no", "滚筒号")
        ]
        for row, (key, default_text) in enumerate(headers):
            lbl = QLabel(default_text)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            # ★ 去掉原来的 border: 1px solid #cbd5e1; 保留背景色
            if row == 0:
                lbl.setStyleSheet("background-color: #1e7b3d; color: white; font-weight: bold; font-size: 14px;")
            elif row == 1:
                lbl.setStyleSheet("background-color: #e0f2fe; color: #1e3a8a; font-weight: bold; font-size: 14px;")
            else:
                lbl.setStyleSheet("background: #f8fafc; font-weight: bold; font-size: 14px;")
            lbl.setProperty("i18n_key", key)
            grid.addWidget(lbl, row, 0)
            self.header_labels.append(lbl)

        self.slot_labels = {}
        self.status_labels = {}
        self.slot_num_labels = {}  # ★ 保存序号

        for col in range(1, 8):
            # ================= 1. 序号部分 =================
            num_container = QFrame()
            num_container.setStyleSheet("QFrame { background: #ffffff; }")
            num_layout = QVBoxLayout(num_container)
            num_layout.setContentsMargins(0, 0, 0, 0)

            lbl_num = QLabel(str(col))
            lbl_num.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_num.setStyleSheet(
                "background-color: #1e7b3d; color: white; font-weight: bold; border-radius: 6px; margin: 2px;")
            lbl_num.setFixedHeight(30)
            num_layout.addWidget(lbl_num)
            grid.addWidget(num_container, 0, col)
            self.slot_num_labels[col] = lbl_num

            # ================= 2. 工艺名称部分 =================
            name_container = QFrame()
            name_container.setStyleSheet("QFrame { background: #ffffff; }")
            name_layout = QVBoxLayout(name_container)
            name_layout.setContentsMargins(0, 0, 0, 0)

            slot_name = self.SLOT_NAMES.get(col, f"{col}#槽")
            lbl_name = QLabel(slot_name)
            lbl_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_name.setStyleSheet(
                "background-color: #e0f2fe; color: #1e3a8a; font-size: 16px; font-weight: bold; border-radius: 6px; margin: 2px;")
            lbl_name.setFixedHeight(110)
            name_layout.addWidget(lbl_name)
            grid.addWidget(name_container, 1, col)
            self.slot_labels[col] = lbl_name

            # ================= 3. 数据部分 =================
            for row_idx in range(2, 10):
                if row_idx == 5:
                    lbl_status = ClickableLabel("")
                    lbl_status.doubleClicked.connect(self._jump_to_water)
                    lbl_status.setCursor(Qt.CursorShape.PointingHandCursor)
                elif row_idx == 6:
                    lbl_status = ClickableLabel("")
                    lbl_status.doubleClicked.connect(self._jump_to_depth)
                    lbl_status.setCursor(Qt.CursorShape.PointingHandCursor)
                elif row_idx == 7:
                    lbl_status = ClickableLabel("")
                    lbl_status.doubleClicked.connect(self._jump_to_temp)
                    lbl_status.setCursor(Qt.CursorShape.PointingHandCursor)
                elif row_idx == 8:
                    lbl_status = ClickableLabel("")
                    lbl_status.doubleClicked.connect(self._jump_to_conductivity)
                    lbl_status.setCursor(Qt.CursorShape.PointingHandCursor)
                else:
                    lbl_status = QLabel("")

                lbl_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
                lbl_status.setStyleSheet("background: transparent; font-size: 14px; color: black;")
                lbl_status.setFixedHeight(38)
                lbl_status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

                # ★ 外层边框容器
                status_container = QFrame()
                status_container.setStyleSheet("QFrame { background: #ffffff; }")
                status_layout = QVBoxLayout(status_container)
                status_layout.setContentsMargins(0, 0, 0, 0)
                status_layout.addWidget(lbl_status)

                grid.addWidget(status_container, row_idx, col)
                self.status_labels[(row_idx, col)] = lbl_status

        for col in range(8):
            grid.setColumnStretch(col, 1)

        grid_frame = QFrame()
        grid_frame.setObjectName("panel_frame")
        grid_frame.setStyleSheet(
            "QFrame#panel_frame { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; }")
        grid_layout_wrapper = QVBoxLayout(grid_frame)
        grid_layout_wrapper.setContentsMargins(10, 10, 10, 10)
        grid_layout_wrapper.addWidget(grid_container)
        main.addWidget(grid_frame)

        # ====== 底部四大块布局（横切模式） ======
        bottom_container = QVBoxLayout()
        bottom_container.setSpacing(15)

        # ----------------------------------------------------
        # 1. 上半部分：包裹左侧上半区和右侧上半区
        # ----------------------------------------------------
        top_row_frame = QFrame()
        top_row_frame.setObjectName("panel_frame")
        top_row_frame.setStyleSheet(
            "QFrame#panel_frame { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; }")
        top_row_layout = QHBoxLayout(top_row_frame)
        top_row_layout.setContentsMargins(10, 10, 10, 10)
        top_row_layout.setSpacing(10)

        # 左上 (11x2 表格)
        self.top_left_frame = QFrame()
        self.top_left_frame.setObjectName("sub_panel_frame")
        self.top_left_frame.setStyleSheet(
            "QFrame#sub_panel_frame { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 6px; }")
        self.top_left_layout = QVBoxLayout(self.top_left_frame)
        self.top_left_layout.setContentsMargins(5, 5, 5, 5)

        self.top_left_table = QTableWidget(2, 11)
        self.top_left_table.verticalHeader().setVisible(False)
        self.top_left_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.top_left_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.top_left_table.setAlternatingRowColors(False)
        self.top_left_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.top_left_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        # 你可以在这里给表格设置表头，例如：
        # self.top_left_table.setHorizontalHeaderLabels(["项目", "数值"])
        self.top_left_layout.addWidget(self.top_left_table)

        # 右上 (11x2 表格)
        self.top_right_frame = QFrame()
        self.top_right_frame.setObjectName("sub_panel_frame")
        self.top_right_frame.setStyleSheet(
            "QFrame#sub_panel_frame { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 6px; }")
        self.top_right_layout = QVBoxLayout(self.top_right_frame)
        self.top_right_layout.setContentsMargins(5, 5, 5, 5)

        self.top_right_table = QTableWidget(2, 11)
        self.top_right_table.verticalHeader().setVisible(False)
        self.top_right_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.top_right_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.top_right_table.setAlternatingRowColors(False)
        self.top_right_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.top_right_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        # 你可以在这里给表格设置表头，例如：
        # self.top_right_table.setHorizontalHeaderLabels(["项目", "数值"])
        self.top_right_layout.addWidget(self.top_right_table)

        top_row_layout.addWidget(self.top_left_frame, 1)
        top_row_layout.addWidget(self.top_right_frame, 1)
        # ----------------------------------------------------
        # 2. 下半部分：包裹左侧 A车表 和 右侧报警表
        # ----------------------------------------------------
        bottom_row_frame = QFrame()
        bottom_row_frame.setObjectName("panel_frame")
        bottom_row_frame.setStyleSheet(
            "QFrame#panel_frame { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; }")
        bottom_row_layout = QHBoxLayout(bottom_row_frame)
        bottom_row_layout.setContentsMargins(10, 10, 10, 10)
        bottom_row_layout.setSpacing(10)

        # 左下 (A车表格)
        self.bottom_left_frame = QFrame()
        self.bottom_left_frame.setObjectName("sub_panel_frame")
        self.bottom_left_frame.setStyleSheet(
            "QFrame#sub_panel_frame { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 6px; }")
        self.bottom_left_layout = QVBoxLayout(self.bottom_left_frame)
        self.bottom_left_layout.setContentsMargins(5, 5, 5, 5)

        self.bottom_table = QTableWidget(1, 5)
        self.bottom_table.verticalHeader().setVisible(False)
        self.bottom_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.bottom_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bottom_table.setAlternatingRowColors(False)
        self.bottom_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.bottom_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self._set_table_item(0, 0, "A")
        self.bottom_left_layout.addWidget(self.bottom_table)

        # 右下 (报警表格)
        self.bottom_right_frame = QFrame()
        self.bottom_right_frame.setObjectName("sub_panel_frame")
        self.bottom_right_frame.setStyleSheet(
            "QFrame#sub_panel_frame { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 6px; }")
        self.bottom_right_layout = QVBoxLayout(self.bottom_right_frame)
        self.bottom_right_layout.setContentsMargins(5, 5, 5, 5)

        self.table_alarm = QTableWidget()
        self.table_alarm.setColumnCount(3)
        self.table_alarm.setHorizontalHeaderLabels(["No.", "Time", "Message"])
        self.table_alarm.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table_alarm.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table_alarm.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table_alarm.verticalHeader().setVisible(False)
        self.table_alarm.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table_alarm.setAlternatingRowColors(True)
        self.table_alarm.setShowGrid(False)
        self.bottom_right_layout.addWidget(self.table_alarm)

        bottom_row_layout.addWidget(self.bottom_left_frame, 1)
        bottom_row_layout.addWidget(self.bottom_right_frame, 1)

        # ----------------------------------------------------
        # 3. 把上面大框、下面大框塞入主布局
        # ----------------------------------------------------
        bottom_container.addWidget(top_row_frame, 1)
        bottom_container.addWidget(bottom_row_frame, 1)
        main.addLayout(bottom_container, 1)

    def _jump_to_conductivity(self):
        main_window = self.window()
        if hasattr(main_window, 'router'):
            main_window.router.go("conductivity/PH")

    def _jump_to_water(self):
        main_window = self.window()
        if hasattr(main_window, 'router'):
            main_window.router.go("water")

    def _jump_to_depth(self):
        main_window = self.window()
        if hasattr(main_window, 'router'):
            main_window.router.go("depth")

    def _jump_to_temp(self):
        main_window = self.window()
        if hasattr(main_window, 'router'):
            main_window.router.go("temp")

    def _trigger_alarm_query(self):
        if self.is_alarm_paused:
            return
        if self.alarm_fail_count >= 5:
            self.is_alarm_paused = True
            self.alarm_timer.stop()
            logger.warning("【后台监控】数据库长时间未响应，报警查询静默暂停 30 秒...")
            QTimer.singleShot(30000, self._resume_alarm_timer)
            return
        worker = AlarmQueryWorker(self.alarm_model, hours=24)
        worker.signals.finished.connect(self._on_alarm_data_received)
        self.thread_pool.start(worker)

    def _resume_alarm_timer(self):
        self.alarm_fail_count = 0
        self.is_alarm_paused = False
        self.alarm_timer.start(2000)
        self._trigger_alarm_query()

    @safe_slot
    def _on_alarm_data_received(self, data):
        if data is None:
            self.alarm_fail_count += 1
            if self.table_alarm.rowCount() == 0 and not self.is_alarm_paused:
                self.table_alarm.setRowCount(1)
                item = QTableWidgetItem("【系统提示】数据库连接异常，暂无实时报警数据")
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item.setForeground(Qt.GlobalColor.red)
                self.table_alarm.setItem(0, 0, item)
                self.table_alarm.setSpan(0, 0, 1, 3)
            return

        self.alarm_fail_count = 0
        self.table_alarm.clearSpans()

        if not data:
            self.table_alarm.setRowCount(0)
            self._last_alarm_ids = []
            return

        current_ids = [row["ID"] for row in data]
        if current_ids == self._last_alarm_ids:
            return
        self._last_alarm_ids = current_ids
        self._refresh_alarm_table(data)

    def _refresh_alarm_table(self, data):
        t = self.table_alarm
        t.setRowCount(0)
        data.sort(key=lambda x: x["ID"])
        for idx, row in enumerate(data):
            alarm_name = str(row.get("alarm_name") or "")
            time_str = str(row.get("alarm_start_time") or "")
            if len(time_str) > 19:
                formatted_time = time_str[11:19]
            else:
                formatted_time = time_str
            existing_row = -1
            for r in range(t.rowCount()):
                if t.item(r, 2) and t.item(r, 2).text() == alarm_name:
                    existing_row = r
                    break
            if existing_row != -1:
                t.item(existing_row, 1).setText(formatted_time)
                items = [t.takeItem(existing_row, c) for c in range(t.columnCount())]
                t.removeRow(existing_row)
                r = t.rowCount()
                t.insertRow(r)
                for c, item in enumerate(items):
                    t.setItem(r, c, item)
            else:
                r = t.rowCount()
                t.insertRow(r)
                t.setItem(r, 0, QTableWidgetItem(""))
                t.setItem(r, 1, QTableWidgetItem(formatted_time))
                t.setItem(r, 2, QTableWidgetItem(alarm_name))
        for r in range(t.rowCount()):
            for c in range(t.columnCount()):
                item = t.item(r, c)
                if item:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item_no = t.item(r, 0)
            if item_no:
                item_no.setText(str(r + 1))
        t.scrollToBottom()

    @safe_slot
    def _update_slot_data_from_redis(self):
        try:
            from common.state import state
            if not state.conn:
                return

            def get_float(alias_key):
                tag_info = PLC_TAGS.get("monitor", {}).get(alias_key)
                if not tag_info:
                    return None
                val = state.conn.hget(REDIS_TABLENAME1, tag_info["redis"])
                if val is None or val in ("None", "NULL", "init", ""):
                    return None
                try:
                    return float(val)
                except ValueError:
                    return None

            def get_str_val(alias_key):
                tag_info = PLC_TAGS.get("monitor", {}).get(alias_key)
                if not tag_info: return ""
                val = state.conn.hget(REDIS_TABLENAME1, tag_info["redis"])
                if val is None or val in ("None", "NULL", "init", ""): return ""
                val_str = str(val).strip()
                if val_str in ("0.0", "0", "0.00"):
                    return ""
                return val_str

            def check_status(act_key, h_key, l_key):
                act_val = get_float(act_key)
                h_val = get_float(h_key)
                l_val = get_float(l_key)

                if act_val is None:
                    return "", "none"

                # 如果上下限都没读到或都是0，返回灰色
                if (h_val is None or h_val == 0.0) and (l_val is None or l_val == 0.0):
                    return f"{act_val:.2f}", "gray"

                is_high = False
                is_low = False

                if h_val is not None and h_val != 0.0 and act_val > h_val:
                    is_high = True
                if l_val is not None and l_val != 0.0 and act_val < l_val:
                    is_low = True

                if is_high:
                    return f"{act_val:.2f}", "red"  # 高于上限：红色
                elif is_low:
                    return f"{act_val:.2f}", "orange"  # 低于下限：橙色
                else:
                    return f"{act_val:.2f}", "green"  # 正常：绿色

            data_dict = {
                slot: {"flow": ("", "black"), "depth": ("", "black"), "temp": ("", "black"), "ph": ("", "black")} for
                slot in range(1, 8)}

            if "flow_2_actual" in PLC_TAGS.get("monitor", {}):
                data_dict[2]["flow"] = check_status("flow_2_actual", "flow_2_upper", "flow_2_lower")
            if "flow_4_actual" in PLC_TAGS.get("monitor", {}):
                data_dict[4]["flow"] = check_status("flow_4_actual", "flow_4_upper", "flow_4_lower")
            if "flow_5_actual" in PLC_TAGS.get("monitor", {}):
                data_dict[5]["flow"] = check_status("flow_5_actual", "flow_5_upper", "flow_5_lower")
            if "flow_7_actual" in PLC_TAGS.get("monitor", {}):
                data_dict[7]["flow"] = check_status("flow_7_actual", "flow_7_upper", "flow_7_lower")

            if "depth_1_actual" in PLC_TAGS.get("monitor", {}):
                data_dict[4]["depth"] = check_status("depth_1_actual", "depth_1_upper", "depth_1_lower")
            if "depth_6_actual" in PLC_TAGS.get("monitor", {}):
                data_dict[7]["depth"] = check_status("depth_6_actual", "depth_6_upper", "depth_6_lower")

            if "temp_7_actual" in PLC_TAGS.get("monitor", {}):
                data_dict[7]["temp"] = check_status("temp_7_actual", "temp_7_upper", "temp_7_lower")

            if "cond_2_actual" in PLC_TAGS.get("monitor", {}):
                cond_str, cond_color = check_status("cond_2_actual", "cond_2_upper", "cond_2_lower")
                if cond_str:
                    data_dict[2]["ph"] = (f"{cond_str}|", cond_color)
            if "ph_4_actual" in PLC_TAGS.get("monitor", {}):
                ph_str, ph_color = check_status("ph_4_actual", "ph_4_upper", "ph_4_lower")
                if ph_str:
                    data_dict[4]["ph"] = (f"|{ph_str}", ph_color)

            for slot in range(1, 8):
                data_dict[slot]["batch_no"] = get_str_val(f"slot{slot}_batch_no")
                data_dict[slot]["set_time"] = get_str_val(f"slot{slot}_set_time")
                data_dict[slot]["actual_time"] = get_str_val(f"slot{slot}_actual_time")
                data_dict[slot]["drum_no"] = get_str_val(f"slot{slot}_drum_no")

            self.update_data(data_dict)
            self._update_car_status_table()
        except Exception as e:
            logger.error(f"更新槽位数据异常: {e}")

    def _update_car_status_table(self):
        """更新左下角的 A 车状态表格"""
        if not state.conn:
            return
        try:
            crane_tags = PLC_TAGS.get("crane", {})
            if not self.bottom_table.item(0, 0):
                self._set_table_item(0, 0, "A")

            # 当前位置
            tag_cur = crane_tags.get("car_a_cur_pos")
            if tag_cur:
                val = str(state.conn.hget(REDIS_TABLENAME1, tag_cur["redis"]) or "").strip()
                if val not in ("None", "init", "NULL", ""):
                    self._set_table_item(0, 2, val)

            # 目标位置
            tag_target = crane_tags.get("car_a_target_pos")
            if tag_target:
                val = str(state.conn.hget(REDIS_TABLENAME1, tag_target["redis"]) or "").strip()
                if val not in ("None", "init", "NULL", ""):
                    self._set_table_item(0, 3, val)

            # 动作指令
            tag_action = crane_tags.get("car_a_action")
            if tag_action:
                val = str(state.conn.hget(REDIS_TABLENAME1, tag_action["redis"]) or "").strip()
                if val not in ("None", "init", "NULL", ""):
                    action_key = self.ACTION_MAP.get(val, "car.action.stop")
                    svalue = I18n.t(action_key)
                    self._set_table_item(0, 1, svalue)

            # 运行状态
            tag_status = crane_tags.get("car_a_status")
            if tag_status:
                val = str(state.conn.hget(REDIS_TABLENAME1, tag_status["redis"]) or "").strip()
                if val not in ("None", "init", "NULL", ""):
                    status_key = self.STATUS_MAP.get(val, "car.status.manual")
                    svalue = I18n.t(status_key)
                    if status_key == "car.status.manual":
                        self._set_table_item(0, 4, svalue, bg_color=QColor(0, 255, 0), fg_color=QColor(0, 0, 0))
                    else:
                        self._set_table_item(0, 4, svalue, bg_color=QColor(255, 255, 0), fg_color=QColor(255, 85, 255))
        except Exception as e:
            logger.error(f"更新A车状态表格异常: {e}")

    def _set_table_item(self, row, col, text, bg_color=None, fg_color=None):
        item = QTableWidgetItem(text)
        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        item.setFont(QFont("Microsoft YaHei UI", 10))
        if bg_color is not None:
            item.setBackground(bg_color)
        if fg_color is not None:
            item.setForeground(QBrush(fg_color))
        self.bottom_table.setItem(row, col, item)

    @safe_slot
    def _update_car_pos_from_redis(self):
        try:
            if not state.conn:
                return

            crane_tags = PLC_TAGS.get("crane", {})

            # 1. 读取天车位置
            tag_pos = crane_tags.get("car_a_cur_pos")
            if tag_pos:
                val_pos = state.conn.hget(REDIS_TABLENAME1, tag_pos["redis"])
                if val_pos and val_pos not in ("init", "None", "NULL", ""):
                    try:
                        slot_index = int(float(val_pos))
                        self.car_widget.set_car_position(slot_index)
                    except (ValueError, TypeError):
                        pass

            # 2. 读取动作指令
            tag_action = crane_tags.get("car_a_action")
            if tag_action:
                val_act = state.conn.hget(REDIS_TABLENAME1, tag_action["redis"])
                if val_act and val_act not in ("init", "None", "NULL", ""):
                    try:
                        action_code = int(float(val_act))

                        # 记录物理状态到 Redis
                        y_state_key = "crane_a_y_state"
                        if action_code == 1:
                            state.conn.hset(REDIS_TABLENAME1, y_state_key, "1")
                        elif action_code == 2:
                            state.conn.hset(REDIS_TABLENAME1, y_state_key, "0")

                        self.car_widget.set_car_action(action_code)
                    except (ValueError, TypeError):
                        pass

            # 3. 读取运行状态并联动天车颜色
            tag_status = crane_tags.get("car_a_status")
            if tag_status:
                val_status = state.conn.hget(REDIS_TABLENAME1, tag_status["redis"])
                if val_status and val_status not in ("init", "None", "NULL", ""):
                    try:
                        status_code = int(float(val_status))
                        self.car_widget.set_car_status(status_code)
                    except (ValueError, TypeError):
                        pass

        except Exception as e:
            logger.error(f"天车动画状态读取异常: {e}")

    def update_data(self, data_dict):
        for slot, data in data_dict.items():
            slot = int(slot)
            if slot in self.slot_labels:

                batch_no_val = str(data.get("batch_no", "")).strip()
                lbl_num = self.slot_num_labels.get(slot)
                lbl_name = self.slot_labels.get(slot)

                # 1. 顶部高亮变色
                try:
                    if batch_no_val:
                        if lbl_num:
                            lbl_num.setStyleSheet(
                                "background-color: #FFFF00; color: black; font-weight: bold; border-radius: 6px; margin: 2px;")
                        if lbl_name:
                            lbl_name.setStyleSheet(
                                "background-color: #00FF00; color: black; font-size: 16px; font-weight: bold; border-radius: 6px; margin: 2px;")
                    else:
                        if lbl_num:
                            lbl_num.setStyleSheet(
                                "background-color: #1e7b3d; color: white; font-weight: bold; border-radius: 6px; margin: 2px;")
                        if lbl_name:
                            lbl_name.setStyleSheet(
                                "background-color: #e0f2fe; color: #1e3a8a; font-size: 16px; font-weight: bold; border-radius: 6px; margin: 2px;")
                except RuntimeError:
                    pass

                # ★ 2. 极简：判断设定时间是否小于实际时间
                set_time_str = str(data.get("set_time", "")).strip()
                actual_time_str = str(data.get("actual_time", "")).strip()
                is_timeout = False

                if set_time_str and actual_time_str:
                    try:
                        # ★ 使用 float 兼容带小数点的字符串（比如 11.0）
                        if float(actual_time_str) > float(set_time_str):
                            is_timeout = True
                    except ValueError:
                        pass
                # 2. 底部格子数据更新
                def update_label(row_idx, val, color="black"):
                    try:
                        lbl = self.status_labels.get((row_idx, slot))
                        if not lbl:
                            return

                        lbl.setText(val)

                        # 没数据直接透明
                        if not str(val).strip():
                            lbl.setStyleSheet("background: transparent; color: black; font-size: 14px;")
                            return
                        bg_color = ""
                        fg_color = "#ffffff"
                        font_weight = "bold"

                        # ★ 核心逻辑：用 elif 互斥判断
                        if row_idx == 4 and is_timeout:
                            # 4号（实际时间） 且 超时：变红色
                            bg_color = "#FFFF00"
                            fg_color = "#000000"
                        elif row_idx == 4 :
                            bg_color = "#00FFFF"
                            fg_color = "#000000"
                        elif row_idx in (2, 3):
                            # 4号正常时，以及2号、3号：保持深蓝色
                            bg_color = "#1e293b"
                            fg_color = "#ffffff"
                        elif color == "red":
                            bg_color = "#FF0000"  # ★ 这里就是高报警的红色
                            fg_color = "#000000"  # ★ 这里是文字的颜色（黑字）
                        elif color == "orange":
                            bg_color = "#fbbf24"  # ★ 这里是低报警的橙色
                            fg_color = "#000000"
                        elif color == "green":
                            bg_color = "#4ade80"  # ★ 这里是正常的绿色
                            fg_color = "#000000"
                        elif color == "gray":
                            bg_color = "#e2e8f0"  # ★ 这里是无效数据的灰色
                            fg_color = "#475569"
                        if bg_color:
                            lbl.setStyleSheet(f"""
                                QLabel {{
                                    background-color: {bg_color};
                                    color: {fg_color};
                                    font-weight: {font_weight};
                                    font-size: 14px;
                                    border-radius: 6px;
                                    margin: 2px;
                                }}
                            """)
                        else:
                            # 纯黑字
                            lbl.setStyleSheet("background: transparent; color: black; font-size: 14px;")
                    except RuntimeError:
                        # 控件已被销毁，直接跳过
                        pass

                # 依次更新各个格子的数据
                update_label(2, data.get("batch_no", ""))
                update_label(3, set_time_str)
                # ★ 将超时结果传给实际时间（第4行）
                update_label(4, actual_time_str)
                flow_val, flow_color = data.get("flow", ("", "none"))
                update_label(5, flow_val, flow_color)
                depth_val, depth_color = data.get("depth", ("", "none"))
                update_label(6, depth_val, depth_color)

                temp_val, temp_color = data.get("temp", ("", "none"))
                update_label(7, temp_val, temp_color)

                ph_val, ph_color = data.get("ph", ("", "none"))
                update_label(8, ph_val, ph_color)

                update_label(9, data.get("drum_no", ""))

    @safe_slot
    def _refresh(self, lang=None):
        for lbl in self.header_labels:
            lbl.setText(I18n.t(lbl.property("i18n_key"), lbl.text()))
        for col, lbl in self.slot_labels.items():
            lbl.setText(I18n.t(f"slot.{col}", self.SLOT_NAMES.get(col, f"{col}#槽")))
        if hasattr(self, 'lbl_car_pos_title'):
            self.lbl_car_pos_title.setText(I18n.t("monitor.car_pos_title", "天车位置"))
        self.table_alarm.setHorizontalHeaderLabels(
            [I18n.t("monitor.alarm_seq", "No."), I18n.t("monitor.alarm_time", "Time"),
             I18n.t("monitor.alarm_msg", "Message")])

        self.bottom_table.setHorizontalHeaderLabels([
            I18n.t("car.table_car", "吊车"),
            I18n.t("car.table_action", "动作指令"),
            I18n.t("car.table_cur_pos", "当前位置"),
            I18n.t("car.table_target_pos", "目标位置"),
            I18n.t("car.table_status", "运行状态")
        ])

        self._update_slot_data_from_redis()

    def on_leave(self):
        if hasattr(self, 'update_timer') and self.update_timer.isActive():
            self.update_timer.stop()
        if hasattr(self, 'alarm_timer') and self.alarm_timer.isActive():
            self.alarm_timer.stop()
        if hasattr(self, 'slot_timer') and self.slot_timer.isActive():
            self.slot_timer.stop()

    def on_enter(self):
        if hasattr(self, 'update_timer') and not self.update_timer.isActive():
            self.update_timer.start(500)
        if not getattr(self, 'is_alarm_paused', False):
            if hasattr(self, 'alarm_timer') and not self.alarm_timer.isActive():
                self.alarm_timer.start(2000)
            self._trigger_alarm_query()
        if hasattr(self, 'slot_timer') and not self.slot_timer.isActive():
            self.slot_timer.start(1000)

# ============================================================
# 页面 8：用户管理 / 权限 / MES / 等
# ============================================================
class UserManagePage(BasePage):
    title_key = "page.user_manage"

    def setup_ui(self):
        self.user_manager = User()
        self._build_layout()
        self._bind_events()
        I18n.on_changed(self._refresh)
        self._refresh()

    def _build_layout(self):
        old_layout = self.layout()
        if old_layout is not None:
            QWidget().setLayout(old_layout)
            old_layout.deleteLater()

        main = QVBoxLayout(self)
        main.setContentsMargins(20, 20, 20, 20)
        main.setSpacing(16)
        top = QHBoxLayout()
        self.input_search = QLineEdit()
        self.input_search.setFixedWidth(200)
        self.btn_search = QPushButton()
        self.btn_add = QPushButton()
        self.btn_edit = QPushButton()
        self.btn_del = QPushButton()
        top.addWidget(self.input_search)
        top.addWidget(self.btn_search)
        top.addSpacing(20)
        top.addWidget(self.btn_add)
        top.addWidget(self.btn_edit)
        top.addWidget(self.btn_del)
        top.addStretch(1)
        frame = QFrame()
        frame.setObjectName("panel_frame")
        frame.setLayout(top)
        main.addWidget(frame)

        self.table = QTableWidget()
        self.table.setColumnCount(7)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setStretchLastSection(True)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        main.addWidget(self.table, 1)

    def _bind_events(self):
        self.btn_search.clicked.connect(self.load_data)
        self.input_search.returnPressed.connect(self.load_data)
        self.btn_del.clicked.connect(self._on_delete)
        self.btn_add.clicked.connect(self._on_add)
        self.btn_edit.clicked.connect(self._on_edit)

    @safe_slot
    def load_data(self, *args):
        keyword = self.input_search.text().strip()
        rows = self.user_manager.query_user(Akeyword=keyword)
        if not rows:
            self.table.setRowCount(0)
            return

        current_role = state.hget("current_user", "role", "").strip()
        if current_role not in SUPER_ROLES:
            # 非管理员，不能看到管理员账号
            rows = [r for r in rows if r.get("role_name") not in SUPER_ROLES]

        self.table.setRowCount(0)
        if not rows:
            return

        self.table.setRowCount(len(rows))
        for r, user in enumerate(rows):
            self.table.setItem(r, 0, QTableWidgetItem(str(user["ID"])))
            self.table.setItem(r, 1, QTableWidgetItem(user["name"]))
            self.table.setItem(r, 2, QTableWidgetItem(user["work_number"]))
            self.table.setItem(r, 3, QTableWidgetItem(user["department"]))
            self.table.setItem(r, 4, QTableWidgetItem(I18n.t(user["role_name"], user["role_name"])))
            raw_status = user.get("user_status")
            if str(raw_status) == "1" or raw_status is True:
                status_str = I18n.t("user.status_ok", "正常")
            else:
                status_str = I18n.t("user.status_off", "禁用")
            self.table.setItem(r, 5, QTableWidgetItem(status_str))
            c_time = user.get("create_time")
            if isinstance(c_time, str):
                time_str = c_time[:19]
            elif c_time:
                time_str = c_time.strftime("%Y-%m-%d %H:%M:%S")
            else:
                time_str = ""
            self.table.setItem(r, 6, QTableWidgetItem(time_str))

    def _get_delete_user_detail(self, *args):
        selected_items = self.table.selectionModel().selectedRows()
        if not selected_items:
            return "尝试删除但未选中数据"
        names = [self.table.item(idx.row(), 1).text() for idx in selected_items]
        return f"删除用户: {', '.join(names)}"

    def on_enter(self):
        self.apply_button_permissions({
            self.btn_add: "user_manage.btn_add",
            self.btn_edit: "user_manage.btn_edit",
            self.btn_del: "user_manage.btn_del",
        })
        self.input_search.clear()  # 顺便把搜索框也清空
        self.load_data()

    @safe_slot
    @record_operation("删除用户", detail_builder=_get_delete_user_detail)
    def _on_delete(self, *args):
        selected_items = self.table.selectionModel().selectedRows()
        if not selected_items:
            QMessageBox.warning(self, I18n.t("msg.warning", "提示"),
                                I18n.t("msg.select_data_first", "请先选中数据！"))
            return False
        ids = [int(self.table.item(idx.row(), 0).text()) for idx in selected_items]
        reply = QMessageBox.question(self, I18n.t("msg.confirm_title", "确认"),
                                     I18n.t("msg.confirm_delete_users",
                                            "确定删除 {n} 个用户吗？").format(n=len(ids)))
        if reply == QMessageBox.StandardButton.Yes:
            success = sum(1 for uid in ids if self.user_manager.delete_user(uid))
            QMessageBox.information(self, I18n.t("msg.complete", "完成"),
                                    I18n.t("msg.deleted_n", "删除 {n} 条数据！").format(n=success))
            self.load_data()
            return True
        return False

    @safe_slot
    def _on_add(self, *args):
        if UserEditDialog(self).exec() == QDialog.DialogCode.Accepted:
            self.load_data()

    @safe_slot
    def _on_edit(self, *args):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, I18n.t("msg.warning", "提示"),
                                I18n.t("msg.select_row_first", "请先选中一行！"))
            return
        if UserEditDialog(self, user_id=int(self.table.item(row, 0).text())).exec() == QDialog.DialogCode.Accepted:
            self.load_data()

    @safe_slot
    def _refresh(self, lang=None):
        self.input_search.setPlaceholderText(I18n.t("user.search_ph", "按姓名模糊搜索..."))
        self.btn_search.setText(I18n.t("user.btn_search", "查询"))
        self.btn_add.setText(I18n.t("user.btn_add", "新增"))
        self.btn_edit.setText(I18n.t("user.btn_edit", "修改"))
        self.btn_del.setText(I18n.t("user.btn_del", "删除"))
        self.table.setHorizontalHeaderLabels([I18n.t("user.col_id", "ID"), I18n.t("user.col_name", "姓名"), I18n.t("user.col_workno", "工号"), I18n.t("user.col_dept", "部门"), I18n.t("user.col_role", "角色"), I18n.t("user.col_status", "状态"), I18n.t("user.col_time", "创建时间")])
        self.load_data()


class PermissionPage(BasePage):
    title_key = "page.perm_manage"

    def setup_ui(self):
        self.perm_manager = RolePermission()
        self._build_layout()
        I18n.on_changed(self._refresh)
        self._refresh()

    def _build_layout(self):
        old_layout = self.layout()
        if old_layout is not None:
            QWidget().setLayout(old_layout)
            old_layout.deleteLater()

        main = QHBoxLayout(self)
        main.setContentsMargins(20, 20, 20, 20)
        main.setSpacing(20)

        left_layout = QVBoxLayout()
        self.lbl_role = QLabel()
        self.lbl_role.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.list_roles = QListWidget()
        self.list_roles.currentItemChanged.connect(self._on_role_changed)
        left_layout.addWidget(self.lbl_role)
        left_layout.addWidget(self.list_roles)

        right_layout = QVBoxLayout()
        self.tree_perms = QTreeWidget()
        self.tree_perms.setHeaderHidden(True)
        self.tree_perms.itemChanged.connect(self._on_item_changed)
        self.btn_save = QPushButton()
        self.btn_save.setObjectName("primaryBtn")
        self.btn_save.clicked.connect(self._save_permissions)
        right_layout.addWidget(self.tree_perms)
        right_layout.addWidget(self.btn_save)

        main.addLayout(left_layout, 1)
        main.addLayout(right_layout, 3)

    def _build_tree(self):
        from businessclass_lx import MenuRepo
        self.tree_perms.clear()

        menu_tree = MenuRepo.get_menu_tree()

        for group_key, pages in menu_tree:
            group_item = QTreeWidgetItem(self.tree_perms)
            group_item.setText(0, I18n.t(group_key, group_key))
            group_item.setFlags(group_item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            group_item.setCheckState(0, Qt.CheckState.Unchecked)

            for display_key, page_key in pages:
                page_item = QTreeWidgetItem(group_item)
                page_item.setText(0, I18n.t(display_key, display_key))
                page_item.setData(0, Qt.ItemDataRole.UserRole, page_key)
                page_item.setFlags(page_item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                page_item.setCheckState(0, Qt.CheckState.Unchecked)

                for btn_display_key, btn_perm_key in MenuRepo.get_buttons_by_page(page_key):
                    btn_item = QTreeWidgetItem(page_item)
                    btn_item.setText(0, I18n.t(btn_display_key, btn_display_key))
                    btn_item.setData(0, Qt.ItemDataRole.UserRole, btn_perm_key)
                    btn_item.setFlags(btn_item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    btn_item.setCheckState(0, Qt.CheckState.Unchecked)

    @safe_slot
    def _refresh(self, lang=None):
        if not hasattr(self, 'list_roles'):
            return

        if self.list_roles.currentItem():
            current_role_data = self.list_roles.currentItem().data(Qt.ItemDataRole.UserRole)
        else:
            current_role_data = None

        self.list_roles.blockSignals(True)
        self.tree_perms.blockSignals(True)
        try:
            self.lbl_role.setText(I18n.t("perm.role_list", "角色列表"))
            self.btn_save.setText(I18n.t("perm.btn_save", "保存配置"))
            self.list_roles.clear()

            from config.menu import ROLES
            for role in ROLES:
                item = QListWidgetItem(I18n.t(role, role))
                item.setData(Qt.ItemDataRole.UserRole, role)
                self.list_roles.addItem(item)
                if role == current_role_data:
                    self.list_roles.setCurrentItem(item)

            self._build_tree()
        finally:
            self.list_roles.blockSignals(False)
            self.tree_perms.blockSignals(False)

        if self.list_roles.currentItem():
            self._on_role_changed(self.list_roles.currentItem(), None)

    def _on_item_changed(self, item, column):
        """
        父子独立。唯一联动：勾 group 节点时批量勾/取消子 page（不碰 btn）。
        """
        key = item.data(0, Qt.ItemDataRole.UserRole)

        if key is None and item.childCount() > 0:
            # 这是 group 节点：批量勾/取消子 page
            cs = item.checkState(0)
            if cs in (Qt.CheckState.Checked, Qt.CheckState.Unchecked):
                self.tree_perms.blockSignals(True)
                try:
                    for i in range(item.childCount()):
                        item.child(i).setCheckState(0, cs)
                finally:
                    self.tree_perms.blockSignals(False)

        # 更新 group 聚合显示（只影响视觉，不影响保存）
        self._refresh_group_state()

    def _refresh_group_state(self):
        """group 节点根据子 page 聚合显示；page / btn 状态不动。"""
        self.tree_perms.blockSignals(True)
        try:
            for i in range(self.tree_perms.topLevelItemCount()):
                group = self.tree_perms.topLevelItem(i)
                total = group.childCount()
                if total == 0:
                    continue
                checked = sum(
                    1 for j in range(total)
                    if group.child(j).checkState(0) == Qt.CheckState.Checked
                )
                if checked == total:
                    group.setCheckState(0, Qt.CheckState.Checked)
                elif checked > 0:
                    group.setCheckState(0, Qt.CheckState.PartiallyChecked)
                else:
                    group.setCheckState(0, Qt.CheckState.Unchecked)
        finally:
            self.tree_perms.blockSignals(False)

    def _on_role_changed(self, current, previous):
        from config.menu import SUPER_ROLES
        if not current:
            return

        role_name = current.data(Qt.ItemDataRole.UserRole)
        self.tree_perms.blockSignals(True)
        try:
            allowed_keys = set(self.perm_manager.get_permissions(role_name) or [])
            is_super = ("admin" in role_name.lower()) or (role_name in SUPER_ROLES)

            def apply_state(item):
                key = item.data(0, Qt.ItemDataRole.UserRole)
                if is_super:
                    item.setCheckState(0, Qt.CheckState.Checked)
                elif key:
                    # page 和 btn 都按"key 是否在 allowed_keys"独立判断
                    item.setCheckState(
                        0,
                        Qt.CheckState.Checked if key in allowed_keys
                        else Qt.CheckState.Unchecked,
                    )
                else:
                    # group 节点无 key，先置 Unchecked，稍后聚合
                    item.setCheckState(0, Qt.CheckState.Unchecked)
                for i in range(item.childCount()):
                    apply_state(item.child(i))

            for i in range(self.tree_perms.topLevelItemCount()):
                apply_state(self.tree_perms.topLevelItem(i))
        finally:
            self.tree_perms.blockSignals(False)

        # 聚合 group 显示
        self._refresh_group_state()

    @safe_slot
    @record_operation("修改角色权限")
    def _save_permissions(self, *args):
        from config.menu import SUPER_ROLES
        current_item = self.list_roles.currentItem()
        if not current_item:
            return False

        role_name = current_item.data(Qt.ItemDataRole.UserRole)
        if "admin" in role_name.lower() or role_name in SUPER_ROLES:
            QMessageBox.information(self, I18n.t("msg.warning", "提示"),
                                    I18n.t("msg.admin_all_perm", "该角色拥有所有权限，无需保存。"))
            return False

        allowed_keys = []

        # 收集所有 Checked 且有 UserRole 的节点（page 和 btn 都收，group 不收）
        def collect_checked(item):
            key = item.data(0, Qt.ItemDataRole.UserRole)
            if key and item.checkState(0) == Qt.CheckState.Checked:
                if key not in allowed_keys:
                    allowed_keys.append(key)
            for i in range(item.childCount()):
                collect_checked(item.child(i))

        for i in range(self.tree_perms.topLevelItemCount()):
            collect_checked(self.tree_perms.topLevelItem(i))

        if not allowed_keys:
            QMessageBox.warning(self, I18n.t("msg.warn_title", "警告"),
                                I18n.t("msg.perm_empty", "不能保存空权限！"))
            return False

        if self.perm_manager.save_permissions(role_name, allowed_keys):
            QMessageBox.information(self, I18n.t("msg.success", "成功"),
                                    I18n.t("msg.perm_saved",
                                           "角色【{role}】权限已保存！").format(role=role_name))
            return True
        return False


class UserEditDialog(QDialog):
    def __init__(self, parent=None, user_id=None, is_register=False):
        super().__init__(parent)
        self.user_id = user_id
        self.is_register = is_register
        self.user_manager = User()
        from config.menu import ROLE_LEVELS
        self.curr_user = state.hget("current_user", "username", "").strip()
        self.curr_role = state.hget("current_user", "role", "").strip()
        self.curr_level = ROLE_LEVELS.get(self.curr_role, 99)
        self.setFixedSize(360, 450)
        self.setStyleSheet("QDialog { background-color: #ffffff; }")
        self.old_data = None
        self._build_ui()
        if self.user_id:
            self._load_user_data()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)
        if self.is_register:
            title = I18n.t("user.register_title", "用户注册")
        elif self.user_id:
            title = I18n.t("user.edit_mod", "修改用户")
        else:
            title = I18n.t("user.edit_add", "新增用户")
        self.setWindowTitle(title)

        self.input_name = QLineEdit()
        self.input_name.setPlaceholderText(I18n.t("user.ph_name", "请输入姓名"))
        self.input_name.setFixedHeight(35)
        self.input_workno = QLineEdit()
        self.input_workno.setPlaceholderText(I18n.t("user.ph_workno", "请输入工号 (唯一)"))
        self.input_workno.setFixedHeight(35)
        if self.user_id:
            self.input_workno.setReadOnly(True)
        self.input_dept = QLineEdit()
        self.input_dept.setPlaceholderText(I18n.t("user.ph_dept", "请输入部门"))
        self.input_dept.setFixedHeight(35)
        self.combo_role = QComboBox()
        from config.menu import ROLES, ROLE_LEVELS
        for role in ROLES:
            role_level = ROLE_LEVELS.get(role, 99)
            if self.curr_user.lower() == "admin" or role_level >= self.curr_level:
                self.combo_role.addItem(I18n.t(role, role), role)
        self.combo_role.setFixedHeight(35)
        if self.is_register:
            self.combo_role.setCurrentText(I18n.t("操作员", "操作员"))
            self.combo_role.setEnabled(False)

        self.input_pwd = QLineEdit()
        if not self.user_id:
            self.input_pwd.setPlaceholderText(I18n.t("user.ph_pwd_add", "请输入密码"))
        else:
            self.input_pwd.setPlaceholderText(I18n.t("user.ph_pwd_edit", "不填则不修改密码"))
        self.input_pwd.setEchoMode(QLineEdit.EchoMode.Password)
        self.input_pwd.setFixedHeight(35)

        for lbl_txt, w in [("user.label_name", self.input_name), ("user.label_workno", self.input_workno), ("user.label_dept", self.input_dept), ("user.label_role", self.combo_role), ("user.label_pwd", self.input_pwd)]:
            layout.addWidget(QLabel(I18n.t(lbl_txt, "")))
            layout.addWidget(w)

        layout.addSpacing(10)
        btns = QHBoxLayout()
        if self.is_register:
            btn_ok_text = I18n.t("user.btn_register", "注 册")
        else:
            btn_ok_text = I18n.t("user.btm_save", "保 存")
        btn_ok = QPushButton(btn_ok_text)
        btn_ok.setObjectName("primaryBtn")
        btn_ok.setFixedHeight(38)
        btn_ok.clicked.connect(self._save)
        btn_cancel = QPushButton(I18n.t("user.btm_cancel", "取 消"))
        btn_cancel.setFixedHeight(38)
        btn_cancel.clicked.connect(self.reject)
        btns.addWidget(btn_cancel)
        btns.addWidget(btn_ok)
        layout.addLayout(btns)

    def _load_user_data(self):
        for u in self.user_manager.query_user():
            if u["ID"] == self.user_id:
                self.old_data = u
                self.input_name.setText(u["name"])
                self.input_workno.setText(u["work_number"])
                self.input_dept.setText(u["department"])
                for i in range(self.combo_role.count()):
                    if self.combo_role.itemData(i) == u["role_name"]:
                        self.combo_role.setCurrentIndex(i)
                        break
                break

    def _get_user_edit_detail(self, *args):
        name = self.input_name.text().strip()
        dept = self.input_dept.text().strip()
        role = self.combo_role.currentData()
        pwd = self.input_pwd.text().strip()

        if not self.user_id:
            new_str = f"姓名:{name}, 工号:{self.input_workno.text()}, 部门:{dept}, 角色:{role}"
            return ("[新增]", new_str)

        if not self.old_data:
            return ("[未知]", "[未知]")

        changes_old = []
        changes_new = []

        if name != self.old_data["name"]:
            changes_old.append(f"姓名:{self.old_data['name']}")
            changes_new.append(f"姓名:{name}")
        if dept != self.old_data["department"]:
            changes_old.append(f"部门:{self.old_data['department']}")
            changes_new.append(f"部门:{dept}")
        if role != self.old_data["role_name"]:
            changes_old.append(f"角色:{self.old_data['role_name']}")
            changes_new.append(f"角色:{role}")
        if pwd:
            changes_old.append("密码:[隐藏]")
            changes_new.append("密码:[已重置]")

        if not changes_old:
            return ("未发生字段变更", "未发生字段变更")

        return ("; ".join(changes_old), "; ".join(changes_new))

    @record_operation("用户管理", detail_builder=_get_user_edit_detail)
    def _save(self, *args):
        from config.menu import ROLE_LEVELS
        name = self.input_name.text().strip()
        workno = self.input_workno.text().strip()
        dept = self.input_dept.text().strip()
        pwd = self.input_pwd.text().strip()
        if self.is_register:
            role = "操作员"
        else:
            role = self.combo_role.currentData()

        if not name or not workno:
            QMessageBox.warning(self, I18n.t("msg.warning", "提示"),
                                I18n.t("msg.user_name_workno_empty", "姓名和工号不能为空！"))
            return False
        if self.is_register and (name.lower() == "admin" or workno.lower() == "admin"):
            QMessageBox.warning(self, I18n.t("msg.prohibit_register", "禁止注册"),
                                I18n.t("msg.cannot_register_admin", "不能注册 admin 账号！"))
            return False

        target_level = ROLE_LEVELS.get(role, 99)
        if not self.is_register and target_level < self.curr_level:
            QMessageBox.critical(self, I18n.t("msg.reject_op", "拒绝操作"),
                                 I18n.t("msg.role_level_insufficient",
                                        "您的角色级别不足以分配【{role}】！").format(role=role))
            return False

        if role == "系统管理员" and any(u["role_name"] == "系统管理员" and u["ID"] != self.user_id for u in self.user_manager.query_user()):
            QMessageBox.warning(self, I18n.t("msg.reject_op", "拒绝操作"),
                                I18n.t("msg.admin_exists", "系统中已存在系统管理员，系统管理员全系统唯一！"))
            return False

        if self.user_id:
            update_data = {"name": name, "department": dept, "role_name": role}
            if pwd:
                update_data["password"] = _PH.hash(pwd)
            if self.user_manager.update_user(self.user_id, update_data):
                self.accept()
                return True
            else:
                QMessageBox.critical(self, I18n.t("msg.error", "失败"),
                                     I18n.t("msg.update_failed", "修改失败！"))
                return False
        else:
            if not pwd:
                QMessageBox.warning(self, I18n.t("msg.warning", "提示"),
                                    I18n.t("msg.pwd_empty", "密码不能为空！"))
                return False
            if self.user_manager.add_user(name, workno, dept, role, _PH.hash(pwd), user_status=1):
                QMessageBox.information(self, I18n.t("login.msg_reg_title", "注册成功"),
                                        I18n.t("login.msg_reg_ok", "账号注册成功，请直接登录！"))
                self._load_user_data()
                self.accept()
                return True
            else:
                QMessageBox.critical(self, I18n.t("msg.error", "失败"),
                                     I18n.t("msg.register_failed", "注册失败，工号或姓名可能已存在！"))
                return False


class MesConnectThread(QThread):
    sig_finished = pyqtSignal(bool, str, str, str)
    def __init__(self, url, eqpno):
        super().__init__()
        self.url = url
        self.eqpno = eqpno

    @debug_thread
    def run(self):
        from businessclass_lx import MesService
        success, res, code, msg = MesService.connect_mes(self.url, self.eqpno)
        self.sig_finished.emit(success, res, code, msg)


class MesConfigPage(BasePage):
    title_key = "page.mes_config"
    def setup_ui(self):
        self.mes_thread = None
        self._build_layout()
        I18n.on_changed(self._refresh)
        self._refresh()

    def _build_layout(self):
        old_layout = self.layout()
        if old_layout is not None:
            QWidget().setLayout(old_layout)
            old_layout.deleteLater()

        main = QVBoxLayout(self)
        main.setContentsMargins(30, 30, 30, 30)
        main.setSpacing(20)
        top_layout = QHBoxLayout()
        top_layout.setSpacing(20)
        self.btn_mes_online = QPushButton()
        self.btn_mes_online.setFixedSize(120, 35)
        self.btn_mes_online.setObjectName("primaryBtn")
        self.btn_mes_online.clicked.connect(self._on_mes_online)
        self.btn_mes_offline = QPushButton()
        self.btn_mes_offline.setFixedSize(120, 35)
        self.btn_mes_offline.setObjectName("dangerBtn")
        self.btn_mes_offline.clicked.connect(self._on_mes_offline)
        top_layout.addStretch(1)
        top_layout.addWidget(self.btn_mes_online)
        top_layout.addWidget(self.btn_mes_offline)
        top_layout.addStretch(1)
        main.addLayout(top_layout)

        form_layout = QGridLayout()
        form_layout.setSpacing(15)
        form_layout.setColumnStretch(1, 1)
        self.inputs = {}
        fields = [("label_url", "input_url"), ("label_eqpno", "input_eqpno"), ("label_logpath", "input_logpath"), ("label_interval", "input_interval"), ("label_recipe", "input_recipe"), ("label_use", "input_use")]
        self.form_labels = []
        for row_idx, (lbl_key, inp_name) in enumerate(fields):
            lbl = QLabel()
            lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            lbl.setFixedWidth(160)
            inp = QLineEdit()
            inp.setFixedHeight(35)
            form_layout.addWidget(lbl, row_idx, 0)
            form_layout.addWidget(inp, row_idx, 1, 1, 2)
            lbl.setProperty("i18n_key", f"mes.{lbl_key}")
            self.inputs[inp_name] = inp
            self.form_labels.append(lbl)

        btn_layout = QHBoxLayout()
        self.btn_save = QPushButton()
        self.btn_save.setFixedSize(100, 35)
        self.btn_save.setObjectName("primaryBtn")
        self.btn_save.clicked.connect(self._on_save)
        btn_layout.addStretch(1)
        btn_layout.addWidget(self.btn_save)
        form_layout.addLayout(btn_layout, len(fields), 1, 1, 2)
        main.addLayout(form_layout)
        main.addSpacing(20)

        result_layout = QGridLayout()
        result_layout.setSpacing(15)
        self.lbl_result = QLabel()
        self.lbl_result.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.lbl_result.setFixedWidth(160)
        self.input_result = QLineEdit()
        self.input_result.setReadOnly(True)
        self.input_result.setFixedHeight(35)
        self.input_result.setStyleSheet("background-color: #f8fafc; color: #333;")
        self.lbl_result.setProperty("i18n_key", "mes.label_result")
        self.lbl_resultcode = QLabel()
        self.lbl_resultcode.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.lbl_resultcode.setFixedWidth(160)
        self.input_resultcode = QLineEdit()
        self.input_resultcode.setReadOnly(True)
        self.input_resultcode.setFixedHeight(35)
        self.input_resultcode.setStyleSheet("background-color: #f8fafc; color: #333;")
        self.lbl_resultcode.setProperty("i18n_key", "mes.label_resultcode")
        self.lbl_resultmsg = QLabel()
        self.lbl_resultmsg.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.lbl_resultmsg.setFixedWidth(160)
        self.input_resultmsg = QLineEdit()
        self.input_resultmsg.setReadOnly(True)
        self.input_resultmsg.setFixedHeight(35)
        self.input_resultmsg.setStyleSheet("background-color: #f8fafc; color: #333;")
        self.lbl_resultmsg.setProperty("i18n_key", "mes.label_resultmsg")

        result_layout.addWidget(self.lbl_result, 0, 0)
        result_layout.addWidget(self.input_result, 0, 1)
        result_layout.addWidget(self.lbl_resultcode, 1, 0)
        result_layout.addWidget(self.input_resultcode, 1, 1)
        result_layout.addWidget(self.lbl_resultmsg, 2, 0)
        result_layout.addWidget(self.input_resultmsg, 2, 1)
        main.addLayout(result_layout)
        main.addStretch(1)

    def _set_online_color(self, is_online: bool):
        if is_online:
            self.btn_mes_online.setStyleSheet("background-color: #22c55e; color: white; font-weight: bold; border-radius: 4px;")
            self.btn_mes_online.setText(I18n.t("mes.status_online", "MES：在线"))
        else:
            self.btn_mes_online.setStyleSheet("")
            self.btn_mes_online.setText(I18n.t("mes.btn_online", "MES上线"))

    @safe_slot
    def _refresh(self, lang=None):
        self.btn_mes_offline.setText(I18n.t("mes.btn_offline", "MES离线"))
        self.btn_save.setText(I18n.t("mes.btn_save", "保存"))
        if not self.mes_thread or not self.mes_thread.isRunning():
            if state.hget("mes_status", "status", "offline") == "online":
                self._set_online_color(True)
            else:
                self.btn_mes_online.setText(I18n.t("mes.btn_online", "MES上线"))
        for lbl in self.form_labels:
            lbl.setText(I18n.t(lbl.property("i18n_key"), lbl.text()))
        self.lbl_result.setText(I18n.t("mes.label_result", "Result:"))
        self.lbl_resultcode.setText(I18n.t("mes.label_resultcode", "ResultCode:"))
        self.lbl_resultmsg.setText(I18n.t("mes.label_resultmsg", "ResultMessage:"))

    @safe_slot
    def on_enter(self):
        self.apply_button_permissions({
            self.btn_mes_online: "mes.online",
            self.btn_mes_offline: "mes.offline",
            self.btn_save: "mes.save"
        })
        self._load_config()
        if str(state.hget("mes_status", "status", "offline")).strip().lower() == "online":
            self._set_online_color(True)
            self.input_result.setText("success")
            self.input_resultcode.setText("200")
            self.input_resultmsg.setText(I18n.t("mes.status_online", "MES：在线"))
        else:
            self._set_online_color(False)
            self.input_result.setText("Offline")
            self.input_resultcode.setText("200")
            self.input_resultmsg.setText(I18n.t("mes.msg_offline", "MES 已离线"))

    def _load_config(self):
        data = MesConfig().get_config()
        if data:
            self.inputs["input_url"].setText(str(data.get("mes_url") or ""))
            self.inputs["input_eqpno"].setText(str(data.get("eqpno") or ""))
            self.inputs["input_logpath"].setText(str(data.get("log_path") or ""))
            self.inputs["input_interval"].setText(str(data.get("eqp_refresh_interval") or ""))
            self.inputs["input_recipe"].setText(str(data.get("recipeid_codename") or ""))
            self.inputs["input_use"].setText(str(data.get("mes_use") or ""))

    def _get_mes_log_detail(self, *args):
        old_data = MesConfig().get_config()
        old_str = "无"
        if old_data:
            old_str = f"URL:{old_data.get('mes_url','')}, EQPNO:{old_data.get('eqpno','')}"
        new_str = f"URL:{self.inputs['input_url'].text().strip()}, EQPNO:{self.inputs['input_eqpno'].text().strip()}"
        return (old_str, new_str)

    @safe_slot
    @require_permission("mes.save", "保存MES配置")
    @record_operation("保存MES配置", detail_builder=_get_mes_log_detail)
    def _on_save(self, *args):
        update_data = {"mes_url": self.inputs["input_url"].text().strip(), "eqpno": self.inputs["input_eqpno"].text().strip(), "log_path": self.inputs["input_logpath"].text().strip(), "eqp_refresh_interval": self.inputs["input_interval"].text().strip(), "recipeid_codename": self.inputs["input_recipe"].text().strip(), "mes_use": self.inputs["input_use"].text().strip()}
        if MesConfig().update_config(update_data):
            if state.hget("mes_status", "status", "offline") == "online":
                state.hset("mes_status", "url", update_data["mes_url"])
                state.hset("mes_status", "eqpno", update_data["eqpno"])
                state.hset("mes_status", "interval", update_data["eqp_refresh_interval"])
            QMessageBox.information(self, I18n.t("msg.success", "成功"),
                                        I18n.t("msg.mes_config_saved", "MES配置已成功保存到数据库！"))
            return True
        else:
            QMessageBox.critical(self, I18n.t("msg.error", "失败"),
                                 I18n.t("msg.mes_config_save_fail", "MES配置保存失败，请查看日志！"))
            return False

    @safe_slot
    @require_permission("mes.online", "MES上线")
    @record_operation("MES上线")
    def _on_mes_online(self, *args):
        if str(state.hget("mes_status", "status", "offline")).strip().lower() == "online":
            QMessageBox.information(self, I18n.t("msg.warning", "提示"),
                                    I18n.t("msg.mes_already_online", "MES 当前已在线，无需重复上线。"))
            return False
        if self.mes_thread and self.mes_thread.isRunning():
            return False
        url = self.inputs["input_url"].text().strip()
        eqpno = self.inputs["input_eqpno"].text().strip()
        if not url or not eqpno:
            QMessageBox.warning(self, I18n.t("msg.warning", "提示"), I18n.t("mes.msg_empty", "URL 或 EQPNO 不能为空"))
            return False
        state.hset("mes_status", "auto_reconnect", "true")
        self.btn_mes_online.setEnabled(False)
        self.btn_mes_online.setStyleSheet("")
        self.btn_mes_online.setText(I18n.t("mes.btn_connecting", "连接中..."))
        self.input_result.setText("")
        self.input_resultcode.setText("")
        self.input_resultmsg.setText("")
        self.mes_thread = MesConnectThread(url, eqpno)
        self.mes_thread.sig_finished.connect(self._on_mes_connect_finished)
        self.mes_thread.start()
        return True

    @safe_slot
    def _on_mes_connect_finished(self, success, result, code, msg):
        self.btn_mes_online.setEnabled(True)
        self.input_result.setText(result)
        self.input_resultcode.setText(code)
        self.input_resultmsg.setText(msg)
        if success:
            self._set_online_color(True)
            state.hset("mes_status", "status", "online")
            state.hset("mes_status", "offline_reason", "")
            state.hset("mes_status", "url", self.inputs["input_url"].text().strip())
            state.hset("mes_status", "eqpno", self.inputs["input_eqpno"].text().strip())
            state.hset("mes_status", "interval", self.inputs["input_interval"].text().strip())
            QMessageBox.information(self, I18n.t("msg.success", "成功"), I18n.t("mes.msg_online_ok", "MES 上线成功！"))
        else:
            self._set_online_color(False)
            state.hset("mes_status", "status", "offline")
            QMessageBox.critical(self, I18n.t("msg.error", "失败"), f"{I18n.t('mes.msg_online_fail', 'MES 上线失败')}\n{msg}")
        if self.mes_thread:
            self.mes_thread.deleteLater()
            self.mes_thread = None

    @safe_slot
    @require_permission("mes.offline", "MES离线")
    @record_operation("MES离线")
    def _on_mes_offline(self, *args):
        state.hset("mes_status", "status", "offline")
        state.hset("mes_status", "auto_reconnect", "false")
        state.hset("mes_status", "offline_reason", "manual")
        self._set_online_color(False)
        self.input_result.setText("Offline")
        self.input_resultcode.setText("200")
        self.input_resultmsg.setText(I18n.t("mes.msg_offline", "MES 已离线"))
        return True


class DepthPage(BasePage):
    title_key = "page.depth"
    SLOTS = ("4", "7")
    ROWS = ("upper", "actual", "lower")

    ACTUAL_MAP = {"4": "depth_1_actual", "7": "depth_6_actual"}
    UPPER_MAP = {"4": "depth_1_upper", "7": "depth_6_upper"}
    LOWER_MAP = {"4": "depth_1_lower", "7": "depth_6_lower"}

    def setup_ui(self):
        self.ui = DepthUi()
        self.ui.setupUi(self)
        self._build_layout()
        self._bind_events()

        I18n.on_changed(self._refresh)
        self._refresh()

        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self._update_realtime_data)

    def _build_layout(self):
        u = self.ui
        ghost_names = ["label_unit_title", "label_row_upper", "label_row_actual", "label_row_lower",
                       "label_col_slot4", "label_col_slot7"]
        for name in ghost_names:
            w = getattr(u, name, None)
            if w:
                w.hide()
                w.deleteLater()

        old = self.layout()
        if old is not None:
            QWidget().setLayout(old)
            old.deleteLater()

        main = QVBoxLayout(self)
        main.setContentsMargins(30, 20, 30, 30)
        main.setSpacing(20)

        grid_layout = QGridLayout()
        grid_layout.setSpacing(20)

        for i, slot in enumerate(self.SLOTS):
            card = self._make_card(slot)
            row = i // 2
            col = i % 2
            grid_layout.addWidget(card, row, col)

        main.addLayout(grid_layout)
        main.addStretch(1)

        bottom_layout = QHBoxLayout()
        bottom_layout.addStretch(1)
        self.btn_back = self.make_back_button(
            target="monitor",
            text=I18n.t("btn.back", "< 返回生产记录"),
        )
        bottom_layout.addWidget(self.btn_back)
        main.addLayout(bottom_layout)

    def _make_card(self, slot):
        u = self.ui
        frame = QFrame()
        frame.setObjectName("card_frame")

        col_box = QVBoxLayout(frame)
        col_box.setContentsMargins(0, 0, 0, 15)
        col_box.setSpacing(15)

        header_frame = QFrame()
        header_frame.setObjectName("card_header")
        header_box = QHBoxLayout(header_frame)
        header_box.setContentsMargins(15, 10, 15, 10)

        title_lbl = getattr(u, f"label_card_slot{slot}_title")
        title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_lbl.setObjectName("card_title")

        unit_lbl = QLabel("mm")
        unit_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        unit_lbl.setObjectName("card_unit_title")

        header_box.addWidget(title_lbl, 1)
        header_box.addWidget(unit_lbl, 0)
        col_box.addWidget(header_frame)

        inner_layout = QVBoxLayout()
        inner_layout.setContentsMargins(15, 5, 15, 0)
        inner_layout.setSpacing(12)
        col_box.addLayout(inner_layout)

        for rk in self.ROWS:
            row_layout = QHBoxLayout()
            row_layout.setSpacing(8)

            lbl = QLabel("")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setObjectName("card_row_label")
            if not hasattr(self, "_row_labels_dict"):
                self._row_labels_dict = {}
            self._row_labels_dict[f"{slot}_{rk}"] = lbl

            unit2 = QLabel("mm")
            unit2.setAlignment(Qt.AlignmentFlag.AlignCenter)
            unit2.setObjectName("card_row_unit")

            inp = getattr(u, f"input_slot{slot}_{rk}")
            inp.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            if rk == "actual":
                inp.setReadOnly(True)
                inp.setObjectName("card_input_actual")
            else:
                inp.setObjectName("card_input")

            row_layout.addWidget(lbl)
            row_layout.addWidget(unit2)
            row_layout.addWidget(inp)
            inner_layout.addLayout(row_layout)

        inner_layout.addSpacing(5)

        btn_save = QPushButton("")
        btn_save.setObjectName("primaryBtn")
        btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_save.clicked.connect(lambda checked, s=slot: self.on_save_modify(s))

        setattr(self, f"btn_save_slot{slot}", btn_save)
        inner_layout.addWidget(btn_save)
        inner_layout.addStretch(1)
        return frame


    @safe_slot
    def _update_realtime_data(self):
        from common.state import state
        if not state.conn:
            return

        def get_float(tag_cat, addr):
            tag_info = PLC_TAGS.get(tag_cat, {}).get(addr)
            if not tag_info:
                return None
            v = state.conn.hget(REDIS_TABLENAME1, tag_info["redis"])
            if v is None or v in ("None", "NULL", "init", ""):
                return None
            try:
                return float(v)
            except:
                return None

        for slot in self.SLOTS:
            actual_val = get_float("monitor", self.ACTUAL_MAP[slot])
            if actual_val is not None:
                actual_str = f"{actual_val:.1f}"
            else:
                actual_str = ""
            getattr(self.ui, f"input_slot{slot}_actual").setText(actual_str)

    def _get_depth_log_detail(self, slot, *args):
        new_upper = getattr(self.ui, f'input_slot{slot}_upper').text()
        new_lower = getattr(self.ui, f'input_slot{slot}_lower').text()
        old_upper = state.hget(REDIS_TABLENAME1, PLC_TAGS["monitor"][f"depth_{1 if slot=='4' else 6}_upper"]["redis"], "")
        old_lower = state.hget(REDIS_TABLENAME1, PLC_TAGS["monitor"][f"depth_{1 if slot=='4' else 6}_lower"]["redis"], "")
        return (f"上限:{old_upper}, 下限:{old_lower}", f"上限:{new_upper}, 下限:{new_lower}")

    @safe_slot
    @require_permission("depth.edit", "修改深度参数")
    @record_operation("修改深度参数", detail_builder=_get_depth_log_detail)
    def on_save_modify(self, slot, *args):
        upper_val = getattr(self.ui, f"input_slot{slot}_upper").text().strip()
        lower_val = getattr(self.ui, f"input_slot{slot}_lower").text().strip()
        if not upper_val or not lower_val:
            QMessageBox.warning(self, I18n.t("msg.warning", "提示"),
                                I18n.t("msg.depth_input_empty",
                                       "【{slot}#槽深度】的上限值和下限值不能为空！").format(slot=slot))
            return False

        reply = QMessageBox.question(self, I18n.t("msg.confirm_modify", "确认修改"),
                                     I18n.t("msg.depth_confirm_modify",
                                            "确定下发【{slot}#槽深度】的上下限吗？").format(slot=slot),
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.No:
            return False

        try:
            OpcService().write_tags(
                "monitor",
                [(self.UPPER_MAP[slot], float(upper_val)), (self.LOWER_MAP[slot], float(lower_val))],
                task_name="depth_edit"
            )
            QMessageBox.information(self, I18n.t("msg.cmd_submitted", "指令已提交"),
                                    I18n.t("msg.depth_cmd_submitted",
                                           "【{slot}#槽深度】修改指令已下发至后台。").format(slot=slot))
            return True
        except Exception as e:
            QMessageBox.critical(self, I18n.t("msg.error", "失败"),
                                 I18n.t("msg.plc_send_fail", "下发失败: {err}").format(err=e))
            return False

    @safe_slot
    def _refresh(self, lang=None):
        u = self.ui
        for slot in self.SLOTS:
            title_text = I18n.t(f"depth.title_slot{slot}", f"{slot}#槽深度")
            getattr(u, f"label_card_slot{slot}_title").setText(title_text)

            save_text = I18n.t("btn.save_changes", "确定修改")
            getattr(self, f"btn_save_slot{slot}").setText(save_text)

            for rk in self.ROWS:
                lbl = self._row_labels_dict.get(f"{slot}_{rk}")
                if lbl:
                    if rk == "upper":
                        lbl.setText(I18n.t("cond.upper", "上限值"))
                    elif rk == "actual":
                        lbl.setText(I18n.t("cond.actual", "实际值"))
                    elif rk == "lower":
                        lbl.setText(I18n.t("cond.lower", "下限值"))

        if hasattr(self, 'btn_back'):
            self.btn_back.setText(I18n.t("btn.back", "< 返回生产记录"))

        self._update_realtime_data()

    def _bind_events(self):
        for slot in self.SLOTS:
            set_input_validator(getattr(self.ui, f"input_slot{slot}_upper"), "float", 0.0, 9999.0, 1)
            set_input_validator(getattr(self.ui, f"input_slot{slot}_lower"), "float", 0.0, 9999.0, 1)


    def on_leave(self):
        if hasattr(self, 'refresh_timer') and self.refresh_timer.isActive():
            self.refresh_timer.stop()

    def on_enter(self):
        if hasattr(self, 'refresh_timer') and not self.refresh_timer.isActive():
            self.refresh_timer.start(1000)

        self.apply_button_permissions({
            self.btn_save_slot4: "depth.edit",
            self.btn_save_slot7: "depth.edit",
        })


class TemperaturePage(BasePage):
    title_key = "page.temp"

    UPPER_MAP = "temp_7_upper"
    SET_MAP = "temp_7_set"
    ACTUAL_MAP = "temp_7_actual"
    LOWER_MAP = "temp_7_lower"

    def setup_ui(self):
        self.ui = TempUi()
        self.ui.setupUi(self)
        self._bind_events()

        I18n.on_changed(self._refresh)
        self._refresh()

        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self._update_realtime_data)

    def _bind_events(self):
        self.ui.btn_heat.toggled.connect(self.on_heat_toggled)
        self.ui.btn_temp_control.toggled.connect(self.on_temp_control_toggled)
        self.ui.btn_save.clicked.connect(self.on_save_modify)
        self.ui.btn_back.clicked.connect(lambda: self._go("monitor"))

    @safe_slot
    def _update_realtime_data(self):
        if not state.conn:
            return

        # 1. 更新按钮状态
        heat_val = state.hget("temp_status", "heating", "0")
        is_heating = str(heat_val) == "1"
        btn_heat = self.ui.btn_heat
        btn_heat.blockSignals(True)
        btn_heat.setChecked(is_heating)
        btn_heat.setText(
            I18n.t("temp.btn_heat_stop", "停止加热") if is_heating else I18n.t("temp.btn_heat_start", "开始加热"))
        btn_heat.blockSignals(False)

        ctrl_val = state.hget("temp_status", "auto", "0")
        is_auto = str(ctrl_val) == "1"
        btn_ctrl = self.ui.btn_temp_control
        btn_ctrl.blockSignals(True)
        btn_ctrl.setChecked(is_auto)
        btn_ctrl.setText(I18n.t("temp.btn_auto", "自动") if is_auto else I18n.t("temp.btn_manual", "手动"))
        btn_ctrl.blockSignals(False)

        # 2. 更新实际值
        actual_tag = PLC_TAGS.get("monitor", {}).get(self.ACTUAL_MAP)
        if actual_tag:
            actual_val = state.hget(REDIS_TABLENAME1, actual_tag["redis"])
            if actual_val and str(actual_val) not in ("None", "NULL", "init", ""):
                try:
                    self.ui.inputs["actual"].setText(f"{float(actual_val):.2f}")
                except ValueError:
                    pass

    def _get_heat_log_detail(self, checked):
        old_val = state.hget("temp_status", "heating", "0")
        old_txt = "开始加热" if old_val == "1" else "停止加热"
        new_txt = "开始加热" if checked else "停止加热"
        return (old_txt, new_txt)

    @safe_slot
    @record_operation("切换温度加热状态", detail_builder=_get_heat_log_detail)
    def on_heat_toggled(self, checked):
        target_val = 1 if checked else 0
        try:
            if state.conn:
                state.hset("temp_status", "heating", str(target_val))
            self._update_realtime_data()
            return True
        except Exception as e:
            logger.error(f"加热控制失败: {e}")
            return False

    def _get_auto_log_detail(self, checked):
        old_val = state.hget("temp_status", "auto", "0")
        old_txt = "自动" if old_val == "1" else "手动"
        new_txt = "自动" if checked else "手动"
        return (old_txt, new_txt)

    @safe_slot
    @record_operation("切换温度自动状态", detail_builder=_get_auto_log_detail)
    def on_temp_control_toggled(self, checked):
        target_val = 1 if checked else 0
        try:
            if state.conn:
                state.hset("temp_status", "auto", str(target_val))
            self._update_realtime_data()
            return True
        except Exception as e:
            logger.error(f"温控切换失败: {e}")
            return False

    def _get_temp_log_detail(self, *args):
        new_up = self.ui.inputs['upper'].text()
        new_set = self.ui.inputs['set'].text()
        new_low = self.ui.inputs['lower'].text()

        old_up = state.hget(REDIS_TABLENAME1, PLC_TAGS["monitor"]["temp_7_upper"]["redis"], "")
        old_set = state.hget(REDIS_TABLENAME1, PLC_TAGS["monitor"]["temp_7_set"]["redis"], "")
        old_low = state.hget(REDIS_TABLENAME1, PLC_TAGS["monitor"]["temp_7_lower"]["redis"], "")

        return (f"上限:{old_up}, 设定:{old_set}, 下限:{old_low}",
                f"上限:{new_up}, 设定:{new_set}, 下限:{new_low}")

    @safe_slot
    @require_permission("temp.edit", "修改温度参数")
    @record_operation("修改温度参数", detail_builder=_get_temp_log_detail)
    def on_save_modify(self, *args):
        upper_val = self.ui.inputs["upper"].text().strip()
        set_val = self.ui.inputs["set"].text().strip()
        lower_val = self.ui.inputs["lower"].text().strip()

        if not upper_val or not set_val or not lower_val:
            QMessageBox.warning(self, I18n.t("msg.warning", "提示"),
                                I18n.t("msg.param_empty", "参数不能为空！"))
            return False

        reply = QMessageBox.question(self, I18n.t("msg.confirm_modify", "确认修改"),
                                     I18n.t("msg.temp_confirm_modify", "确定下发【7#槽温度】参数吗？"),
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.No:
            return False

        try:
            OpcService().write_tags(
                "monitor",
                [
                    (self.UPPER_MAP, float(upper_val)),
                    (self.SET_MAP, float(set_val)),
                    (self.LOWER_MAP, float(lower_val))
                ],
                task_name="temp_edit"
            )
            QMessageBox.information(self, I18n.t("msg.success", "成功"),
                                    I18n.t("msg.temp_cmd_submitted", "温度参数已下发至 PLC。"))
            return True
        except Exception as e:
            logger.error(f"温度参数下发失败: {e}")
            QMessageBox.critical(self, I18n.t("msg.error", "失败"),
                                 I18n.t("msg.plc_send_fail", "下发失败: {err}").format(err=e))
            return False

    @safe_slot
    def _refresh(self, lang=None):
        self.ui.label_title.setText(I18n.t("temp.title", "7#槽温度"))
        self.ui.label_status.setText(I18n.t("temp.status", "当前状态"))
        self.ui.labels["upper"].setText(I18n.t("temp.upper", "上限值"))
        self.ui.labels["set"].setText(I18n.t("temp.set", "设定值"))
        self.ui.labels["actual"].setText(I18n.t("temp.actual", "实际值"))
        self.ui.labels["lower"].setText(I18n.t("temp.lower", "下限值"))
        self.ui.btn_save.setText(I18n.t("btn.save_changes", "确定修改"))
        self.ui.btn_back.setText(I18n.t("btn.back", "< 返回生产记录"))

        is_heating = self.ui.btn_heat.isChecked()
        self.ui.btn_heat.setText(
            I18n.t("temp.btn_heat_stop", "停止加热") if is_heating else I18n.t("temp.btn_heat_start", "开始加热"))

        is_auto = self.ui.btn_temp_control.isChecked()
        self.ui.btn_temp_control.setText(
            I18n.t("temp.btn_auto", "自动") if is_auto else I18n.t("temp.btn_manual", "手动"))

    def on_enter(self):
        if hasattr(self, 'refresh_timer') and not self.refresh_timer.isActive():
            self.refresh_timer.start(1000)

        self.apply_button_permissions({
            self.ui.btn_heat: "heater.heat",
            self.ui.btn_temp_control: "heater.auto",
            self.ui.btn_save: "temp.edit"
        })

    def on_leave(self):
        if hasattr(self, 'refresh_timer') and self.refresh_timer.isActive():
            self.refresh_timer.stop()


def _ph(key):
    return lambda: PlaceholderPage(key)

PAGE_REGISTRY = {
    "crane_status": CraneStatusPage,
    "monitor": MonitorPage,
    "alarm": AlarmPage,
    "operation_log": OperationLogPages,
    "water": WaterPage,
    "conductivity/PH": ConductivityPage,
    "depth": DepthPage,
    "drip_time": DripTimePage,
    "heater": HeaterPage,
    "temp": TemperaturePage,
    "user_manage": UserManagePage,
    "perm_manage": PermissionPage,
    "mes_config": MesConfigPage,
}