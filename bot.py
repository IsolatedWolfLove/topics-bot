import subprocess
import threading
import os
import time
import select
import pty 
import re

class CommandBot:
    def __init__(self, communicator):
        self.comm = communicator
        self.process = None
        self.master_fd = None
        self.timer = None

    def handle_message(self, msg):
        msg = msg.strip()
        if not msg: return None, None

        # --- 1. 启动交互模式 ---
        if msg.startswith("/cmdstart"):
            if not self.process:
                self._start_interactive_mode()
                time.sleep(0.5)
            args = msg[9:].strip()
            if args: self._write_to_shell(args)
            return True, "交互式 Shell 已启动"

        # --- 2. 停止交互模式 ---
        elif msg == "/stop":
            if self.process:
                self._stop_interactive_mode()
                return True, "交互式会话已关闭"
            return False, "没有正在运行的会话"

        # --- 3. 长对话输入 ---
        if self.process and self.process.poll() is None:
            # 如果 AI 开启时发了非指令消息，这里不应该拦截，
            # 但为了保证逻辑严密，我们只在非斜杠开头时认为是 Shell 输入
            if not msg.startswith("/"):
                self._reset_timeout()
                input_str = "" if msg == "." else msg
                self._write_to_shell(input_str)
                return True, f"已输入: {input_str}"
        
        # --- 4. 短对话（单次命令执行） ---
        # 核心修改：为了支持管道和 &&，必须获取执行状态和输出
        elif msg.startswith("/cmd "):
            cmd = msg[5:].strip()
            return self._run_single_command(cmd)

        # 不属于我的命令
        return None, None

    def _run_single_command(self, cmd):
        """执行单条命令并返回 (成功与否, 输出内容)"""
        try:
            # 使用 subprocess.run 替代 getoutput，以获取 returncode
            # capture_output=True 捕获输出，text=True 转为字符串
            process = subprocess.run(
                cmd, shell=True, capture_output=True, text=True, timeout=30
            )
            
            # 清洗输出结果
            stdout = self._strip_ansi(process.stdout.strip())
            stderr = self._strip_ansi(process.stderr.strip())
            
            combined_output = stdout if stdout else stderr
            
            if process.returncode == 0:
                self.comm.send(f"✅ 执行成功:\n{combined_output}" if combined_output else "✅ 执行成功 (无输出)")
                return True, combined_output
            else:
                self.comm.send(f"❌ 执行失败 (Code {process.returncode}):\n{stderr}")
                return False, stderr
                
        except subprocess.TimeoutExpired:
            self.comm.send("⌛ 命令执行超时 (30s)")
            return False, "Timeout"
        except Exception as e:
            self.comm.send(f"❌ 运行异常: {e}")
            return False, str(e)

    # --- 以下辅助方法保持逻辑不变，仅确保没有语法冲突 ---

    def _start_interactive_mode(self):
        shell = os.getenv("SHELL", "/bin/bash")
        try:
            self.master_fd, slave_fd = pty.openpty()
            env = os.environ.copy()
            env["TERM"] = "dumb"
            env["PS1"] = "ntfy-sh$ " 

            self.process = subprocess.Popen(
                [shell, "-l"],
                stdin=slave_fd, stdout=slave_fd, stderr=slave_fd,
                env=env, bufsize=0, close_fds=True
            )
            os.close(slave_fd)
            threading.Thread(target=self._stream_output_thread, daemon=True).start()
            self._reset_timeout()
            self.comm.send(f"📟 Shell 已启动 (PTY模式)")
        except Exception as e:
            self.comm.send(f"❌ 启动失败: {e}")

    def _stop_interactive_mode(self):
        if self.timer: self.timer.cancel()
        if self.process:
            self.process.terminate()
            self.process = None
        if self.master_fd:
            try: os.close(self.master_fd)
            except: pass
            self.master_fd = None
        self.comm.send("🔌 会话结束")

    def _write_to_shell(self, cmd):
        if self.process and self.master_fd:
            try:
                os.write(self.master_fd, (cmd + "\n").encode('utf-8'))
            except Exception as e:
                self.comm.send(f"❌ 写入错误: {e}")

    def _reset_timeout(self):
        if self.timer: self.timer.cancel()
        self.timer = threading.Timer(360.0, self._stop_interactive_mode)
        self.timer.start()

    def _strip_ansi(self, text):
        ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
        return ansi_escape.sub('', text)

    def _stream_output_thread(self):
        buffer = []
        while self.process and self.process.poll() is None:
            try:
                r, _, _ = select.select([self.master_fd], [], [], 0.1)
                if self.master_fd in r:
                    chunk = os.read(self.master_fd, 4096)
                    if not chunk: break
                    text = chunk.decode('utf-8', errors='ignore').replace('\r\n', '\n').replace('\r', '')
                    clean_text = self._strip_ansi(text)
                    if clean_text: buffer.append(clean_text)
                else:
                    if buffer:
                        full_text = "".join(buffer)
                        if full_text.strip(): self.comm.send(full_text)
                        buffer = []
                if len(buffer) > 50:
                    self.comm.send("".join(buffer))
                    buffer = []
            except Exception: break