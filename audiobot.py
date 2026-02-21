import subprocess
import os

class AudioBot:
    def __init__(self, communicator):
        self.comm = communicator

    def handle_message(self, msg):
        msg = msg.strip()
        # 处理监听指令
        if msg.startswith("/listen"):
            seconds = msg[7:].strip() or "10"
            success = self._record_and_send(seconds)
            return success, "音频录制任务结束"
            
        # 处理喊话指令 (支持管道传参)
        elif msg.startswith("/say "):
            text = msg[5:].strip()
            if text:
                success = self._tts_and_play(text)
                return success, text # 返回文本内容，方便后面可能还有级联管道
            return False, "未接收到有效文本"
            
        # 不匹配则交给下一个 Bot
        return None, None

    def _record_and_send(self, seconds):
        path = "/tmp/listen.wav"
        try:
            self.comm.send(f"🎤 正在监听环境中（{seconds}秒）...")
            # 录音逻辑
            subprocess.run(["arecord", "-d", seconds, "-f", "cd", path], check=True)
            self.comm.send_file(path, "👂 录音完成")
            if os.path.exists(path): os.remove(path)
            return True
        except Exception as e:
            self.comm.send(f"❌ 录音失败: {e}")
            return False

    def _tts_and_play(self, text):
        path = "/tmp/say.mp3"
        try:
            # 生成女声语音
            cmd = f'edge-tts --voice zh-CN-XiaoxiaoNeural --text "{text}" --write-media {path}'
            subprocess.run(cmd, shell=True, check=True)
            
            # 播放语音
            subprocess.run(["mpv", "--no-video", path], capture_output=True)
            self.comm.send(f"🔊 晓晓已为你转达：{text}")
            if os.path.exists(path): os.remove(path)
            return True
        except Exception as e:
            self.comm.send(f"❌ 喊话失败: {e}")
            return False