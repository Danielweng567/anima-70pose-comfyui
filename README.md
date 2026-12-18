> **快速下载**：点击下载 [Anima_70Pose_Pack.zip](./Anima_70Pose_Pack.zip)（约 27 KB，解压后运行一键安装脚本即可），或直接 `git clone` 本仓库。

# Anima 70 动作批量生成工作流 · 跨电脑迁移包

本迁移包包含在另一台电脑运行 **Anima 70 动作批量工作流（`Anima_70Pose_Library_Batch.json`）** 所需的全部工作流、自定义节点（零第三方依赖）、70 动作纯文本库与角色提示词速查表，并已修复跨盘符/跨电脑路径兼容性问题。

---

## 一、包内文件清单

```text
Anima_70Pose_Pack/
├── README_迁移安装指南.md                      ← 本说明文档
├── 一键安装到ComfyUI.bat                       ← Windows 一键安装脚本（自动复制节点/工作流/动作库）
├── 一键下载必需模型_国内加速.bat                ← Windows 一键拉取 3 个 Anima/Qwen 官方模型（支持断点续传）
└── ComfyUI/                                    ← 与 ComfyUI 目录结构完全一致，可直接覆盖合并
    ├── custom_nodes/anima_pose_batch/__init__.py
    ├── models/loras/poses_library_70.json      ← 70 动作库（可随时用记事本编辑/扩充）
    ├── models/loras/poses_library_70_索引表.txt ← 70 动作编号与分类索引
    ├── models/loras/AI娘V2_提示词速查.txt       ← 8 位 AI 娘角色触发词速查
    └── user/default/workflows/Anima_70Pose_Library_Batch.json
```

---

## 二、快速安装步骤

> **前提条件**：另一台电脑已安装较新版本的 ComfyUI（需支持 Anima / Qwen3 文本编码器，建议 2026 年新版 ComfyUI）。自定义节点 `anima_pose_batch` **零额外 Python 依赖**，无需 `pip install`。

### 第 1 步：安装工作流、自定义节点与 70 动作库（任选一种方式）

- **方式 A（Windows 推荐 · 一键脚本）**：
  1. 将整个 `Anima_70Pose_Pack` 解压到任意位置。
  2. 双击运行 **`一键安装到ComfyUI.bat`**（也可以直接把目标电脑的 `ComfyUI_windows_portable` 或 `ComfyUI` 文件夹拖到该 `.bat` 图标上）。
  3. 按提示输入或拖入你的 ComfyUI 路径，脚本会自动复制全部文件并检查缺失的模型。

- **方式 B（手动复制 · Windows / macOS / Linux 通用）**：
  直接将本包内的 `ComfyUI` 文件夹合并复制到目标电脑的 `ComfyUI` 根目录即可（便携版通常为 `ComfyUI_windows_portable/ComfyUI/`）。

### 第 2 步：准备 4 个必需模型

请确保以下 4 个模型文件放置在目标电脑对应的 `ComfyUI/models/` 子目录中：

| # | 模型用途 | 文件名（需完全一致） | 放置目录 | 大小 | 下载地址 |
|---|---|---|---|---|---|
| 1 | Anima Turbo 主模型 | `anima-turbo-v1.2b.safetensors` | `ComfyUI/models/diffusion_models/` | ~3.9 GB | [ModelScope 国内高速](https://www.modelscope.cn/models/circlestone-labs/Anima/resolve/master/split_files/diffusion_models/anima-turbo-v1.2b.safetensors) / [HuggingFace](https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/diffusion_models/anima-turbo-v1.2b.safetensors) |
| 2 | Qwen3-0.6B 文本编码器 | `qwen_3_06b_base.safetensors` | `ComfyUI/models/text_encoders/` | ~1.1 GB | [ModelScope 国内高速](https://www.modelscope.cn/models/circlestone-labs/Anima/resolve/master/split_files/text_encoders/qwen_3_06b_base.safetensors) / [HuggingFace](https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/text_encoders/qwen_3_06b_base.safetensors) |
| 3 | Qwen Image VAE | `qwen_image_vae.safetensors` | `ComfyUI/models/vae/` | ~242 MB | [hf-mirror 国内高速](https://hf-mirror.com/circlestone-labs/Anima/resolve/main/split_files/vae/qwen_image_vae.safetensors) / [HuggingFace](https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/vae/qwen_image_vae.safetensors) |
| 4 | AI娘合集 V2 LoRA *(可选)* | `aigrils(anima) V2.safetensors` | `ComfyUI/models/loras/` | ~397 MB | [Civitai 页面](https://civitai.com/models/3031455?modelVersionId=3479861) |

> **小提示**：
> - Windows 用户可直接双击 **`一键下载必需模型_国内加速.bat`** 自动下载前 3 个官方基础模型（支持断点续传）。
> - 如果你在新电脑上想画**其他角色**而不用 AI 娘 LoRA，只需在工作流中把 `LoraLoaderModelOnly` 节点换成你自己的 Anima LoRA，或将该节点旁路（Bypass）即可。

### 第 3 步：重启 ComfyUI 并加载工作流

1. **完全重启 ComfyUI**（让新安装的自制节点 `anima_pose_batch` 生效）。
2. 在 ComfyUI 左侧工作流菜单中选择 **`Anima_70Pose_Library_Batch.json`**（或直接把该 `.json` 文件拖进浏览器画布）。

---

## 三、工作流快速使用说明

1. **换角色 / 换画师 / 换服装**：只修改左侧第 1 个文本框 **「1. 角色 + 画师 + 服装根节点」**（8 位 AI 娘的触发词见 `models/loras/AI娘V2_提示词速查.txt`）。
2. **选择要生成的动作**：在 **「2. 70动作库批量选择器」** 节点中修改 `pose_range`：
   - 全部 70 个一次跑完：`all`（逐张执行，6GB 显存也不爆）
   - 分批跑：`1-10`、`11-20`、…、`61-70`
   - 自由点菜：`1,5,16,22-25`
   - 按分类筛选：`category_filter` 可选 `站姿 / 坐姿 / 侧坐 / 蹲姿 / 跪立 / 前倾 / 趴卧 / 仰卧 / 侧卧 / 扭身 / 特殊`
3. **输出位置与总览拼图**：单图与自动拼接的 `00_总览拼图.png` 会保存在 `ComfyUI/output/<output_folder>/` 目录下。
4. **扩充或修改动作库**：直接用记事本编辑 `ComfyUI/models/loras/poses_library_70.json` 即可，无需改动工作流连线。
5. **Anima Turbo 推荐采样参数**：`Steps: 8~12`、`CFG: 1.0`、`Sampler: euler`、`Scheduler: simple`。
