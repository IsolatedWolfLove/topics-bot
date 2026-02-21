import subprocess
import os
import time

class ScreenshotBot:
    def __init__(self, communicator):
        self.comm = communicator

    def _get_env(self):
        env = os.environ.copy()
        # 确保在远程 SSH 环境下也能正确找到 X11 会话
        env["DISPLAY"] = os.getenv("DISPLAY", ":1")
        env["XAUTHORITY"] = os.path.expanduser("~/.Xauthority")
        return env

    def handle_message(self, msg):
        msg = msg.strip()
        # 1. 处理获取窗口列表指令
        if msg == "/screenshot":
            success, res = self._list_windows()
            return success, res
            
        # 2. 处理特定窗口截图指令 (例如来自按钮回调)
        elif msg.startswith("/snap "):
            window_id = msg[6:].strip()
            success, res = self._take_window_screenshot(window_id)
            return success, res
            
        # 不属于我的指令，返回 None
        return None, None

    def _list_windows(self):
        try:
            res = subprocess.run(["wmctrl", "-l"], capture_output=True, text=True, env=self._get_env())
            lines = [l for l in res.stdout.strip().splitlines() if len(l.split()) > 3 and l.split()[1] != "-1"]
            
            if not lines:
                self.comm.send("📭 当前没有检测到可截图的活动窗口。")
                return True, "No windows found"

            chunk_size = 3
            for i in range(0, len(lines), chunk_size):
                chunk = lines[i : i + chunk_size]
                actions = []
                for line in chunk:
                    parts = line.split(None, 3)
                    win_id, title = parts[0], parts[3]
                    short_title = (title[:12] + '..') if len(title) > 12 else title
                    action = {
                        "action": "http",
                        "label": short_title,
                        "url": self.comm.base_url,
                        "body": f"/snap {win_id}"
                    }
                    if self.comm.auth_header:
                        action["headers"] = {"Authorization": self.comm.auth_header}
                    actions.append(action)
                
                self.comm.send_with_actions(f"🖼️ 窗口列表 ({i//3 + 1})", actions)
            return True, "Window list sent"
        except Exception as e:
            err_msg = f"❌ 获取列表失败: {e}"
            self.comm.send(err_msg)
            return False, err_msg

    def _take_window_screenshot(self, window_id):
        path = f"/tmp/snap_{window_id}.png"
        env = self._get_env()
        try:
            # 尝试激活窗口（处理最小化问题）
            subprocess.run(["wmctrl", "-ia", window_id], env=env)
            time.sleep(0.3) # 给窗口重绘留出时间

            # 执行截图
            
            result = subprocess.run(
                ["maim", "-i", window_id, path],
                env=env,
                capture_output=True,
                text=True
            )

            if result.returncode == 0 and os.path.exists(path):
                self.comm.send_file(path, f"✅ 截图成功 (ID: {window_id})")
                if os.path.exists(path): os.remove(path)
                return True, f"Screenshot of {window_id} sent"
            else:
                # 回退到全屏截图
                full_path = "/tmp/full_snap.png"
                subprocess.run(["maim", full_path], env=env, check=True)
                self.comm.send_file(full_path, "🖥️ 窗口截取失败，已回退至全屏")
                if os.path.exists(full_path): os.remove(full_path)
                return True, "Fallback full screenshot sent"

        except Exception as e:
            err_msg = f"❌ 截图执行异常: {e}"
            self.comm.send(err_msg)
            return False, err_msg