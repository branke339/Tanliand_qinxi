# common/opc_service.py
import logging
from PyQt6.QtCore import QObject, pyqtSignal
from opcua import Client, ua

from config.plc_tags import PLC_TAGS

logger = logging.getLogger("app")


class OpcService(QObject):
    """独立的 OPC UA 通讯服务 (同步阻塞版)"""

    # 信号：操作类型(字符串), 是否成功(bool)
    task_finished = pyqtSignal(str, bool)

    def __init__(self, opc_url="opc.tcp://127.0.0.1:49320", parent=None):
        super().__init__(parent)
        self.opc_url = opc_url

    def write_tag(self, category: str, tag_key: str, value, task_name: str = None):
        """
        统一的单点写标签接口（同步）
        """
        self.write_tags(category, [(tag_key, value)], task_name)

    def write_tags(self, category: str, tag_value_pairs: list, task_name: str = None):
        """
        批量写标签入口（同步）
        :param category: 字典里的分类，如 "system", "water"
        :param tag_value_pairs: 列表，格式 [(tag_key, value), (tag_key, value), ...]
        :param task_name: 任务名，用于日志
        """
        task_name = task_name or "batch_write"
        tasks = []

        # 1. 提前校验并组装任务
        for tag_key, value in tag_value_pairs:
            try:
                tag_info = PLC_TAGS[category][tag_key]
                address = tag_info["opc"]
                data_type = tag_info["type"]
                tasks.append((address, value, data_type, tag_key))
            except KeyError:
                err_msg = f"找不到配置: {category} -> {tag_key}"
                logger.error(f"[OPC] {err_msg}")
                raise Exception(err_msg)  # 直接抛给 UI

        # 2. 同步执行批量写入
        self._batch_write_task_sync(tasks, task_name)
        return True

    def _batch_write_task_sync(self, tasks, task_name):
        """真正执行写入的逻辑"""
        client = None
        try:
            client = Client(self.opc_url)
            client.session_timeout = 3000  # ★ 3秒超时，防止主界面卡死太久
            client.application_uri = "urn:Taniland_qingxi:app_v2"

            # 尝试连接
            client.connect()

            for address, value, data_type, tag_key in tasks:
                node = client.get_node(address)

                # ★ 核心修复：优先获取 PLC 节点的真实类型，彻底解决 BadTypeMismatch 报错
                try:
                    actual_type = node.get_data_type_as_variant_type()
                    if actual_type in (ua.VariantType.Float, ua.VariantType.Double):
                        pure_value, var_type = float(value), actual_type
                    elif actual_type in (ua.VariantType.Int16, ua.VariantType.UInt16, ua.VariantType.Int32,
                                         ua.VariantType.UInt32):
                        pure_value, var_type = int(float(value)), actual_type
                    elif actual_type == ua.VariantType.Boolean:
                        pure_value, var_type = bool(int(value)) if str(value).isdigit() else str(value).lower() in (
                            "true", "1"), actual_type
                    else:
                        pure_value, var_type = str(value), actual_type
                except Exception:
                    # 如果动态获取失败，用字典里配置的类型兜底
                    if data_type == "float":
                        pure_value, var_type = float(value), ua.VariantType.Float
                    elif data_type == "int":
                        pure_value, var_type = int(float(value)), ua.VariantType.Int32
                    elif data_type == "bool":
                        pure_value, var_type = bool(int(value)), ua.VariantType.Boolean
                    else:
                        pure_value, var_type = str(value), ua.VariantType.String

                # 写入数据
                dv = ua.DataValue(ua.Variant(pure_value, var_type))
                node.set_attribute(ua.AttributeIds.Value, dv)
                logger.info(f"[OPC] 写入成功: {tag_key} = {value}")

            logger.info(f"[OPC] {task_name} 批量写入成功")
            self.task_finished.emit(task_name, True)

        except Exception as e:
            logger.error(f"[OPC] {task_name} 写入失败: {e}")
            self.task_finished.emit(task_name, False)
            # ★ 最核心的一步：把异常抛出给调用者（UI 页面），这样页面才能捕获并弹红框
            raise e
        finally:
            if client:
                try:
                    client.disconnect()
                except:
                    pass