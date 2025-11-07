from typing import Literal
from dataclasses import dataclass

ChatType = Literal["group","p2p"]
class LarkMessage:
    """飞书消息包类

    time时float类型的Unix时间戳
    """
    message_id: str
    chat_id : str

    def __init__(self, msg: str):
        self.platform = "Lark"
        self.message_id = None
        self.time = 0
        self.group_info = 0
        self.user_info = 0
        self.format_info = None
        self.template_info = None
        self.additional_config = None

        self.chat_id = None
        self.user_id = None
        self.user_nickname = None
        self.cardname = None

        self.chat_type = ChatType


# 定义消息结构体类
@dataclass
class LarkMessagePackage:
    def __init__(self, chat_id, chat_type, message_id, content, sender_open_id, sender_name=None):
        self.chat_id = chat_id
        self.chat_type = chat_type
        self.message_id = message_id
        self.content = content
        self.sender_open_id = sender_open_id
        self.sender_name = sender_name


    def to_dict(self):
        # 提供一个方法将结构体转换为字典，以便与现有代码兼容
        return {
            "chat_id": self.chat_id,
            "chat_type": self.chat_type,
            "message_id": self.message_id,
            "content": self.content,
            "sender_name": self.sender_name,
            "sender_open_id": self.sender_open_id,
        }

    def __str__(self):
        # 提供字符串表示，避免字符串连接错误
        return f"LarkMessage(chat_id={self.chat_id}, message_id={self.message_id}, type={self.chat_type}, content={self.content}, sender_open_id={self.sender_open_id}, sender_name={self.sender_name})"
