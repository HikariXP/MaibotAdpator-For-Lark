# 实现 飞书->Maibot & Maibot->飞书
import asyncio
import json
import os
import threading

import event
import time

import maim_message
from typing import Literal

from maim_message import Seg, MessageBase, TargetConfig, Router
import Struct

# 新增：保存子线程的事件循环
router_loop = None  # 全局变量，存储运行router的事件循环

# 官方指导工作流
# 1.接收上游消息（本指南不涉及）
# 2.处理上游消息，构造下游消息的元数据
# 3.处理上游消息，构造下游消息的内容
# 4.构造最终消息体并发送
# 5.解析返回的消息

# 虽然官方建议用户自己在Adaptor中实现白名单和黑名单
# 但是飞书机器人本来就只可以收到所在群聊的消息。

route_config = None
route_to_maibot = None

platform = "Lark"



def handle_lark_msg_in(input_msg: str):

    msg = json.loads(input_msg)

    # 从飞书接收消息
    # 构建Maibot消息元数据
    print("MaibotAdaptor: handle_lark_msg_in, msg: ", msg)
    timestamp = time.time()

    print(msg["chat_id"])

    chat_id = msg["chat_id"]
    chat_type = msg["chat_type"]
    sender_open_id = msg["sender_open_id"]
    sender_name = msg["sender_name"]
    message_id = msg["message_id"]
    content = msg["content"]

    # 如果不是群聊就留空
    group_info = None
    if chat_type == "group":
        group_info = build_group_info(chat_id)

    user_info = build_user_info(sender_name,sender_open_id)

    format_info = build_format_info()

    meta = maim_message.BaseMessageInfo(
        platform= platform ,
        message_id=message_id,
        time=timestamp,
        group_info = group_info,
        user_info = user_info,
        format_info = format_info,
        template_info = None,
        additional_config = None
    )

    seg = build_seg_message(content)

    message = build_final_input_for_maibot(meta, seg)
    future = send_message_to_maibot_wrapper(message)
    pass

from concurrent.futures import Future


def send_message_to_maibot_wrapper(msg: MessageBase) -> Future:
    """封装发送逻辑，供外部调用（非协程环境）"""
    global router_loop, route_to_maibot
    if not router_loop or router_loop.is_closed():
        raise RuntimeError("Maibot Router 未启动或已关闭，无法发送消息")

    # 定义实际发送消息的协程（保持原有逻辑）
    async def send_coroutine():
        print("MaibotAdaptor: send_message_to_maibot, msg: ", msg)
        await route_to_maibot.send_message(msg)

    # 将协程提交到router所在的事件循环（子线程的循环）
    # 返回一个Future对象，可用于获取结果或等待完成
    return asyncio.run_coroutine_threadsafe(send_coroutine(), router_loop)

def build_group_info(chat_id:str) -> maim_message.GroupInfo:
    group_info = maim_message.GroupInfo(
        platform=platform,
        group_id=str(chat_id),
        group_name=str(chat_id),
    )
    return group_info

# 这部分无论私聊群聊都应该构建，对于飞书而言没有群昵称，所以nickname应该和cardname一样
def build_user_info(sender_name:str, sender_open_id:str) -> maim_message.UserInfo:
    user_info = maim_message.UserInfo(
        platform=platform,
        user_id=sender_open_id,
        user_nickname=sender_name,
        user_cardname=sender_name,
    )
    return user_info

# 暂定如此
def build_format_info() -> maim_message.FormatInfo:
    format_info = maim_message.FormatInfo(
        # content_format=["text", "image"],  # 消息中包含的格式
        # accept_format=["text", "image"]  # 可接收的格式
        content_format=["text"],  # 消息中包含的格式
        accept_format=["text"]  # 可接收的格式
    )
    return format_info

def build_seg_message(content:str) -> maim_message.Seg:
    # submit_seg = Seg(
    #     type="seglist",
    #     data=[
    #         Seg(
    #             type="text",
    #             data="测试文本"
    #         ),
    #         Seg(
    #             type="image",
    #             data="base64://some_base64_string"
    #         )
    #     ]
    # )
    submit_seg = Seg(
        type="seglist",
        data=[
            Seg(
                type="text",
                data=content
            ),
        ]
    )
    return submit_seg

def build_final_input_for_maibot(message_info:maim_message.BaseMessageInfo, message_segment : maim_message.Seg) -> maim_message.MessageBase:
    message = MessageBase(
        message_info=message_info,
        message_segment=message_segment,
    )
    return message

def init_router_config_to_maibot_core():
    global route_config
    # url = "ws://127.0.0.1:8000/ws",  # MaimCore 或目标服务器的地址
    url = os.environ["MAIBOT_API_URL"]
    token = os.environ["MAIBOT_APT_TOKEN"]

    route_config = maim_message.RouteConfig(
        route_config={
            platform: TargetConfig(
                url=url,  # MaimCore 或目标服务器的地址
                token=token,  # 如果服务器需要 Token 认证，填写此字段
            ),
        }
    )

def init_route():
    global route_to_maibot, route_config
    route_to_maibot = Router(route_config)

async def handle_message(raw_message_base_dict: dict) -> None:
    print("来自Maibot的信息:", msg_dict)
    msg_obj = MessageBase.from_dict(msg_dict)
    print(f"成功解析消息对象：{msg_obj}")

async def handle_message_from_maibot(msg_dict: dict):
    msg_obj = MessageBase.from_dict(msg_dict)
    print(f"成功解析消息对象：{msg_obj}")

    chat_id = msg_obj.message_info.group_info.group_id

    if chat_id is None:
        print(f"群聊id为空：{msg_obj.message_segment.type}")
        return

    if msg_obj.message_segment.type == "text":
        chat_content = msg_obj.message_segment.data
        event.ee.emit("send_msg", chat_id, chat_content)
    elif msg_obj.message_segment.type == "seglist":
        for seg in msg_obj.message_segment.data:
            if seg.type == "text":
                chat_content = seg.data
                event.ee.emit("send_msg", chat_id, chat_content)
            # elif seg.type == "image":
            #     event.ee.emit("send_msg", chat_id, "[图片]")
            else:
                print(f"不支持的消息类型：{seg.type}")
    else:
        print(f"不支持的消息类型：{msg_obj.message_segment.type}")

# async def handle_message_from_maibot(message: dict[any,any]):
#     """处理从Maibot接收的消息
#
#     Args:
#         message: Maibot消息对象
#     """
#     try:
#         print("来自Maibot的信息:", message)
#         # 解析Maibot消息内容
#         if message.message_segment.type == "seglist":
#             # 处理消息段列表
#             content = []
#             for seg in message.message_segment.data:
#                 if seg.type == "text":
#                     content.append(seg.data)
#                 elif seg.type == "image":
#                     content.append("[图片]")
#                 else:
#                     content.append(f"[{seg.type}]")
#
#             # 构建飞书消息内容
#             text_content = "\n".join(content)
#             lark_content = json.dumps({"text": text_content})
#
#             # 确定目标ID和消息类型
#             if message.message_info.group_info:
#                 # 群聊消息
#                 chat_id = message.message_info.group_info.group_id
#                 event.ee.emit("send_msg",chat_id, lark_content)
#             else:
#                 # 私聊消息
#                 chat_id = message.message_info.user_info.user_id
#                 event.ee.emit("send_msg",chat_id, lark_content)
#
#             print(f"消息已发送到飞书: {chat_id}, 内容: {text_content}")
#
#     except Exception as e:
#         print(f"处理Maibot消息失败: {e}")

def register_event():
    event.ee.on("lark_msg_in", handle_lark_msg_in)
    print("MaibotAdaptor: register_event")


def start_listen():
    def run_async_loop():
        global router_loop
        # 运行异步函数，并保存当前事件循环
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        router_loop = loop  # 保存循环引用
        try:
            loop.run_until_complete(start_listen_async())
        finally:
            loop.close()
            router_loop = None  # 循环关闭后清空

    listen_thread = threading.Thread(target=run_async_loop, daemon=True)
    listen_thread.start()


async def start_listen_async():
    global route_to_maibot
    route_to_maibot.register_class_handler(handle_message_from_maibot)
    # route_to_maibot.register_class_handler(handle_message)

    router_task = asyncio.create_task(route_to_maibot.run())
    print("Maibot Router正在尝试链接到你的maibot")
    await asyncio.sleep(2)  # 实际应用建议替换为连接状态检查
    print("Maibot Router已成功链接到你的maibot")

    await router_task  # 阻塞直到router停止