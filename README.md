# MaibotAdpator-For-Lark
麦麦机器人的飞书侧接入器
麦麦机器人指路: https://github.com/Mai-with-u/MaiBot

## 不支持的部分
- 暂时只支持群聊，不支持个人聊天
- 没有表情包部分实现，所以收不到表情包也发不出表情包

# 使用指南
需要分两部分操作
## 飞书机器人部分
1. 在飞书开发者平台创建一个"应用"，获取Appid和AppSecret
2. 给应用加上"机器人"功能，让其可以被加入到群聊之中接收信息
3. 配置机器人的权限，确保有发送消息的权限
可以参考这里:
```json
{
  "scopes": {
    "tenant": [
      "im:message",
      "im:message.group_at_msg:readonly",
      "im:message.p2p_msg:readonly",
      "im:message:send_as_bot"
    ],
    "user": []
  }
}
```
4. 在【事件与回调中】配置机器人的事件订阅，订阅消息接收事件，配`im.message.receive_v1`就够了
5. 发布应用，确保应用状态为"已发布"

## 接入器部分
我假设你已经部署了maibot，并且知道其ws地址

1. 根据requirement.txt安装依赖
2. 复制.env.example为.env，填写飞书机器人的AppID、AppSecret，还有对maibot那边的ws地址
3. 运行main.py

## Done
到这就结束了，enjoy。