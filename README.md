# Wenzi 视频转文字工作台

Wenzi 是运行在本机的 Web 工具。它先检查视频是否有可用字幕，有字幕时直接整理字幕；没有可用字幕时，下载音频并使用 FunASR 在本机转写。支持批量任务、时间戳、历史记录和 TXT、Markdown、SRT、JSON 导出。

视频平台的登录要求、网络限制和内容权限会影响单个链接能否处理。项目不会绕过付费墙或平台访问控制。

## Windows 下载解压后运行

需要 64 位 Python 3.10 或 3.11、可用网络和 FFmpeg。确认 `python` 命令可用；需要 ASR 时，FFmpeg 必须在 PATH 中，或放在 `vendor/ffmpeg/`。Node.js LTS 可改善 yt-dlp 对部分 YouTube 内容的解析。

先把 ZIP 解压到一个普通目录，在 PowerShell 中进入含有 `run.py` 和 `requirements.txt` 的目录。下面的路径按实际解压位置修改：

```powershell
Set-Location "C:\Users\Administrator\Downloads\wenzi-main\wenzi-main"
python --version
ffmpeg -version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

命令使用项目自己的 `.venv` Python 安装依赖并启动服务，不需要安装到系统 Python，也不需要先激活虚拟环境。首次安装会从 PyPI 下载 Python 包，FunASR 的 `knf` 依赖会提供 fbank 后端。

服务启动后，在浏览器打开：

- 工作台：<http://127.0.0.1:8000/ui>
- 健康检查：<http://127.0.0.1:8000/>
- API 文档：<http://127.0.0.1:8000/docs>

停止服务时，在运行 `run.py` 的 PowerShell 窗口按 `Ctrl+C`。以后再次启动时，进入项目目录并运行：

```powershell
.\.venv\Scripts\python.exe run.py
```

如果 PowerShell 提示找不到 `python`，请安装 Python 3.10 或 3.11 64 位并将其加入 PATH，然后重新打开 PowerShell。若端口 `8000` 被占用，请先关闭占用该端口的程序，或在 `.env` 中修改 `PORT`。

如果你的网络需要本机代理，先在当前 PowerShell 中设置代理，再执行安装和启动命令，例如：

```powershell
$env:HTTP_PROXY = "http://127.0.0.1:7897"
$env:HTTPS_PROXY = "http://127.0.0.1:7897"
```

请将端口替换为本机实际代理端口。未使用代理时无需设置。

## 语音识别和内存

没有可用字幕的视频会进入音频识别流程。FunASR 模型按需加载，服务启动时不会预先加载模型。第一次运行 ASR 时会下载模型文件并加载到内存，CPU 可以运行，速度取决于设备和音频时长。

第一版之后的更新优化了 ASR 模型内存管理。识别任务结束并连续闲置 600 秒后，服务会卸载模型并释放模型占用的内存，等待下一次 ASR 任务时再加载。待机时 Web 服务仍在运行，也会保留 Python 和服务本身的基础内存。

FunASR 需要 fbank 特征提取后端。`requirements.txt` 使用 `funasr[knf]` 安装 `kaldi-native-fbank`，Windows 环境不需要另外手工补装这个后端。

## Cookie 扩展

登录平台的视频可能需要 Cookie。Chrome 和 Edge 用户可按 [`browser-extension/README.md`](browser-extension/README.md) 安装本项目的未打包扩展。扩展从浏览器读取支持平台的 Cookie，并只发送到本机 `127.0.0.1:8000`。Cookie 获取失败、原生浏览器读取和本地 Cookie 配置的说明见 [`docs/cookie-guide.md`](docs/cookie-guide.md)。

Cookie 等同于账号凭据。不要将 Cookie 值粘贴到聊天、截图、Issue、日志或 Git 提交中。服务默认只监听本机回环地址，不要将它改成公网服务。

## 配置和本地文件

默认配置可直接运行。如需调整端口、代理或模型设置，可将 `.env.example` 复制为 `.env` 后编辑：

```powershell
Copy-Item .env.example .env
```

`data/` 保存本机数据库、Cookie 和任务结果，`tmp/` 保存媒体下载和中间文件。这些目录会在运行时创建，可能包含隐私数据，不要上传或公开分享。ASR 模型由 ModelScope 等模型仓库按需下载到当前用户的缓存目录。

## 处理流程

- 找到可用字幕时，下载并整理字幕，不进行 ASR。
- 没有可用字幕时，下载音频、使用 FFmpeg 转换，再调用 FunASR。
- 需要登录或访问权限不足时，按工作台提示检查 Cookie 或平台权限。

平台接口、网络、视频权限和内容格式都可能影响解析结果。平台列表不代表每个视频链接都能成功处理。

## 项目文件

- `run.py` 是服务入口。
- `requirements.txt` 是 Python 运行依赖。
- `app/` 包含 Web API、任务、字幕、下载和 ASR 实现。
- `app/static/` 是本地 Web 工作台。
- `browser-extension/` 是 Chrome/Edge Cookie 同步扩展。
- `docs/` 包含 Cookie、架构和平台说明。
- `.env.example` 是本机配置模板。

项目使用的第三方依赖、模型和 FFmpeg 可能有各自的许可证。分发或商用前，请核对对应上游许可及模型许可。
