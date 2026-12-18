@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion

echo ============================================================
echo   Anima 70 动作工作流 - 必需模型一键下载工具（国内加速）
echo ============================================================
echo.
echo 将自动下载 3 个官方基础模型（支持断点续传，已存在会自动跳过）：
echo   1. anima-turbo-v1.2b.safetensors  (~3.9 GB)
echo   2. qwen_3_06b_base.safetensors    (~1.1 GB)
echo   3. qwen_image_vae.safetensors     (~242 MB)
echo.

where curl.exe >nul 2>&1
if errorlevel 1 (
    echo [错误] 当前系统未找到 curl.exe，请参考 README_迁移安装指南.md 手动下载模型。
    pause
    exit /b 1
)

set "INPUT_DIR=%~1"
if "%INPUT_DIR%"=="" (
    echo 请拖入或输入目标电脑的 ComfyUI 文件夹（或 ComfyUI_windows_portable 文件夹）：
    set /p "INPUT_DIR=目标路径: "
)

set "INPUT_DIR=%INPUT_DIR:"=%"
if "%INPUT_DIR:~-1%"=="\" set "INPUT_DIR=%INPUT_DIR:~0,-1%"

set "TARGET_COMFY="
if exist "%INPUT_DIR%\ComfyUI\models" (
    set "TARGET_COMFY=%INPUT_DIR%\ComfyUI"
) else if exist "%INPUT_DIR%\models" (
    set "TARGET_COMFY=%INPUT_DIR%"
)

if "%TARGET_COMFY%"=="" (
    echo [错误] 未在 "%INPUT_DIR%" 下找到 ComfyUI\models 目录！
    pause
    exit /b 1
)

echo.
echo [目标目录] "%TARGET_COMFY%\models"
echo.

if not exist "%TARGET_COMFY%\models\diffusion_models" mkdir "%TARGET_COMFY%\models\diffusion_models"
if not exist "%TARGET_COMFY%\models\text_encoders" mkdir "%TARGET_COMFY%\models\text_encoders"
if not exist "%TARGET_COMFY%\models\vae" mkdir "%TARGET_COMFY%\models\vae"
if not exist "%TARGET_COMFY%\models\loras" mkdir "%TARGET_COMFY%\models\loras"

call :download_file ^
  "https://www.modelscope.cn/models/circlestone-labs/Anima/resolve/master/split_files/diffusion_models/anima-turbo-v1.2b.safetensors" ^
  "%TARGET_COMFY%\models\diffusion_models\anima-turbo-v1.2b.safetensors" ^
  "1/3 Anima Turbo v1.2b 主模型 (~3.9 GB)"

call :download_file ^
  "https://www.modelscope.cn/models/circlestone-labs/Anima/resolve/master/split_files/text_encoders/qwen_3_06b_base.safetensors" ^
  "%TARGET_COMFY%\models\text_encoders\qwen_3_06b_base.safetensors" ^
  "2/3 Qwen3-0.6B 文本编码器 (~1.1 GB)"

call :download_file ^
  "https://hf-mirror.com/circlestone-labs/Anima/resolve/main/split_files/vae/qwen_image_vae.safetensors" ^
  "%TARGET_COMFY%\models\vae\qwen_image_vae.safetensors" ^
  "3/3 Qwen Image VAE (~242 MB)"

echo.
echo ============================================================
echo   基础模型下载流程结束！
echo ============================================================
echo.
echo [额外提示] 如需使用默认的 AI 娘合集 V2 LoRA（约 397 MB），请通过浏览器从 Civitai 下载：
echo   https://civitai.com/models/3031455?modelVersionId=3479861
echo 并放入：
echo   "%TARGET_COMFY%\models\loras\aigrils(anima) V2.safetensors"
echo （如果用你自己的角色 LoRA，也可以跳过此项，在工作流中替换或 Bypass LoRA 节点即可。）
echo.
pause
exit /b 0

:download_file
set "URL=%~1"
set "DEST=%~2"
set "LABEL=%~3"
if exist "%DEST%" (
    for %%A in ("%DEST%") do if %%~zA GTR 1048576 (
        echo [跳过] %LABEL% 已存在（%%~zA 字节）。
        exit /b 0
    )
)
echo.
echo [下载中] %LABEL% ...
curl.exe -L -C - --retry 3 --progress-bar -o "%DEST%" "%URL%"
if errorlevel 1 (
    echo [警告] %LABEL% 下载失败，请检查网络或参考 README 中的备用链接手动下载。
) else (
    echo [完成] %LABEL%
)
exit /b 0
