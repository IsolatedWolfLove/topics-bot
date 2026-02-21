import os
import time
import logging
import threading
import importlib
from communicator import NtfyCommunicator

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')

# --- 1. 机器人注册表 (配置中心) ---
# 定义前缀与模块名的映射，以及帮助说明
BOT_REGISTRY = {
    "CommandBot": {
        "module": "bot", 
        "prefixes": ["/cmd", "/cmdstart"],
        "desc": "📟 执行终端命令或启动交互式 Shell"
    },
    "AiBot": {
        "module": "aibot", 
        "prefixes": ["/aistart", "/stop"],
        "desc": "🤖 与 DeepSeek AI 对话 (支持上下文)"
    },
    "ScreenshotBot": {
        "module": "screenshotbot", 
        "prefixes": ["/screenshot", "/snap"],
        "desc": "🖼️ 窗口列表查看与指定窗口截图"
    },
    "SysMonitorBot": {
        "module": "sys_bot", 
        "prefixes": ["/status", "/clean_cache", "/restart_service"],
        "desc": "📊 系统负载监控与自动清理告警"
    },
    "AudioBot": {
        "module": "audiobot", 
        "prefixes": ["/listen", "/say"],
        "desc": "🎙️ 远程环境监听与语音喊话"
    },
    "SteganoBot": {
        "module": "steganobot", 
        "prefixes": ["/steg"],
        "desc": "🎨 LSB 隐写术：将文本藏进图片"
    },
    "PulseBot": {
        "module": "pulsebot", 
        "prefixes": ["/pulse"],
        "desc": "🎵 系统负载脉冲音化 (CPU 听诊器)"
    }
}

class BotManager:
    def __init__(self, comm):
        self.comm = comm
        self.active_bots = {}      # 存放已实例化的对象 { "ClassName": instance }
        self.last_active = {}      # 存放最后活跃时间 { "ClassName": timestamp }
        self.lock = threading.Lock()

    def get_help_text(self):
        """生成帮助文档"""
        help_msg = "🌟指令手册\n"
        help_msg += "━━━━━━━━━━━━━━━\n"
        for name, info in BOT_REGISTRY.items():
            prefixes = ", ".join(info["prefixes"])
            help_msg += f"{info['desc']}\n   👉 指令: {prefixes}\n\n"
        help_msg += "💡 支持管道符 '|' 和 逻辑与 '&&'\n"
        help_msg += "💡 输入 '--help' 查看此列表"
        return help_msg

    def _load_bot(self, class_name):
        """动态加载模块并实例化"""
        if class_name not in self.active_bots:
            info = BOT_REGISTRY[class_name]
            logging.info(f"🚚 正在动态加载组件: {class_name}")
            # 动态导入模块
            module = importlib.import_module(info["module"])
            # 获取类并实例化
            bot_class = getattr(module, class_name)
            self.active_bots[class_name] = bot_class(self.comm)
        
        self.last_active[class_name] = time.time()
        return self.active_bots[class_name]

    def find_bot_for_msg(self, msg):
        """根据前缀寻找匹配的 Bot 类别"""
        # 特殊处理 AI 对话模式（非斜杠开头的消息归 AiBot）
        if "AiBot" in self.active_bots and self.active_bots["AiBot"].is_active:
            if not msg.startswith("/"):
                return self._load_bot("AiBot")

        for class_name, info in BOT_REGISTRY.items():
            for p in info["prefixes"]:
                if msg.startswith(p):
                    return self._load_bot(class_name)
        return None

    def cleanup_loop(self):
        """后台线程：每分钟检查一次，卸载 360s 无响应的组件"""
        while True:
            time.sleep(60)
            now = time.time()
            with self.lock:
                to_delete = []
                for name, last_time in self.last_active.items():
                    # 如果 AI 或 Shell 正在交互中，不自动卸载
                    is_busy = False
                    if name == "AiBot" and self.active_bots[name].is_active: is_busy = True
                    if name == "CommandBot" and self.active_bots[name].process: is_busy = True
                    
                    if not is_busy and (now - last_time > 360):
                        to_delete.append(name)
                
                for name in to_delete:
                    logging.info(f"♻️ 组件超时卸载: {name}")
                    del self.active_bots[name]
                    del self.last_active[name]

def execute_pipeline(raw_msg, manager):
    """复合指令解析逻辑"""
    and_blocks = [b.strip() for b in raw_msg.split('&&')]
    last_output = ""

    for block in and_blocks:
        pipe_stages = [p.strip() for p in block.split('|')]
        block_success = True
        
        for i, stage in enumerate(pipe_stages):
            current_input = f"{stage} {last_output}".strip() if i > 0 else stage
            
            # 从管理器获取 Bot（如果未加载则自动加载）
            bot = manager.find_bot_for_msg(current_input)
            
            if bot:
                success, res = bot.handle_message(current_input)
                if success is not None:
                    last_output = res or ""
                    block_success = success
                else:
                    block_success = False; break
            else:
                block_success = False; break
        
        if not block_success: break

def main():
    comm = NtfyCommunicator()
    manager = BotManager(comm)

    # 启动回收线程
    threading.Thread(target=manager.cleanup_loop, daemon=True).start()

    def on_message(msg):
        msg = msg.strip()
        # 1. 帮助指令处理
        if msg == "--help":
            comm.send(manager.get_help_text())
            return

        # logging.info(f"📩 收到复合指令: {msg}")
        try:
            execute_pipeline(msg, manager)
        except Exception as e:
            logging.error(f"调度异常: {e}")

    logging.info("🚀Bot 已启动 (动态加载模式)")
    comm.listen_forever(on_message)

if __name__ == "__main__":
    main()