import mido
import time
import os
import struct
from mido import Message

class BinarySymphonyBot:
    def __init__(self):
        # 尝试打开默认 MIDI 输出端口
        try:
            self.outport = mido.open_output()
            print(f"演奏厅已就绪: {self.outport.name}")
        except:
            print("错误: 找不到 MIDI 输出端口。请确保已安装 rtmidi 或连接了合成器。")
            exit()

        # 定义五声音阶 (C4 开始)，让声音永远“和谐”
        self.PENTATONIC_SCALE = [60, 62, 64, 67, 69, 72, 74, 76, 79, 81]
        
        # 文件类型与乐器的映射 (MIDI Program Numbers)
        self.INSTRUMENTS = {
            'ELF': 19,    #  चर्च (Church Organ) - 庄严的 Linux 内核感
            'MZ': 6,      # Harpsichord - 繁复的 Windows 结构
            'DEB': 115,   # Steel Drum - 容器包的敲击感
            'TXT': 73,    # Flute - 轻盈的文本流
            'DEFAULT': 0  # Acoustic Grand Piano
        }

    def _get_file_info(self, file_path):
        """识别文件头和扩展名"""
        with open(file_path, 'rb') as f:
            header = f.read(4)
            ext = os.path.splitext(file_path)[1].lower()
            
            if header.startswith(b'\x7fELF'): return 'ELF'
            if header.startswith(b'MZ'): return 'MZ'
            if header.startswith(b'!<ar'): return 'DEB'
            if ext == '.txt': return 'TXT'
            return 'DEFAULT'

    def play(self, file_path, tempo=0.1):
        """将二进制流转化为音乐"""
        file_type = self._get_file_info(file_path)
        program = self.INSTRUMENTS.get(file_type, 0)
        
        # 切换乐器
        self.outport.send(Message('program_change', program=program))
        print(f"🎵 正在以 [{file_type}] 风格演奏: {file_path}")

        with open(file_path, 'rb') as f:
            while (byte := f.read(1)):
                val = int.from_bytes(byte, 'big')
                
                # 算法：将 0-255 映射到五声音阶中的音符
                # 映射公式: index = val % len(scale)
                note_index = val % len(self.PENTATONIC_SCALE)
                note = self.PENTATONIC_SCALE[note_index]
                
                # 力度映射：字节的后四位决定响度
                velocity = 40 + (val & 0x0F) * 4
                
                # 演奏音符
                self.outport.send(Message('note_on', note=note, velocity=velocity))
                time.sleep(tempo)
                self.outport.send(Message('note_off', note=note))

                # 增加一点随机性：如果是 0x00，停顿稍长（代表代码空隙）
                if val == 0x00:
                    time.sleep(tempo)

if __name__ == "__main__":
    import sys
    bot = BinarySymphonyBot()
    
    # 用法：python bot.py /bin/ls
    target = sys.argv[1] if len(sys.argv) > 1 else "/bin/ls"
    try:
        bot.play(target, tempo=0.08)
    except KeyboardInterrupt:
        print("\n演出被用户中断。")