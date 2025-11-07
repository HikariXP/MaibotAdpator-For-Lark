import os

import LarkRobot
import MaibotAdaptor
import dotenv

# 启动飞书的机器人以及客户端，注册消息回调函数
def main():
    dotenv.load_dotenv()

    MaibotAdaptor.register_event()
    MaibotAdaptor.init_router_config_to_maibot_core()
    MaibotAdaptor.init_route()
    MaibotAdaptor.start_listen()

    LarkRobot.init_lark_robot_instance(os.environ["LARK_APP_ID"], os.environ["LARK_APP_SECRET"])
    LarkRobot.start_listen()

    pass

if __name__ == "__main__":
    main()



