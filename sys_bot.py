import subprocess
import os
import time
import threading

class SysMonitorBot:
    def __init__(self, communicator):
        self.comm = communicator
        self.threshold_temp = 75.0  # 温度报警阈值
        self.threshold_disk = 90    # 磁盘占用报警阈值
        
        # 启动后台监控线程（保镖模式）
        threading.Thread(target=self._alarm_monitor_loop, daemon=True).start()

    def handle_message(self, msg):
        msg = msg.strip()
        if msg == "/status":
            success, res = self._send_status_report()
            return success, res
        elif msg == "/clean_cache":
            success, res = self._clean_cache()
            return success, res
        elif msg == "/restart_service":
            # 默认重启 docker
            success, res = self._run_cmd("sudo systemctl restart docker", "Docker 服务已重启")
            return success, res
            
        return None, None

    def _get_stats(self):
        """采集各项硬件指标"""
        # 1. CPU 温度
        try:
            temp_raw = subprocess.getoutput("cat /sys/class/thermal/thermal_zone0/temp")
            cpu_temp = float(temp_raw) / 1000
        except:
            cpu_temp = 0.0

        # 2. 内存占用
        ram_info = subprocess.getoutput("free -m | awk 'NR==2{printf \"%.1f%%\", $3*100/$2}'")
        
        # 3. 磁盘占用
        disk_usage = subprocess.getoutput("df -h / | awk 'NR==2{print $5}'").replace('%', '')
        
        # 4. 实时带宽
        def get_net_data():
            with open("/proc/net/dev", "r") as f:
                lines = f.readlines()
            for line in lines:
                if any(x in line for x in ["eth0", "enp", "wlan0", "eno1"]): 
                    data = line.split()
                    return int(data[1]), int(data[9])
            return 0, 0

        r1, t1 = get_net_data()
        time.sleep(1)
        r2, t2 = get_net_data()
        down_speed = (r2 - r1) / 1024 / 1024 * 8 
        up_speed = (t2 - t1) / 1024 / 1024 * 8

        return cpu_temp, ram_info, disk_usage, down_speed, up_speed

    def _send_status_report(self):
        temp, ram, disk, down, up = self._get_stats()
        
        report = (
            f"📊 系统当前状态报告：\n"
            f"━━━━━━━━━━━━━━━\n"
            f"🔥 CPU 温度: {temp:.1f} °C\n"
            f"🧠 内存占用: {ram}\n"
            f"💾 磁盘占用: {disk}%\n"
            f"📥 下载带宽: {down:.2f} Mbps\n"
            f"📤 上传带宽: {up:.2f} Mbps\n"
            f"━━━━━━━━━━━━━━━"
        )

        actions = [
            {
                "action": "http",
                "label": "🧹 清理缓存",
                "url": self.comm.base_url,
                "body": "/clean_cache"
            },
            {
                "action": "http",
                "label": "🔄 重启 Docker",
                "url": self.comm.base_url,
                "body": "/restart_service"
            }
        ]
        
        # 将结果推送到手机
        self.comm.send_with_actions(report, actions)
        
        # 【核心进化】返回文本结果，这样可以被管道 | 接住传给 AI 或 /say
        return True, report

    def _alarm_monitor_loop(self):
        """后台独立监控：当指标异常时主动‘弹窗’"""
        while True:
            try:
                temp, _, disk, _, _ = self._get_stats()
                
                if temp > self.threshold_temp:
                    self.comm.send(
                        f"🚨 警告：CPU 温度过高 ({temp:.1f}°C)！请检查散热。",
                        title="⚠️ 硬件高温告警",
                        priority=3 # 最高优先级：手机会持续响铃或震动
                    )
                
                if int(disk) > self.threshold_disk:
                    self.comm.send(
                        f"⚠️ 警告：磁盘空间不足 ({disk}%)！",
                        title="💾 存储空间告警",
                        priority=3
                    )
                
            except Exception as e:
                print(f"监控线程异常: {e}")
            
            time.sleep(300)

    def _clean_cache(self):
        try:
            cmd = "sudo sync && echo 3 | sudo tee /proc/sys/vm/drop_caches"
            subprocess.run(cmd, shell=True, check=True)
            msg = "✅ 系统缓存清理完成"
            self.comm.send(msg)
            return True, msg
        except:
            return False, "清理缓存失败"

    def _run_cmd(self, cmd, success_msg):
        try:
            subprocess.run(cmd, shell=True, check=True)
            self.comm.send(f"✅ {success_msg}")
            return True, success_msg
        except Exception as e:
            err = f"❌ 执行失败: {e}"
            self.comm.send(err)
            return False, err