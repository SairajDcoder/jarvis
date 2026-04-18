import psutil
import platform
from datetime import datetime


class SystemMonitor:
    def get_all(self):
        return {
            "cpu":     self.cpu(),
            "ram":     self.ram(),
            "battery": self.battery(),
            "network": self.network(),
            "disk":    self.disk(),
            "uptime":  self.uptime(),
        }

    def cpu(self):
        freq = psutil.cpu_freq()
        return {
            "percent": psutil.cpu_percent(interval=0.5),
            "cores":   psutil.cpu_count(logical=False),
            "threads": psutil.cpu_count(logical=True),
            "freq":    round(freq.current / 1000, 2) if freq else 0,  # GHz
        }

    def ram(self):
        r = psutil.virtual_memory()
        return {
            "percent": r.percent,
            "used":    round(r.used / 1e9, 1),    # GB
            "total":   round(r.total / 1e9, 1),   # GB
            "free":    round(r.available / 1e9, 1) # GB
        }

    def battery(self):
        b = psutil.sensors_battery()
        if not b:
            return {"percent": -1, "plugged": False, "time_left": "N/A"}
        secs = b.secsleft
        if secs == psutil.POWER_TIME_UNLIMITED or secs < 0:
            time_left = "Charging" if b.power_plugged else "N/A"
        else:
            h, m = divmod(secs // 60, 60)
            time_left = f"{h}h {m}m"
        return {
            "percent":  round(b.percent),
            "plugged":  b.power_plugged,
            "time_left": time_left
        }

    def network(self):
        stats = psutil.net_io_counters()
        return {
            "sent":  round(stats.bytes_sent / 1e6, 1),   # MB
            "recv":  round(stats.bytes_recv / 1e6, 1),   # MB
            "speed": self._net_speed()
        }

    def _net_speed(self):
        import time
        s1 = psutil.net_io_counters()
        time.sleep(0.3)
        s2 = psutil.net_io_counters()
        up   = round((s2.bytes_sent - s1.bytes_sent) / 0.3 / 1e3, 1)  # KB/s
        down = round((s2.bytes_recv - s1.bytes_recv) / 0.3 / 1e3, 1)  # KB/s
        return {"up": up, "down": down}

    def disk(self):
        d = psutil.disk_usage('/')
        return {
            "percent": d.percent,
            "used":    round(d.used / 1e9, 1),   # GB
            "total":   round(d.total / 1e9, 1),  # GB
            "free":    round(d.free / 1e9, 1),   # GB
        }

    def uptime(self):
        boot  = datetime.fromtimestamp(psutil.boot_time())
        delta = datetime.now() - boot
        h, r  = divmod(int(delta.total_seconds()), 3600)
        m     = r // 60
        return f"{h}h {m}m"