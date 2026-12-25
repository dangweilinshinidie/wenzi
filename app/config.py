import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # 服务配置
    HOST: str = "127.0.0.1"
    PORT: int = 8000

    # 临时文件目录
    TEMP_DIR: str = "./tmp"

    # 临时文件最大保留时间（秒）
    TEMP_FILE_MAX_AGE: int = 3600

    # ASR 模型配置
    ASR_MODEL: str = "paraformer-zh"
    ASR_VAD_MODEL: str = "fsmn-vad"
    ASR_PUNC_MODEL: str = "ct-punc"
    ASR_DEVICE: str = "cpu"
    ASR_BATCH_SIZE_S: int = 300
    # 识别完成后空闲超过该秒数自动卸载模型并释放内存；0 表示常驻不卸载
    ASR_IDLE_UNLOAD_SECONDS: int = 600

    # 下载超时（秒）
    DOWNLOAD_TIMEOUT: int = 600
    # 元信息探测超时与单任务总超时（秒）
    PROBE_TIMEOUT: int = 30
    TASK_TIMEOUT: int = 3600
    # 下载治理：0 表示不限制；代理直连域名使用逗号分隔
    YTDLP_RATE_LIMIT: int = 0
    YTDLP_MAX_WORKERS: int = 3
    YTDLP_PROXY_DIRECT_DOMAINS: str = ""
    MIN_FREE_SPACE_MB: int = 100

    # 最大任务数同时作为队列容量
    MAX_TASKS: int = 100
    BATCH_MAX_ITEMS: int = 20
    CACHE_TTL_DAYS: int = 30
    DOWNLOAD_WORKERS: int = 3
    ASR_WORKERS: int = 2

    # Cookie Vault 目录及兼容旧配置
    YTDLP_COOKIE_DIR: str = "./data/cookies"
    YTDLP_COOKIE_FILE: str = ""
    # 自动读取浏览器 Cookie；支持 chrome、edge、firefox 和 browser:Profile
    YTDLP_COOKIES_FROM_BROWSER: str = "chrome"
    # yt-dlp 代理（示例：socks5://127.0.0.1:7890 或 http://127.0.0.1:7890）
    YTDLP_PROXY: str = ""
    # 可选的现代浏览器 UA 覆盖值
    YTDLP_USER_AGENT: str = ""

    # ffmpeg 路径
    FFMPEG_PATH: str = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "vendor", "ffmpeg", "ffmpeg.exe"
    )

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
    }


settings = Settings()
