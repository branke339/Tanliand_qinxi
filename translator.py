"""全局中英文翻译"""
from common.state import state

TRANSLATIONS = {
    "app.title":                        {"zh": "电镀产线管理系统", "en": "Plating Line MS"},
    "menu.main":                        {"zh": "主菜单", "en": "Main"},
    "menu.system":                      {"zh": "系统管理", "en": "System"},

    "page.crane_status":                {"zh": "天车状态",   "en": "Crane"},
    "page.monitor":                     {"zh": "生产记录", "en": "Production Record"},
    "page.water":                       {"zh": "补水",       "en": "Water"},
    "page.conductivity/PH":             {"zh": "电导率/PH",     "en": "Conductivity/PH"},
    "page.io_info":                     {"zh": "I/O信息",    "en": "I/O Info"},
    "page.dip_time":                    {"zh": "浸镀时间",   "en": "Dip Time"},
    "page.drip_time":                   {"zh": "滴水时间",   "en": "Drip Time"},
    "page.process1":                    {"zh": "流程1",      "en": "Process 1"},
    "page.password":                    {"zh": "密码设置",   "en": "Password"},
    "page.alarm":                       {"zh": "警报信息",   "en": "Alarm"},
    "page.operation_log":               {"zh": "操作日志", "en": "Operation Log"},
    "page.heater":                      {"zh": "加热器设置", "en": "Heater"},
    "page.user_manage":                 {"zh": "用户管理",   "en": "Users"},
    "page.perm_manage":                 {"zh": "权限管理",   "en": "Permissions"},

    "titlebar.cycle_time": {"zh": "设定周期(秒)：", "en": "Cycle Time(s): "},
    "titlebar.run_time": {"zh": "运行时间(秒)：", "en": "Run Time(s): "},
    "status.plc_on": {"zh": "PLC：在线", "en": "PLC: Online"},
    "status.plc_off": {"zh": "PLC：离线", "en": "PLC: Offline"},
    "titlebar.fault_reset": {"zh": "故障复位", "en": "Reset"},
    "titlebar.mute":        {"zh": "静音",     "en": "Mute"},
    "home.lang_btn":        {"zh": "中 / EN",  "en": "中 / EN"},
    "btn.login":          {"zh": "登录",       "en": "Login"},
    "user.logout_title":  {"zh": "退出登录",   "en": "Logout"},
    "user.logout_msg":    {"zh": "当前登录用户：{user}\n是否确认退出登录？", "en": "Current user: {user}\nAre you sure you want to logout?"},

    # 天车状态
    "crane.car_a": {"zh": "A车", "en": "Car A"}, "crane.manual": {"zh": "手动", "en": "Manual"},
    "crane.semi_auto": {"zh": "半自动", "en": "Semi-Auto"}, "crane.auto": {"zh": "自动", "en": "Auto"},
    "crane.auto_run": {"zh": "自动运行", "en": "Auto Run"}, "crane.step": {"zh": "运行步数", "en": "Step"},
    "crane.pos_now": {"zh": "目前位置", "en": "Cur Pos"}, "crane.pos_next": {"zh": "下个位置", "en": "Next Pos"},
    "crane.act_now": {"zh": "目前动作", "en": "Cur Act"}, "crane.act_next": {"zh": "下个动作", "en": "Next Act"},
    "crane.status": {"zh": "目前状态", "en": "Status"}, "crane.car_status": {"zh": "天车状态", "en": "Crane"},
    "crane.cycle_time": {"zh": "周期时间设定", "en": "Cycle Time"}, "crane.run_time": {"zh": "运行时间", "en": "Run Time"},
    "crane.wait_time": {"zh": "确认上料等待时间", "en": "Wait Time"}, "crane.sec": {"zh": "秒", "en": "s"},
    "crane.btn_cycle_reset": {"zh": "周期复位", "en": "Reset Cycle"}, "crane.btn_auto_allow": {"zh": "自动允许", "en": "Auto Allow"},
    "crane.btn_modify": {"zh": "修止设置", "en": "Modify"}, "crane.btn_manual_btn": {"zh": "手动按钮", "en": "Manual"},
    "crane.btn_auto_start": {"zh": "自动开始", "en": "Auto Start"},
    # ================= A车表格表头 =================
    "car.table_car": {"zh": "吊车", "en": "Crane"},
    "car.table_action": {"zh": "动作指令", "en": "Action"},
    "car.table_cur_pos": {"zh": "当前位置", "en": "Cur Pos"},
    "car.table_target_pos": {"zh": "目标位置", "en": "Target Pos"},
    "car.table_status": {"zh": "运行状态", "en": "Status"},

    "monitor.batch_no": {"zh": "批号", "en": "Batch No."},
    "monitor.set_time": {"zh": "设定时间", "en": "Set Time"},
    "monitor.actual_time": {"zh": "实际时间", "en": "Actual Time"},
    "monitor.drum_no": {"zh": "滚筒号", "en": "Drum No."},

    # 其他页面简写
    "cond.upper": {"zh": "上限值", "en": "Upper"}, "cond.actual": {"zh": "实际值", "en": "Actual"}, "cond.lower": {"zh": "下限值", "en": "Lower"},
    "alarm.search_ph": {"zh": "按报警名搜索", "en": "Search"}, "alarm.hdr_no": {"zh": "No", "en": "No"}, "alarm.hdr_msg": {"zh": "报警信息", "en": "Message"},
    "alarm.hdr_trigger": {"zh": "触发时间", "en": "Trigger"}, "alarm.from": {"zh": "从", "en": "From"}, "alarm.to": {"zh": "到", "en": "To"},
    "btn.query": {"zh": "查询", "en": "Query"}, "btn.export": {"zh": "导出", "en": "Export"},
    "water.btn_manual": {"zh": "手动", "en": "Manual"}, "water.btn_close": {"zh": "关闭", "en": "Close"},
    "heater.title": {"zh": "7#槽温度", "en": "Slot 7 Temp"}, "heater.status": {"zh": "当前状态", "en": "Status"},
    "heater.btn_heat": {"zh": "停止加热", "en": "Stop Heat"}, "heater.btn_auto": {"zh": "自动", "en": "Auto"},
    "drip.hdr_no": {"zh": "槽号", "en": "No"}, "drip.hdr_name": {"zh": "槽名称", "en": "Name"},
    "drip.hdr_drip": {"zh": "滴水/秒", "en": "Drip/s"}, "drip.hdr_plat": {"zh": "镀液/秒", "en": "Plating/s"},
    "proc.title": {"zh": "A车1#流程", "en": "Car A Flow 1"}, "proc.step": {"zh": "步序", "en": "Step"},
    "proc.slot": {"zh": "目标槽位", "en": "Slot"}, "proc.action": {"zh": "执行动作", "en": "Action"},
    # 用户管理
    "user.col_id": {"zh": "ID", "en": "ID"},
    "user.col_name": {"zh": "姓名", "en": "Name"},
    "user.col_workno": {"zh": "工号", "en": "Work No."},
    "user.col_dept": {"zh": "部门", "en": "Department"},
    "user.col_role": {"zh": "角色", "en": "Role"},
    "user.col_status": {"zh": "状态", "en": "Status"},
    "user.col_time": {"zh": "创建时间", "en": "Create Time"},
    "user.btn_search": {"zh": "查询", "en": "Search"},
    "user.btn_add": {"zh": "新增", "en": "Add"},
    "user.btn_edit": {"zh": "修改", "en": "Edit"},
    "user.btn_del": {"zh": "删除", "en": "Delete"},
    "user.status_ok": {"zh": "正常", "en": "Normal"},
    "user.status_off": {"zh": "禁用", "en": "Disabled"},
    "user.search_ph": {"zh": "按姓名模糊搜索...", "en": "Search by name..."},

    # 编辑用户弹窗
    "user.edit_add": {"zh": "新增用户", "en": "Add User"},
    "user.edit_mod": {"zh": "修改用户", "en": "Edit User"},
    "user.label_name": {"zh": "姓名:", "en": "Name:"},
    "user.label_workno": {"zh": "工号:", "en": "Work No.:"},
    "user.label_dept": {"zh": "部门:", "en": "Department:"},
    "user.label_role": {"zh": "角色:", "en": "Role:"},
    "user.label_pwd": {"zh": "密码:", "en": "Password:"},
    "user.btm_save": {"zh": "保 存", "en": "Save"},
    "user.btm_cancel": {"zh": "取 消", "en": "Cancel"},

    # 权限管理
    "perm.role_list": {"zh": "角色列表", "en": "Role List"},
    "perm.btn_add_role": {"zh": "新增角色", "en": "Add Role"},
    "perm.new_role": {"zh": "新增角色", "en": "New Role"},
    "perm.input_role_name": {"zh": "请输入新角色名称:", "en": "Enter role name:"},
    "perm.btn_save": {"zh": "保存配置", "en": "Save Config"},
    "perm.btn_add": {"zh": "新增按钮", "en": "Add Btn"},
    "perm.btn_edit": {"zh": "修改按钮", "en": "Edit Btn"},
    "perm.btn_del": {"zh": "删除按钮", "en": "Delete Btn"},

    # 登录框
    "login.title": {"zh": "系统登录", "en": "System Login"},
    "login.header": {"zh": "用户登录", "en": "User Login"},
    "login.ph_user": {"zh": "请输入工号", "en": "Enter Work No."},
    "login.ph_pwd": {"zh": "请输入密码", "en": "Enter Password"},
    "login.reg": {"zh": "注册？", "en": "Register?"},
    "login.forgot": {"zh": "忘记密码？", "en": "Forgot?"},
    "login.btn_ok": {"zh": "登 录", "en": "Login"},
    "login.btn_cancel": {"zh": "取 消", "en": "Cancel"},


    "user.ph_name": {"zh": "请输入姓名", "en": "Enter name"},

    "user.ph_workno": {"zh": "请输入工号 (唯一)", "en": "Enter work no."},

    "user.ph_dept": {"zh": "请输入部门", "en": "Enter department"},


    "user.ph_pwd_edit": {"zh": "不填则不修改密码", "en": "Leave blank to keep"},
    "user.ph_pwd_add": {"zh": "请输入密码", "en": "Enter password"},
    # 角色翻译
    # 角色翻译 (务必确保这几个都在里面)
    "系统管理员": {"zh": "系统管理员", "en": "System Admin"},
    "工程师": {"zh": "工程师", "en": "Engineer"},
    "操作员": {"zh": "操作员", "en": "Operator"},
    "访客": {"zh": "访客", "en": "Guest"},
    # 监控页面
    "monitor.seq": {"zh": "序号", "en": "No."},
    "monitor.dev_name": {"zh": "工艺名称", "en": "Process Name"},
    "monitor.flow": {"zh": "流量", "en": "Flow"},
    "monitor.depth": {"zh": "深度", "en": "Depth"},
    "monitor.temp": {"zh": "温度", "en": "Temp"},
    "monitor.ph": {"zh": "电导率|PH", "en": "Cond|PH"},
    "monitor.slot_unit": {"zh": "#槽", "en": "# Slot"},

    "monitor.alarm_seq": {"zh": "序号", "en": "No."},
    "monitor.alarm_time": {"zh": "发生时间", "en": "Time"},
    "monitor.alarm_msg": {"zh": "故障内容", "en": "Message"},
    # 加热器页面

    "heater.upper": {"zh": "上限值/mA", "en": "Upper/mA"},
    "heater.output": {"zh": "输出值/mA", "en": "Output/mA"},
    "heater.range1": {"zh": "一段范围设定值/mA", "en": "Range 1/mA"},
    "heater.range2": {"zh": "二段范围设定值/mA", "en": "Range 2/mA"},
    "heater.reach": {"zh": "到达温度设定值/mA", "en": "Reach/mA"},
    "heater.manual": {"zh": "手动设定值/mA", "en": "Manual/mA"},
    "heater.lower": {"zh": "下限值/mA", "en": "Lower/mA"},
    # 生产记录页面（原监控页面）
    "monitor.car_pos_title": {"zh": "天车位置", "en": "Car Position"},

    # 生产记录页面槽位
    "slot.1": {"zh": "上下料", "en": "Loading"},
    "slot.2": {"zh": "水洗4", "en": "Wash 4"},
    "slot.3": {"zh": "水洗3", "en": "Wash 3"},
    "slot.4": {"zh": "粗化", "en": "Roughening"},
    "slot.5": {"zh": "水洗2", "en": "Wash 2"},
    "slot.6": {"zh": "水洗1", "en": "Wash 1"},
    "slot.7": {"zh": "脱脂", "en": "Degreasing"},
    # ... 你原来的其他 monitor.xxx 词条 ...
    # MES 页面翻译
    "page.mes_config": {"zh": "MES配置", "en": "MES Config"},
    "mes.status_online": {"zh": "MES：在线", "en": "MES: Online"},
    "mes.status_offline": {"zh": "MES：离线", "en": "MES: Offline"},
    "mes.btn_online": {"zh": "MES上线", "en": "MES Online"},
    "mes.btn_offline": {"zh": "MES离线", "en": "MES Offline"},
    "mes.label_url": {"zh": "MES SERVER URL:", "en": "MES SERVER URL:"},
    "mes.label_eqpno": {"zh": "设备编号 (EQPNO):", "en": "EQPNO:"},
    "mes.label_logpath": {"zh": "Log Path:", "en": "Log Path:"},
    "mes.label_interval": {"zh": "设备更新间隔:", "en": "Update Interval:"},
    "mes.label_recipe": {"zh": "RecipeID CodeName:", "en": "RecipeID CodeName:"},
    "mes.label_use": {"zh": "MES_USE:", "en": "MES_USE:"},
    "mes.chk_enable": {"zh": "是否启用", "en": "Enable"},
    "mes.btn_save": {"zh": "保存", "en": "Save"},
    "mes.label_result": {"zh": "Result:", "en": "Result:"},
    "mes.label_resultcode": {"zh": "ResultCode:", "en": "ResultCode:"},
    "mes.label_resultmsg": {"zh": "ResultMessage:", "en": "ResultMessage:"},
    # "menu.mes": {"zh": "MES管理", "en": "MES Management"},
    # 如果你只想写 "MES"，就改成：
    "menu.mes":     {"zh": "MES", "en": "MES"},
    # 通用弹窗
    "msg.success": {"zh": "成功", "en": "Success"},
    "msg.error": {"zh": "失败", "en": "Error"},
    "msg.warning": {"zh": "提示", "en": "Warning"},

    # MES 额外词条
    "mes.btn_connecting": {"zh": "连接中...", "en": "Connecting..."},
    "mes.msg_empty": {"zh": "URL 或 EQPNO 不能为空", "en": "URL or EQPNO cannot be empty"},
    "mes.msg_online_ok": {"zh": "MES 上线成功！", "en": "MES connected successfully!"},
    "mes.msg_online_fail": {"zh": "MES 上线失败", "en": "MES connection failed"},
    "mes.msg_offline": {"zh": "MES 已离线", "en": "MES is offline"},
    # Process 1 动作翻译
    "proc.action_load": {"zh": "上料", "en": "Load"},
    "proc.action_unload": {"zh": "下料", "en": "Unload"},
    "proc.action_wait": {"zh": "等待", "en": "Wait"},
    "proc.action_clean": {"zh": "清洗", "en": "Clean"},
    "proc.action_dry": {"zh": "甩干", "en": "Dry"},
    "proc.action_alarm": {"zh": "报警", "en": "Alarm"},
    # ================= 报警名称翻译 =================

    "alarm.name.吊车上限超时": {"zh": "吊车上限超时", "en": "Crane Upper Limit Timeout"},
    "alarm.name.吊车行走超时": {"zh": "吊车行走超时", "en": "Crane Travel Timeout"},
    "alarm.name.吊车防反转": {"zh": "吊车防反转", "en": "Crane Anti-Reverse"},
    "alarm.name.吊车上限超位": {"zh": "吊车上限超位", "en": "Crane Upper Limit Exceeded"},
    "alarm.name.吊车下限超位": {"zh": "吊车下限超位", "en": "Crane Lower Limit Exceeded"},
    "alarm.name.吊车手柄 -- 停止": {"zh": "吊车手柄 -- 停止", "en": "Crane Handle -- Stop"},
    "alarm.name.吊车前防撞": {"zh": "吊车前防撞", "en": "Crane Front Anti-Collision"},
    "alarm.name.吊车右防撞": {"zh": "吊车右防撞", "en": "Crane Right Anti-Collision"},
    "alarm.name.吊车急停 !!!": {"zh": "吊车急停 !!!", "en": "Crane Emergency Stop !!!"},
    "alarm.name.吊车前限位": {"zh": "吊车前限位", "en": "Crane Front Limit"},
    "alarm.name.吊车后限位": {"zh": "吊车后限位", "en": "Crane Rear Limit"},
    "alarm.name.吊车滚筒重叠": {"zh": "吊车滚筒重叠", "en": "Crane Drum Overlap"},
    "alarm.name.吊车左防撞": {"zh": "吊车左防撞", "en": "Crane Left Anti-Collision"},
    "alarm.name.吊车变频器过载": {"zh": "吊车变频器过载", "en": "Crane Inverter Overload"},
    "alarm.name.系统急停 !!": {"zh": "系统急停 !!", "en": "System Emergency Stop !!"},
    "alarm.name.等待操作人员下料": {"zh": "等待操作人员下料", "en": "Wait for Operator Unloading"},
    "alarm.name.总进水阀关闭状态": {"zh": "总进水阀关闭状态", "en": "Main Water Inlet Valve Closed"},
    "alarm.name.光栅报警": {"zh": "光栅报警", "en": "Light Curtain Alarm"},
    "alarm.name.7#液位高报警": {"zh": "7#液位高报警", "en": "Slot 7 High Level Alarm"},
    "alarm.name.4#液位低报警": {"zh": "4#液位低报警", "en": "Slot 4 Low Level Alarm"},
    "alarm.name.7#液位低报警": {"zh": "7#液位低报警", "en": "Slot 7 Low Level Alarm"},
    "alarm.name.7#温度报警": {"zh": "7#温度报警", "en": "Slot 7 Temperature Alarm"},
    "alarm.name.9#温度报警": {"zh": "9#温度报警", "en": "Slot 9 Temperature Alarm"},
    "alarm.name.2#流量报警": {"zh": "2#流量报警", "en": "Slot 2 Flow Alarm"},
    "alarm.name.4#流量报警": {"zh": "4#流量报警", "en": "Slot 4 Flow Alarm"},
    "alarm.name.7#流量报警": {"zh": "7#流量报警", "en": "Slot 7 Flow Alarm"},
    "alarm.name.5#流量报警": {"zh": "5#流量报警", "en": "Slot 5 Flow Alarm"},
    "alarm.name.2#槽电导率报警": {"zh": "2#槽电导率报警", "en": "Slot 2 Conductivity Alarm"},
    "alarm.name.4#槽PH报警": {"zh": "4#槽PH报警", "en": "Slot 4 PH Alarm"},
    "alarm.name.脱脂槽温度错误": {"zh": "脱脂槽温度错误", "en": "Degreasing Tank Temp Error"},
    "alarm.name.加热调功器故障": {"zh": "加热调功器故障", "en": "Heating Controller Fault"},
    "alarm.name.4#液位报警": {"zh": "4#液位报警", "en": "Slot 4 Level Alarm"},
    "alarm.name.7#液位报警": {"zh": "7#液位报警", "en": "Slot 7 Level Alarm"},
    "alarm.name.4#槽使用次数到": {"zh": "4#槽使用次数到", "en": "Slot 4 Usage Limit Reached"},
    "alarm.alarm_status.未处理": {"zh": "未处理", "en": "Unprocessed"},
    "alarm.alarm_status.已处理": {"zh": "已处理", "en": "Processed"},
    # ================================================

    # ================= A车表格内部状态与动作 =================
    "car.action.stop": {"zh": "停止", "en": "Stop"},
    "car.action.up": {"zh": "上升", "en": "Up"},
    "car.action.down": {"zh": "下降", "en": "Down"},
    "car.action.forward": {"zh": "前进", "en": "Forward"},
    "car.action.backward": {"zh": "后退", "en": "Backward"},
    "car.action.drip_open": {"zh": "滴水盘开", "en": "Drip Open"},
    "car.action.drip_close": {"zh": "滴水盘关", "en": "Drip Close"},
    "car.action.blow": {"zh": "上下吹气动作", "en": "Blow Action"},
    "car.action.fault": {"zh": "故障", "en": "Fault"},

    "car.status.manual": {"zh": "手动", "en": "Manual"},
    "car.status.semi_auto": {"zh": "半自动", "en": "Semi-Auto"},
    "car.status.auto": {"zh": "自动", "en": "Auto"},

    #water
    "water.col_slot2":{"zh":"2槽流量","en":"Slot 2 Flow"},
    "water.col_slot4":{"zh":"4槽流量","en":"Slot 4 Flow"},
    "water.col_slot5":{"zh":"5槽流量","en":"Slot 5 Flow"},
    "water.col_slot7":{"zh":"7槽流量","en":"Slot 7 Flow"},
    "cond.slot2_title":{"zh":"2#槽电导率","en":"Slot 2 Conductivity"},
    "cond.slot4_title":{"zh":"4#槽PH","en":"Slot 4 PH"},
    "water.title_slot2":{"zh":"2#补水","en":"Slot 2 Refill"},
    "water.title_slot4":{"zh":"4#补水","en":"Slot 4 Refill"},
    "water.title_slot5":{"zh":"5#补水","en":"Slot 5 Refill"},
    "water.title_slot7":{"zh":"7#补水","en":"Slot 7 Refill"},

    "btn.save_changes": {"zh": "确定修改", "en": "Save Changes"},
    "btn.back": {"zh": "< 返回生产记录", "en": "< Back"},
    "water.btn_auto": {"zh": "自动", "en": "Auto"},
    "water.btn_open": {"zh": "开启", "en": "Open"},

    "menu.parameter": {"zh": "参数设置", "en": "Parameters"},
    "page.depth": {"zh": "深度", "en": "Depth"},
    "page.temp": {"zh": "温度", "en": "Temperature"},
    "water.edit": {"zh": "补水参数修改", "en": "Water Edit"},
    "heater.heat": {"zh": "加热控制", "en": "Heater Heat"},
    "heater.auto": {"zh": "加热自动", "en": "Heater Auto"},
    "heater.edit": {"zh": "加热参数修改", "en": "Heater Edit"},
    "mes.online": {"zh": "MES上线", "en": "MES Online"},
    "mes.offline": {"zh": "MES离线", "en": "MES Offline"},
    "mes.save": {"zh": "MES配置保存", "en": "MES Save"},
    "water.control": {"zh": "手动/关闭控制", "en": "Water Control"},
    "depth.title_slot4": {"zh": "4#槽深度", "en": "Slot 4 Depth"},  # ★ 新增
    "depth.title_slot7": {"zh": "7#槽深度", "en": "Slot 7 Depth"},

    "temp.title": {"zh": "7#槽温度", "en": "Slot 7 Temp"},
    "temp.status": {"zh": "当前状态", "en": "Status"},
    "temp.upper": {"zh": "上限值", "en": "Upper Limit"},
    "temp.set": {"zh": "设定值", "en": "Set Value"},
    "temp.actual": {"zh": "实际值", "en": "Actual Value"},
    "temp.lower": {"zh": "下限值", "en": "Lower Limit"},
    "temp.btn_heat_start": {"zh": "开始加热", "en": "Start Heat"},
    "temp.btn_heat_stop": {"zh": "停止加热", "en": "Stop Heat"},
    "temp.btn_auto": {"zh": "自动", "en": "Auto"},
    "temp.btn_manual": {"zh": "手动", "en": "Manual"},

    "heater.btn_heat_start": {"zh": "开始加热", "en": "Start Heat"},
    "heater.btn_heat_stop": {"zh": "停止加热", "en": "Stop Heat"},
    # ★ 新增：PAGE_PERMISSIONS 里用到、但原先漏掉的 key
    "conductivity.edit": {"zh": "电导率参数修改", "en": "Conductivity Edit"},
    "depth.edit": {"zh": "深度参数修改", "en": "Depth Edit"},
    "temp.edit": {"zh": "温度参数修改", "en": "Temp Edit"},
    "alarm.export": {"zh": "报警记录导出", "en": "Alarm Export"},
    "alarm.query": {"zh": "报警查询", "en": "Alarm Query"},
    "user_manage.btn_add": {"zh": "用户新增", "en": "Add User"},
    "user_manage.btn_edit": {"zh": "用户修改", "en": "Edit User"},
    "user_manage.btn_del": {"zh": "用户删除", "en": "Delete User"},
    "login.forgot_title": {"zh": "提示", "en": "Notice"},
    "login.forgot_msg": {"zh": "请联系系统管理员重置密码", "en": "Please contact the system administrator to reset the password"},

    # ================= 登录框弹窗提示 =================
    "login.msg_empty": {"zh": "工号和密码不能为空！", "en": "Work No. and password cannot be empty!"},
    "login.msg_user_none": {"zh": "工号不存在！", "en": "Work No. does not exist!"},
    "login.msg_pwd_err": {"zh": "密码错误！", "en": "Incorrect password!"},
    "login.msg_disabled": {"zh": "该账号已被禁用，请联系管理员！", "en": "Account disabled, please contact admin!"},
    "login.msg_db_err": {"zh": "查询数据库失败，请检查网络或配置！",
                         "en": "DB query failed, please check network or config!"},
    "login.msg_reg_title": {"zh": "注册成功", "en": "Registration Success"},
    "login.msg_reg_ok": {"zh": "账号注册成功，请直接登录！", "en": "Account registered successfully, please login!"},

    "user.btn_register": {"zh": "注 册", "en": "Register"},
    "工艺员": {"zh": "工艺员", "en": "Technician"},
    # ================= 登录框标签 =================
    "login.label_user": {"zh": "工号", "en": "Work No."},
    "login.label_pwd": {"zh": "密码", "en": "Password"},
    # ================= alarm =================
    "alarm.hdr_start": {"zh": "开始时间", "en": "Start Time"},
    "alarm.hdr_end": {"zh": "结束时间", "en": "End Time"},
    "alarm.hdr_status": {"zh": "处理状态", "en": "Status"},
    # ================= 通用弹窗标题（补充） =================
    "msg.confirm_modify": {"zh": "确认修改", "en": "Confirm Modify"},
    "msg.confirm_title": {"zh": "确认", "en": "Confirm"},
    "msg.cmd_submitted": {"zh": "指令已提交", "en": "Command Submitted"},
    "msg.complete": {"zh": "完成", "en": "Done"},
    "msg.format_error": {"zh": "格式错误", "en": "Format Error"},
    "msg.warn_title": {"zh": "警告", "en": "Warning"},
    "msg.prohibit_register": {"zh": "禁止注册", "en": "Registration Prohibited"},
    "msg.reject_op": {"zh": "拒绝操作", "en": "Operation Rejected"},

    # ================= 通用弹窗内容（补充） =================
    "msg.input_empty_upper_lower": {"zh": "上限值和下限值不能为空！", "en": "Upper and lower limits cannot be empty!"},
    "msg.plc_write_fail": {"zh": "下发 PLC 触发异常，请检查 OPC 连接！",
                           "en": "PLC write error, please check OPC connection!"},
    "msg.plc_send_fail": {"zh": "下发失败: {err}", "en": "Send failed: {err}"},
    "msg.select_data_first": {"zh": "请先选中数据！", "en": "Please select data first!"},
    "msg.select_row_first": {"zh": "请先选中一行！", "en": "Please select a row first!"},
    "msg.confirm_delete_users": {"zh": "确定删除 {n} 个用户吗？", "en": "Delete {n} user(s)?"},
    "msg.deleted_n": {"zh": "删除 {n} 条数据！", "en": "Deleted {n} record(s)!"},
    "msg.admin_all_perm": {"zh": "该角色拥有所有权限，无需保存。",
                           "en": "This role has all permissions, no need to save."},
    "msg.perm_empty": {"zh": "不能保存空权限！", "en": "Cannot save empty permissions!"},
    "msg.perm_saved": {"zh": "角色【{role}】权限已保存！", "en": "Permissions of [{role}] saved!"},
    "msg.heater_placeholder": {"zh": "加热器参数已下发（需补充实际 PLC 地址）",
                               "en": "Heater parameters sent (PLC address pending)"},
    "msg.param_empty": {"zh": "参数不能为空！", "en": "Parameters cannot be empty!"},

    # ================= 电导率 =================
    "msg.confirm_cond_modify": {"zh": "确定要将【{name}】的上限设为 {upper}，下限设为 {lower} 并下发到 PLC 吗？",
                                "en": "Set [{name}] upper to {upper}, lower to {lower} and send to PLC?"},
    "msg.cmd_cond_submitted": {"zh": "【{name}】修改指令已下发至后台。", "en": "[{name}] modify command sent to backend."},

    # ================= 补水 =================
    "msg.water_input_empty": {"zh": "【{slot}#补水】的上限值和下限值不能为空！",
                              "en": "Slot {slot} refill upper/lower cannot be empty!"},
    "msg.water_format_error": {"zh": "输入的【{upper}】或【{lower}】不是合法的数字，请检查！",
                               "en": "Input [{upper}] or [{lower}] is not a valid number!"},
    "msg.water_confirm_modify": {"zh": "确定下发【{slot}#补水】的上下限吗？", "en": "Send Slot {slot} refill limits?"},
    "msg.water_cmd_submitted": {"zh": "【{slot}#补水】修改指令已下发至后台。", "en": "Slot {slot} refill modify sent."},

    # ================= 深度 =================
    "msg.depth_input_empty": {"zh": "【{slot}#槽深度】的上限值和下限值不能为空！",
                              "en": "Slot {slot} depth upper/lower cannot be empty!"},
    "msg.depth_confirm_modify": {"zh": "确定下发【{slot}#槽深度】的上下限吗？", "en": "Send Slot {slot} depth limits?"},
    "msg.depth_cmd_submitted": {"zh": "【{slot}#槽深度】修改指令已下发至后台。", "en": "Slot {slot} depth modify sent."},

    # ================= 温度 =================
    "msg.temp_confirm_modify": {"zh": "确定下发【7#槽温度】参数吗？", "en": "Send Slot 7 temperature parameters?"},
    "msg.temp_cmd_submitted": {"zh": "温度参数已下发至 PLC。", "en": "Temperature parameters sent to PLC."},

    # ================= 用户 / 权限 =================
    "user.register_title": {"zh": "用户注册", "en": "User Registration"},
    "msg.user_name_workno_empty": {"zh": "姓名和工号不能为空！", "en": "Name and Work No. cannot be empty!"},
    "msg.cannot_register_admin": {"zh": "不能注册 admin 账号！", "en": "Cannot register admin account!"},
    "msg.role_level_insufficient": {"zh": "您的角色级别不足以分配【{role}】！",
                                    "en": "Your role level cannot assign [{role}]!"},
    "msg.admin_exists": {"zh": "系统中已存在系统管理员，系统管理员全系统唯一！",
                         "en": "System admin already exists, only one is allowed!"},
    "msg.update_failed": {"zh": "修改失败！", "en": "Update failed!"},
    "msg.pwd_empty": {"zh": "密码不能为空！", "en": "Password cannot be empty!"},
    "msg.register_failed": {"zh": "注册失败，工号或姓名可能已存在！",
                            "en": "Register failed, Work No. or name may already exist!"},

    # ================= MES =================
    "msg.mes_config_saved": {"zh": "MES配置已成功保存到数据库！", "en": "MES config saved to database!"},
    "msg.mes_config_save_fail": {"zh": "MES配置保存失败，请查看日志！", "en": "MES config save failed, check log!"},
    "msg.mes_already_online": {"zh": "MES 当前已在线，无需重复上线。",
                               "en": "MES is already online, no need to reconnect."},

    # ================= 主程序 / 主窗口 弹窗 =================
    "msg.app_running": {"zh": "程序已在运行中，无法重复打开！",
                        "en": "The program is already running, cannot open again!"},
    "msg.startup_failed": {"zh": "启动失败", "en": "Startup Failed"},
    "msg.mainwindow_create_fail": {"zh": "主窗口创建失败：\n{err}",
                                   "en": "Failed to create main window:\n{err}"},
    "msg.fault_reset_fail": {"zh": "故障复位指令写入失败！请检查网络或 PLC 连接。",
                             "en": "Fault reset command write failed! Please check network or PLC connection."},
    "msg.mute_fail": {"zh": "静音指令写入失败！请检查网络或 PLC 连接。",
                      "en": "Mute command write failed! Please check network or PLC connection."},
}

class I18n:
    _lang = "zh"
    _listeners = []
    _LOADED = False

    # ★ 新增：缺失 key 调试开关
    _report_missing = True      # 默认关闭，开发时打开
    _missing_keys = set()        # 已记录过的缺失 key，防止刷屏

    @classmethod
    def load_from_storage(cls):
        if cls._LOADED: return
        # ★ 改为从 sys_config 读取
        lang = state.hget("sys_config", "curr_language", "zh")
        if lang in ("zh", "en"): cls._lang = lang
        cls._LOADED = True

    @classmethod
    def set_language(cls, lang):
        if lang not in ("zh", "en") or lang == cls._lang: return
        cls._lang = lang
        cls._notify()
        # ★ 改为存入 sys_config
        state.hset("sys_config", "curr_language", lang)

    @classmethod
    def language(cls): return cls._lang


    @classmethod
    def toggle(cls): cls.set_language("en" if cls._lang == "zh" else "zh")

    # ---------------- ★ 调试 API ----------------
    @classmethod
    def set_debug(cls, on: bool = True):
        """打开/关闭缺失 key 的日志打印。开发时调 I18n.set_debug(True) 即可"""
        cls._report_missing = bool(on)
        if not on:
            cls._missing_keys.clear()

    @classmethod
    def missing_report(cls):
        """返回目前记录到的所有缺失 key（已排序），方便贴到翻译表里补"""
        return sorted(cls._missing_keys)

    @classmethod
    def print_missing_report(cls):
        """一次性打印所有已收集到的缺失 key，方便收尾时排查"""
        keys = cls.missing_report()
        if not keys:
            msg = "[i18n] ✅ 没有发现缺失的翻译 key"
            try:
                from common.safe import logger
                logger.info(msg)
            except Exception:
                print(msg)
            return
        header = f"[i18n] ⚠ 共发现 {len(keys)} 个缺失/不完整的翻译 key："
        try:
            from common.safe import logger
            logger.warning(header)
            for k in keys:
                logger.warning(f"    {k}")
        except Exception:
            print(header)
            for k in keys:
                print(f"    {k}")

    # ---------------- t() 本体 ----------------
    @classmethod
    def t(cls, key, default=""):
        # 空 key（比如控件没设置 i18n_key、传了 None/0）直接回退，不报
        if not key:
            return default or (key or "")

        entry = TRANSLATIONS.get(key)
        if entry is None:
            if cls._report_missing and key not in cls._missing_keys:
                cls._missing_keys.add(key)
                cls._log_missing(f"[i18n] 缺失翻译 key: {key!r}  (default={default!r}, lang={cls._lang})")
            return default or key

        # key 存在但当前语种缺失
        if cls._lang not in entry:
            tag = f"{key}::{cls._lang}"
            if cls._report_missing and tag not in cls._missing_keys:
                cls._missing_keys.add(tag)
                cls._log_missing(f"[i18n] key {key!r} 缺少 '{cls._lang}' 翻译，回退到 zh")
        return entry.get(cls._lang, entry.get("zh", key))

    @staticmethod
    def _log_missing(msg: str):
        """优先用项目 logger（会进日志文件），拿不到就 print"""
        try:
            from common.safe import logger
            logger.warning(msg)
        except Exception:
            print(msg)

    @classmethod
    def on_changed(cls, fn):
        if fn not in cls._listeners: cls._listeners.append(fn)

    @classmethod
    def _notify(cls):
        for fn in list(cls._listeners):
            try: fn(cls._lang)
            except Exception: pass