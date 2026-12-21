import platform
import psutil


def collect():
    disk = psutil.disk_usage("/")

    return {
        "hostname": platform.node(),
        "cpu_percent": psutil.cpu_percent(interval=1),
        "memory_percent": psutil.virtual_memory().percent,
        "disk_percent": disk.percent,
    }

if __name__ == "__main__":
    print(collect())