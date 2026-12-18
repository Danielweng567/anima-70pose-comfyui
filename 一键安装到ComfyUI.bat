@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion

echo ============================================================
echo   Anima 70 动作批量工作流 - 一键安装工具
echo ============================================================
echo.

set "SRC_ROOT=%~dp0ComfyUI"
if not exist "%SRC_ROOT%\custom_nodes\anima_pose_batch\__init__.py" (
    echo [错误] 未找到打包目录 ComfyUI，请先完整解压压缩包后再运行本脚本！
    pause
    exit /b 1
)

set "INPUT_DIR=%~1"
if "%INPUT_DIR%"=="" (
    echo 请将目标电脑的 ComfyUI 文件夹（或 ComfyUI_windows_portable 文件夹）
    echo 直接拖入此窗口后按回车，或手动粘贴完整路径：
    echo.
    set /p "INPUT_DIR=目标路径: "
)

:: 去掉可能存在的双引号和末尾反斜杠
set "INPUT_DIR=%INPUT_DIR:"=%"
if "%INPUT_DIR:~-1%"=="\" set "INPUT_DIR=%INPUT_DIR:~0,-1%"

if not exist "%INPUT_DIR%" (
    echo.
    echo [错误] 路径不存在: "%INPUT_DIR%"
    pause
    exit /b 1
)

:: 自动判断传入的是 ComfyUI_windows_portable 外层目录还是 ComfyUI 内层目录
set "TARGET_COMFY="
if exist "%INPUT_DIR%\ComfyUI\main.py" (
    set "TARGET_COMFY=%INPUT_DIR%\ComfyUI"
) else if exist "%INPUT_DIR%\main.py" (
    set "TARGET_COMFY=%INPUT_DIR%"
) else if exist "%INPUT_DIR%\ComfyUI\custom_nodes" (
    set "TARGET_COMFY=%INPUT_DIR%\ComfyUI"
) else if exist "%INPUT_DIR%\custom_nodes" (
    set "TARGET_COMFY=%INPUT_DIR%"
)

if "%TARGET_COMFY%"=="" (
    echo.
    echo [错误] 未在 "%INPUT_DIR%" 下检测到有效的 ComfyUI 目录（缺少 main.py 或 custom_nodes）。
    pause
    exit /b 1
)

echo.
echo [检测成功] 目标 ComfyUI 目录: "%TARGET_COMFY%"
echo.
echo 正在安装以下内容：
echo   1. 自定义节点 -^> custom_nodes\anima_pose_batch\
echo   2. 70动作库与速查表 -^> models\loras\
echo   3. 工作流文件 -^> user\default\workflows\Anima_70Pose_Library_Batch.json
echo.

xcopy "%SRC_ROOT%\custom_nodes\anima_pose_batch" "%TARGET_COMFY%\custom_nodes\anima_pose_batch\" /E /I /Y >nul
if errorlevel 1 (
    echo [错误] 复制自定义节点失败！
    pause
    exit /b 1
)

xcopy "%SRC_ROOT%\models\loras\*" "%TARGET_COMFY%\models\loras\" /I /Y >nul
if errorlevel 1 (
    echo [错误] 复制 70 动作库失败！
    pause
    exit /b 1
)

if not exist "%TARGET_COMFY%\user\default\workflows" mkdir "%TARGET_COMFY%\user\default\workflows"
copy /Y "%SRC_ROOT%\user\default\workflows\Anima_70Pose_Library_Batch.json" "%TARGET_COMFY%\user\default\workflows\" >nul
if errorlevel 1 (
    echo [错误] 复制工作流文件失败！
    pause
    exit /b 1
)

echo [完成] 工作流、自定义节点与 70 动作库已全部安装成功！
echo.
echo ============================================================
echo   必需模型检查结果：
echo ============================================================

set "MISSING=0"
call :check_model "%TARGET_COMFY%\models\diffusion_models\anima-turbo-v1.2b.safetensors" "Anima Turbo 主模型 (~3.9GB)"
call :check_model "%TARGET_COMFY%\models\text_encoders\qwen_3_06b_base.safetensors" "Qwen3-0.6B 文本编码器 (~1.1GB)"
call :check_model "%TARGET_COMFY%\models\vae\qwen_image_vae.safetensors" "Qwen Image VAE (~242MB)"
call :check_model "%TARGET_COMFY%\models\loras\aigrils(anima) V2.safetensors" "AI娘合集 V2 LoRA (~397MB, 换角色可跳过)"

echo.
if "%MISSING%"=="0" (
    echo [太棒了] 全部 4 个模型均已就位！重启 ComfyUI 即可直接加载工作流运行。
) else (
    echo [提示] 检测到有模型尚未下载：
    echo   - 可双击同目录下的【一键下载必需模型_国内加速.bat】自动下载前 3 个官方模型；
    echo   - 或查看【README_迁移安装指南.md】中的下载链接手动下载。
    echo   - 完成后请重启 ComfyUI，在工作流列表打开 Anima_70Pose_Library_Batch.json。
)
echo.
pause
exit /b 0

:check_model
if exist "%~1" (
    echo   [已存在] %~2
) else (
    echo   [缺  失] %~2
    echo            应放置于: %~1
    set "MISSING=1"
)
exit /b 0
