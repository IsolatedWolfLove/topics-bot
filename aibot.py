import os
from openai import OpenAI

class AiBot:
    def __init__(self, communicator):
        self.comm = communicator
        # 初始化 DeepSeek 客户端
        self.client = OpenAI(
            api_key=os.getenv("DEEPSEEK_API_KEY"),
            base_url="https://api.deepseek.com"
        )
        self.is_active = False
        self.messages = []

    def handle_message(self, msg):
        msg = msg.strip()
        if not msg: return None, None

        # --- 指令：开启 AI 模式 ---
        if msg.startswith("/aistart"):
            self.is_active = True
            self.messages = [
                {"role": "system", "content": "你是一个简洁专业的助手，正在通过终端与用户交流。"}
            ]
            
            initial_prompt = msg[8:].strip()
            if initial_prompt:
                # 如果带了问题（如管道传过来的内容），直接进入对话并返回结果
                return self._chat_with_ai(initial_prompt)
            else:
                self.comm.send("🤖 DeepSeek AI 已连接。输入消息开始对话，输入 /stop 退出。")
                return True, "AI 模式已开启"

        # --- 指令：停止 AI 模式 ---
        elif msg == "/stop":
            if self.is_active:
                self.is_active = False
                self.messages = []
                self.comm.send("🔌 AI 会话已关闭，上下文已清空。")
                return True, "AI 会话已关闭"
            return False, "AI 模式尚未开启"

        # --- 核心逻辑：对话中 ---
        # 如果 AI 处于激活状态，且不是其他斜杠指令，就由 AI 处理
        if self.is_active and not msg.startswith("/"):
            return self._chat_with_ai(msg)

        # 如果不是 AI 负责的指令，返回 None 让 main.py 交给下一个 Bot
        return None, None

    def _chat_with_ai(self, user_text):
        try:
            self.messages.append({"role": "user", "content": user_text})

            response = self.client.chat.completions.create(
                model="deepseek-chat",
                messages=self.messages,
                stream=False 
            )

            ai_reply = response.choices[0].message.content
            self.messages.append({"role": "assistant", "content": ai_reply})
            
            # 推送给手机
            self.comm.send(f"🤖:\n{ai_reply}")
            
            # 【关键】返回 (成功标识, 回复文本)
            # 这样后续的管道（如 | /say）就能拿到 ai_reply 进行语音播报
            return True, ai_reply

        except Exception as e:
            error_msg = f"⚠️ AI 模块出错: {str(e)}"
            self.comm.send(error_msg)
            return False, error_msg