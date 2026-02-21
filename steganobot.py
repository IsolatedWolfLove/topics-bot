import subprocess
import os
import numpy as np
from PIL import Image

class SteganoBot:
    def __init__(self, communicator):
        self.comm = communicator

    def handle_message(self, msg):
        msg = msg.strip()
        if msg.startswith("/steg"):
            # 获取要隐写的内容
            # 如果是管道传过来的，msg 会是 "/steg [上级输出]"
            # 如果直接输入，则是 "/steg [内容]"
            content = msg[5:].strip()
            
            if not content:
                return False, "⚠️ 请提供要隐写的内容（或通过管道传递）"
                
            success, res_text = self._encode_and_send(content)
            return success, res_text

        return None, None

    def _encode_and_send(self, text):
        base_img = "/tmp/base.png"
        output_img = "/tmp/stego.png"
        
        # 1. 现场抓取一张载体图（使用全屏截图）
        # -m 1 表示鼠标不隐藏
        try:
            subprocess.run(["maim", "-m", "1", base_img], check=True)
        except:
            # 如果截图失败，尝试手动创建一个纯色背景图（防止环境没 X11）
            img = Image.new('RGB', (800, 600), color = (73, 109, 137))
            img.save(base_img)
        
        try:
            img = Image.open(base_img).convert('RGB')
            # 准备数据：添加结束符并转为二进制
            # 这里的 #### 是我们约定的“电报结束语”
            data = text + "####"
            binary_msg = ''.join(format(ord(i), '08b') for i in data)
            
            pixels = np.array(img)
            flat_pixels = pixels.flatten()
            
            # 检查载体容量
            if len(binary_msg) > len(flat_pixels):
                self.comm.send("⚠️ 图片像素不够，装不下这么多话！")
                return False, "Capacity Exceeded"

            # 执行 LSB 隐写
            # 我们只动每个像素 8 位颜色数据的最后 1 位，肉眼完全不可见
            
            for i in range(len(binary_msg)):
                flat_pixels[i] = (flat_pixels[i] & ~1) | int(binary_msg[i])
            
            # 重新打包像素
            new_img = Image.fromarray(flat_pixels.reshape(pixels.shape).astype('uint8'))
            new_img.save(output_img)
            
            self.comm.send_file(output_img, f"🎨 秘密消息已隐写（长度：{len(text)}）")
            
            # 清理临时载体
            if os.path.exists(base_img): os.remove(base_img)
            if os.path.exists(output_img): os.remove(output_img)
            
            return True, text # 返回被隐写的内容，方便后续管道（比如再接一个 /say）
            
        except Exception as e:
            err_msg = f"❌ 隐写失败: {e}"
            self.comm.send(err_msg)
            return False, err_msg