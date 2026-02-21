import os
import requests
import json
import base64

class NtfyCommunicator:
    def __init__(self):
        raw_url = os.getenv("NTFY_URL")
        if not raw_url:
            raise ValueError("❌ 错误：未找到 NTFY_URL 环境变量")
            
        self.base_url = raw_url.replace("/json", "").rstrip("/")
        self.listen_url = f"{self.base_url}/json"
        
        self.user = os.getenv("NTFY_USER")
        self.password = os.getenv("NTFY_PASS")
        self.auth = (self.user, self.password) if self.user and self.password else None
        
        self.auth_header = None
        if self.user and self.password:
            auth_bytes = f"{self.user}:{self.password}".encode("utf-8")
            self.auth_header = f"Basic {base64.b64encode(auth_bytes).decode('utf-8')}"
        
        self.BOT_IDENTITY = "ShellBot-Output"

    def _safe_header(self, text):
        if not text: return ""
        return json.dumps(text, ensure_ascii=True).strip('"')

    def send(self, content, title=None, priority=3):
        """
        priority: 1-min, 2-low, 3-default, 4-high, 5-max
        """
        headers = {
            "Title": self._safe_header(title or self.BOT_IDENTITY),
            "Priority": str(priority), # 【新增】支持优先级
            "X-No-Cache": "1"
        }
        try:
            requests.post(self.base_url, data=content.encode('utf-8'), headers=headers, auth=self.auth)
        except Exception as e:
            print(f"⚠️ 发送失败: {e}")

    def send_with_actions(self, content, actions, priority=3):
        headers = {
            "Title": self._safe_header(self.BOT_IDENTITY),
            "Actions": json.dumps(actions, ensure_ascii=True),
            "Priority": str(priority)
        }
        try:
            requests.post(self.base_url, data=content.encode('utf-8'), headers=headers, auth=self.auth)
        except Exception as e:
            print(f"⚠️ 按钮发送异常: {e}")

    def send_file(self, file_path, caption, priority=3):
        try:
            with open(file_path, 'rb') as f:
                headers = {
                    "Title": self._safe_header(self.BOT_IDENTITY),
                    "Filename": self._safe_header(os.path.basename(file_path)),
                    "X-Message": self._safe_header(caption),
                    "Priority": str(priority)
                }
                requests.post(self.base_url, data=f, headers=headers, auth=self.auth)
        except Exception as e:
            print(f"⚠️ 文件发送失败: {e}")

    def listen_forever(self, message_handler):
        print(f"🌊 正在监听: {self.listen_url}")
        # 使用 stream=True 保持长连接
        with requests.get(self.listen_url, auth=self.auth, stream=True, timeout=None) as r:
            for line in r.iter_lines():
                if line:
                    try:
                        data = json.loads(line.decode('utf-8'))
                        if data.get("event") == "message":
                            # 过滤掉机器人自己发出的消息，防止死循环
                            if data.get("title") == self.BOT_IDENTITY: continue
                            message_handler(data.get("message", ""))
                    except: pass