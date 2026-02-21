import subprocess
import wave
import math
import numpy as np
import os

class PulseBot:
    def __init__(self, communicator):
        self.comm = communicator

    def handle_message(self, msg):
        msg = msg.strip()
        # 仅响应 /pulse 指令
        if msg == "/pulse":
            success, load_info = self._sonify_cpu()
            return success, load_info
        return None, None

    def _sonify_cpu(self):
        path = "/tmp/pulse.wav"
        try:
            # 获取当前 CPU 负载 (使用更稳健的解析方式)
            load_str = subprocess.getoutput("top -bn1 | grep 'Cpu(s)' | awk '{print $2}'")
            load = float(load_str) if load_str else 0.0
            
            # 生成 3 秒的脉冲音
            duration, sr = 3.0, 44100
            # 负载越高，频率越高（200Hz - 1000Hz）
            # 这是典型的“频率调制”逻辑：将物理量映射为声波频率
            freq = 200 + (load * 8)
            
            t = np.linspace(0, duration, int(sr * duration))
            # 模拟“机械脉搏”，使用正弦波合成
            audio_data = np.sin(2 * np.pi * freq * t) * 0.5
            
            # 转换并保存为 16-bit PCM WAV
            with wave.open(path, 'w') as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(sr)
                f.writeframes((audio_data * 32767).astype(np.int16).tobytes())
            
            res_text = f"CPU 负载为百分之 {load}"
            self.comm.send_file(path, f"🎵 系统 CPU 负载 ({load}%) 声音指纹")
            
            if os.path.exists(path): os.remove(path)
            
            # 返回负载文本，方便管道传给 /say 念出来
            return True, res_text
            
        except Exception as e:
            err_msg = f"❌ 声音合成失败: {e}"
            self.comm.send(err_msg)
            return False, err_msg