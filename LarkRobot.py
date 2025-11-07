# 注册飞书机器人，收发信息
# 注意：出现过会有两次相同的事件、不同的trace_id会导致回复两次，所以需要做一次去重。

import json
from collections import deque
import time
import re

from lark_oapi import Client

import lark_oapi as lark
from lark_oapi.api.acs.v1 import GetUserRequest
from lark_oapi.api.im.v1 import *
from lark_oapi.api.contact.v3 import *

import event
import Struct

contentQueue = deque(maxlen=8)

# 缓存用户id和名字的对应
user_id_and_name={}

# Lark飞书机器人侧
lark_robot_instance = None
ws_client = None

def send_message(chat_id: str, content: str):
    """
    主动发信息到飞书(私聊模式)
    :param content: 要发送的内容
    :param chat_id: 要发送的目标用户ID
    """
    print(f"send_message, chat_id: {chat_id}, content: {content}")

    json_content = json.dumps({"text": content})

    request: CreateMessageRequest = (
        CreateMessageRequest.builder()
        .receive_id_type("chat_id")
        .request_body(
            CreateMessageRequestBody.builder()
            .receive_id(chat_id)
            .msg_type("text")
            .content(json_content)
            .build()
        )
        .build()
    )

    # 使用OpenAPI发送消息
    response: CreateMessageResponse = lark_robot_instance.im.v1.message.create(request)

    if not response.success():
        raise Exception(
            f"client.im.v1.message.create failed, code: {response.code}, msg: {response.msg}, log_id: {response.get_log_id()}"
        )
    pass

# TODO:方法有错，并没有传入Reply参数
def send_message_reply(chat_id: str, content: str):
    """
    主动发信息到飞书(群聊模式)
    :param content: 要发送的内容
    :param chat_id: 要发送的目标群聊ID
    """
    json_content = json.dumps({"text": content})

    request: CreateMessageRequest = (
        CreateMessageRequest.builder()
        .receive_id_type("chat_id")
        .request_body(
            CreateMessageRequestBody.builder()
            .receive_id(chat_id)
            .msg_type("text")
            .content(json_content)
            .build()
        )
        .build()
    )

    # 使用OpenAPI发送消息
    response: CreateMessageResponse = lark_robot_instance.im.v1.message.create(request)

    if not response.success():
        raise Exception(
            f"client.im.v1.message.create failed, code: {response.code}, msg: {response.msg}, log_id: {response.get_log_id()}"
        )
    pass

def do_p2_im_message_receive_v1(input_data: P2ImMessageReceiveV1) -> None:

    event_create_time_stamp = int(input_data.event.message.create_time)/1000
    event_create_time = time.localtime(event_create_time_stamp)
    formatted_time = time.strftime("%Y-%m-%d %H:%M:%S", event_create_time)

    print(f"do_p2_im_message_receive_v1 at time:{formatted_time}")

    if not is_within_recent_minute(event_create_time_stamp) :
        print("消息时间超出1分钟，忽略", event_create_time_stamp)
        return


    # 读取用户发送过来的文本信息
    if not input_data.event.message.message_type == "text":
        # res_content = "解析消息失败，请发送文本消息\nparse message failed, please send text message"
        return


    # 替换 @_user_x 为实际用户名
    data = replace_mention_with_name(input_data)
    print(f"replace_mention_with_name, res_content: {data.event.message.content}")


    message_id = data.event.message.message_id
    if message_id in contentQueue:
        print("重复消息，忽略", message_id)
        return
    else:
        contentQueue.append(message_id)
        print("加入了新的消息，现在消息队列数:",len(contentQueue))

    chat_id = data.event.message.chat_id
    chat_type = data.event.message.chat_type

    if chat_type == "p2p":
        text = "不要私聊我噢~，叉烧不让我单独跟人讲话"
        json_text = json.dumps(text,ensure_ascii=False)
        send_message(chat_id, json_text)

    res_content = json.loads(data.event.message.content)["text"]

    open_id = data.event.sender.sender_id.open_id
    user_name = user_id_and_name.get(open_id)
    if user_name is None:
        user_name = request_user_name_and_cache(open_id)

    # 创建消息结构体
    package = Struct.LarkMessagePackage(chat_id, chat_type, message_id, res_content, open_id, user_name)

    print("创建结构体:", package)
    package_json = json.dumps(package.to_dict())
    # event.ee.emit("lark_msg_in",package_json)
    event.ee.emit("lark_msg_in",package_json)
    # 直接传递LarkMessagePackage对象，而不是转换为字典

    # Todo:加入处理

def init_lark_robot_instance(app_id: str, app_secret: str):
    global lark_robot_instance, ws_client
    
    # 注册事件回调
    # Register event handler.
    event_handler = (
        lark.EventDispatcherHandler.builder("", "")
        .register_p2_im_message_receive_v1(do_p2_im_message_receive_v1) # 群聊被@接受消息
        # .register_p2_im_message_receive_v1(debug_callback) # 群聊被@接受消息
        .build()
    )

    # 创建 LarkClient 对象，用于请求OpenAPI, 并创建 LarkWSClient 对象，用于使用长连接接收事件。
    # Create LarkClient object for requesting OpenAPI, and create LarkWSClient object for receiving events using long connection.

    lark_robot_instance = lark.Client.builder().app_id(app_id).app_secret(app_secret).build()
    ws_client = lark.ws.Client(
        app_id,
        app_secret,
        event_handler=event_handler,
        log_level=lark.LogLevel.DEBUG,
    )

    event.ee.on("send_msg")(send_message)
    event.ee.on("send_msg_reply")(send_message_reply)


def start_listen():
    #  启动长连接，并注册事件处理器。
    #  Start long connection and register event handler.
    if ws_client is None:
        print("[Error]ws_client is None")
        return

    ws_client.start()
    print("ws_client start listening")

def request_user_name_and_cache(input_user_id: str) -> str:
    """
    请求飞书用户名称
    :param
    user_id: 用户ID
    :return: 用户名称
    """
    request: GetUserRequest = GetUserRequest.builder() \
        .user_id(input_user_id) \
        .user_id_type("open_id") \
        .department_id_type("open_department_id") \
        .build()
    # response = lark_robot_instance.im.v1.user.get(request)
    response = lark_robot_instance.contact.v3.user.get(request)
    if not response.success():
        raise Exception(
            f"client.im.v1.user.get failed, code: {response.code}, msg: {response.msg}, log_id: {response.get_log_id()}"
        )

    user_name = response.data.user.name
    print("新用户信息，查到信息是：", user_name)
    user_id_and_name[input_user_id] = user_name

    return user_name


def replace_mention_with_name(data: P2ImMessageReceiveV1) -> P2ImMessageReceiveV1:
    """
    将event.message.content中的@_user_x替换为mentions中对应key的name，保留原本的@符号

    参数:
        event: 包含message和mentions的事件字典，结构需与日志中的event一致
               例如: {"message": {"content": "...", "mentions": [...]}, ...}

    返回:
        替换后的event字典
    """
    # 提取message中的content和mentions
    content = data.event.message.content
    mentions = data.event.message.mentions

    # 构建 mention_id -> name 映射，处理mentions为None的情况
    mention_map = {m.key: m.name for m in mentions} if mentions else {}

    # 正则匹配所有 @_user_x
    pattern = re.compile(r'@(_user_\d+)')

    def replace_func(match):
        key = '@' + match.group(1)
        return '@' + mention_map.get(key, key)

    # 替换
    new_content = pattern.sub(replace_func, content)

    # 更新 content
    data.event.message.content = new_content
    return data


def is_within_recent_minute(input_timestamp):
    """
    判断传入的时间戳是否在当前时间的1分钟内（不早于当前时间60秒以上）

    参数:
        input_timestamp: 传入的时间戳（秒级，若为毫秒级需先除以1000）

    返回:
        bool: 如果传入时间戳比当前时间早超过60秒，返回False；否则返回True
    """
    # 获取当前时间戳（秒级，浮点数）
    current_timestamp = time.time()

    # 计算时间差：当前时间 - 传入时间（结果为正数表示传入时间更早）
    time_diff = current_timestamp - input_timestamp

    # 如果时间差 > 60秒，说明传入时间早于当前时间超过1分钟，返回False
    return time_diff <= 60

if __name__ == "__main__":
    start_listen()