"""
Anima / ComfyUI 角色多动作批量生成辅助节点（零第三方依赖）
- PosePromptNode: 接收角色外貌根节点 + 上一个动作队列，输出可扩展动作队列；支持单独开关和单独覆盖出图张数
- PoseBatchExpander: 将动作队列按自定义张数展开为 ComfyUI 原生列表（逐张执行，6GB显存不爆显存），自动生成独立种子与按动作命名的文件前缀
- PoseGridOverview: 自动收集本轮所有生成图，拼成带中文动作标签的总览图并输出到同一保存目录
"""

import math
import os
import re
import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFont


def _sanitize_name(name: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*]+', "_", (name or "pose").strip())
    return cleaned or "pose"


def _load_cjk_font(size: int = 20):
    candidates = [
        # Windows
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        r"C:\Windows\Fonts\simsun.ttc",
        r"C:\Windows\Fonts\arial.ttf",
        # macOS
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        # Linux
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for fp in candidates:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size)
            except Exception:
                pass
    return ImageFont.load_default()


class PosePromptNode:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "character_prompt": ("STRING", {"forceInput": True}),
                "enabled": ("BOOLEAN", {"default": True}),
                "pose_name": ("STRING", {"default": "01_pose", "multiline": False}),
                "pose_prompt": ("STRING", {"default": "", "multiline": True}),
                "images_count": (
                    "INT",
                    {
                        "default": 0,
                        "min": 0,
                        "max": 50,
                        "step": 1,
                        "tooltip": "0 表示使用全局默认张数；>0 则单独覆盖该动作的生成张数",
                    },
                ),
            },
            "optional": {
                "prev_queue": ("POSE_QUEUE",),
            },
        }

    RETURN_TYPES = ("POSE_QUEUE",)
    RETURN_NAMES = ("pose_queue",)
    FUNCTION = "append_pose"
    CATEGORY = "AI娘批量工作流 / Pose Batch"

    def append_pose(
        self,
        character_prompt: str,
        enabled: bool,
        pose_name: str,
        pose_prompt: str,
        images_count: int,
        prev_queue=None,
    ):
        queue = list(prev_queue) if prev_queue else []
        if enabled and pose_prompt.strip():
            queue.append(
                {
                    "character_prompt": character_prompt.strip(),
                    "pose_name": _sanitize_name(pose_name),
                    "pose_prompt": pose_prompt.strip(),
                    "images_count": int(images_count),
                }
            )
        return (queue,)


class PoseBatchExpander:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "pose_queue": ("POSE_QUEUE",),
                "images_per_pose": (
                    "INT",
                    {
                        "default": 1,
                        "min": 1,
                        "max": 50,
                        "step": 1,
                        "tooltip": "默认每个启用的动作生成多少张图（逐张运行，不爆显存）",
                    },
                ),
                "base_seed": (
                    "INT",
                    {
                        "default": 1000,
                        "min": 0,
                        "max": 0xFFFFFFFFFFFFFFFF,
                        "control_after_generate": True,
                    },
                ),
                "seed_step": (
                    "INT",
                    {
                        "default": 1,
                        "min": 0,
                        "max": 100000,
                        "step": 1,
                        "tooltip": "每张图递增的种子步长（0 表示所有动作复用同一基础种子）",
                    },
                ),
                "output_folder": (
                    "STRING",
                    {"default": "pose_batch/DeepSeek", "multiline": False},
                ),
                "common_suffix": (
                    "STRING",
                    {
                        "default": "clean bright studio background, soft natural lighting, detailed anime illustration",
                        "multiline": True,
                    },
                ),
            }
        }

    RETURN_TYPES = ("STRING", "INT", "STRING")
    RETURN_NAMES = ("prompt", "seed", "filename_prefix")
    OUTPUT_IS_LIST = (True, True, True)
    FUNCTION = "expand"
    CATEGORY = "AI娘批量工作流 / Pose Batch"

    def expand(
        self,
        pose_queue,
        images_per_pose: int,
        base_seed: int,
        seed_step: int,
        output_folder: str,
        common_suffix: str,
    ):
        if not pose_queue:
            raise ValueError("动作队列为空！请至少启用（enabled=True）一个动作节点。")

        prompts = []
        seeds = []
        prefixes = []

        folder = (output_folder or "pose_batch").strip().strip("/\\")
        suffix = (common_suffix or "").strip()
        global_idx = 0

        for item in pose_queue:
            count = item["images_count"] if item["images_count"] > 0 else int(images_per_pose)
            parts = [p for p in [item["character_prompt"], item["pose_prompt"], suffix] if p]
            full_prompt = ", ".join(parts)
            prefix = f"{folder}/{item['pose_name']}" if folder else item["pose_name"]

            for _ in range(count):
                prompts.append(full_prompt)
                seeds.append((int(base_seed) + global_idx * int(seed_step)) % 0xFFFFFFFFFFFFFFFF)
                prefixes.append(prefix)
                global_idx += 1

        return (prompts, seeds, prefixes)


class PoseGridOverview:
    INPUT_IS_LIST = True

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "images": ("IMAGE",),
                "filename_prefix": ("STRING", {"forceInput": True}),
                "columns": (
                    "INT",
                    {"default": 5, "min": 1, "max": 10, "step": 1},
                ),
                "cell_width": (
                    "INT",
                    {"default": 400, "min": 160, "max": 1024, "step": 16},
                ),
                "grid_filename": (
                    "STRING",
                    {"default": "00_总览拼图", "multiline": False},
                ),
            }
        }

    RETURN_TYPES = ("IMAGE", "STRING")
    RETURN_NAMES = ("grid_image", "grid_prefix")
    FUNCTION = "make_grid"
    CATEGORY = "AI娘批量工作流 / Pose Batch"

    def make_grid(self, images, filename_prefix, columns, cell_width, grid_filename):
        cols = max(1, int(columns[0]))
        cw = max(160, int(cell_width[0]))
        gname = _sanitize_name(grid_filename[0] if grid_filename else "00_总览拼图")

        # Flatten list of image batches into individual PIL images + labels
        pil_items = []
        folder = ""
        for idx, img_tensor in enumerate(images):
            pref = filename_prefix[idx] if idx < len(filename_prefix) else (filename_prefix[0] if filename_prefix else "")
            pref_norm = pref.replace("\\", "/")
            if not folder and "/" in pref_norm:
                folder = pref_norm.rsplit("/", 1)[0]
            label_base = pref_norm.rsplit("/", 1)[-1] if pref_norm else f"#{idx + 1:02d}"

            arr = img_tensor.detach().cpu().numpy()
            if arr.ndim == 3:
                arr = arr[None, ...]
            for b in range(arr.shape[0]):
                rgb = np.clip(arr[b] * 255.0, 0, 255).astype(np.uint8)
                pil_items.append((label_base, Image.fromarray(rgb, mode="RGB")))

        if not pil_items:
            raise ValueError("没有收到任何生成的图片，无法拼图。")

        # Add index suffix when same pose appears multiple times
        counts = {}
        for lbl, _ in pil_items:
            counts[lbl] = counts.get(lbl, 0) + 1
        seen = {}
        labeled_items = []
        for lbl, im in pil_items:
            seen[lbl] = seen.get(lbl, 0) + 1
            disp = f"{lbl} ({seen[lbl]})" if counts[lbl] > 1 else lbl
            labeled_items.append((disp, im))

        first_w, first_h = labeled_items[0][1].size
        ch = max(160, int(round(cw * first_h / max(1, first_w))))
        pad = 14
        label_h = 38
        actual_cols = min(cols, len(labeled_items))
        rows = math.ceil(len(labeled_items) / actual_cols)

        W = actual_cols * cw + (actual_cols + 1) * pad
        H = rows * (ch + label_h) + (rows + 1) * pad
        canvas = Image.new("RGB", (W, H), (20, 22, 28))
        draw = ImageDraw.Draw(canvas)
        font = _load_cjk_font(20)

        for idx, (disp, im) in enumerate(labeled_items):
            r, c = divmod(idx, actual_cols)
            thumb = im.copy()
            thumb.thumbnail((cw, ch), Image.Resampling.LANCZOS)
            x = pad + c * (cw + pad)
            y = pad + r * (ch + label_h + pad)
            ox = x + (cw - thumb.width) // 2
            oy = y + (ch - thumb.height) // 2
            canvas.paste(thumb, (ox, oy))
            draw.rectangle([x, y + ch, x + cw, y + ch + label_h], fill=(35, 39, 48))
            draw.text((x + 10, y + ch + 8), disp, fill=(245, 248, 255), font=font)

        grid_np = np.asarray(canvas, dtype=np.float32) / 255.0
        grid_tensor = torch.from_numpy(grid_np).unsqueeze(0)
        grid_prefix = f"{folder}/{gname}" if folder else gname
        return (grid_tensor, grid_prefix)


class DepthPoseFolderBatch:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "character_prompt": ("STRING", {"forceInput": True}),
                "depth_folder": (
                    "STRING",
                    {
                        "default": "depth_poses",
                        "multiline": False,
                        "tooltip": "放置深度图（Depth Map）的文件夹路径，支持 png/jpg/webp；可填绝对路径或 ComfyUI/input 下的相对路径",
                    },
                ),
                "width": ("INT", {"default": 864, "min": 512, "max": 1536, "step": 16}),
                "height": ("INT", {"default": 1152, "min": 512, "max": 1536, "step": 16}),
                "images_per_pose": ("INT", {"default": 1, "min": 1, "max": 50, "step": 1}),
                "base_seed": (
                    "INT",
                    {
                        "default": 202601,
                        "min": 0,
                        "max": 0xFFFFFFFFFFFFFFFF,
                        "control_after_generate": True,
                    },
                ),
                "seed_step": ("INT", {"default": 1, "min": 0, "max": 100000, "step": 1}),
                "output_folder": (
                    "STRING",
                    {"default": "depth_batch/Claude_ixy", "multiline": False},
                ),
                "common_suffix": (
                    "STRING",
                    {
                        "default": "full body, clean bright background, soft natural lighting, detailed anime illustration",
                        "multiline": True,
                    },
                ),
                "normalize_depth": (
                    "BOOLEAN",
                    {
                        "default": False,
                        "tooltip": "关闭（推荐）保留原图平滑深度梯度；仅当深度图整体发灰反差极低时再开启",
                    },
                ),
            }
        }

    RETURN_TYPES = ("IMAGE", "STRING", "INT", "STRING")
    RETURN_NAMES = ("depth_image", "prompt", "seed", "filename_prefix")
    OUTPUT_IS_LIST = (True, True, True, True)
    FUNCTION = "load_batch"
    CATEGORY = "AI娘批量工作流 / Pose Batch"

    def load_batch(
        self,
        character_prompt: str,
        depth_folder: str,
        width: int,
        height: int,
        images_per_pose: int,
        base_seed: int,
        seed_step: int,
        output_folder: str,
        common_suffix: str,
        normalize_depth: bool = False,
    ):
        from PIL import ImageOps

        folder_path = (depth_folder or "").strip()
        if not os.path.isabs(folder_path):
            comfy_input = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "input"))
            folder_path = os.path.join(comfy_input, folder_path)

        if not os.path.isdir(folder_path):
            raise ValueError(f"深度图文件夹不存在：{folder_path}")

        exts = (".png", ".jpg", ".jpeg", ".webp", ".bmp")
        files = sorted(
            fn for fn in os.listdir(folder_path)
            if fn.lower().endswith(exts) and not fn.startswith("00_")
        )
        if not files:
            raise ValueError(f"深度图文件夹里没有图片：{folder_path}")

        depth_images = []
        prompts = []
        seeds = []
        prefixes = []

        out_dir = (output_folder or "depth_batch").strip().strip("/\\")
        # Auto-extract lightweight English pose + camera angle hints from Chinese or original ai-pose-gallery-zh filenames
        pose_keyword_map = [
            ("后仰坐", "sitting on floor, leaning back on hands"),
            ("单膝立起", "one knee raised"),
            ("女孩坐", "sitting on floor, wariza, w-sitting"),
            ("侧坐", "sitting on floor, side sitting"),
            ("抬腿", "legs up, both legs raised, leaning back on hands"),
            ("举腿", "legs up, raised legs"),
            ("一字马", "standing split, leg up"),
            ("分腿", "spread legs"),
            ("张开", "spread legs"),
            ("并腿", "legs together"),
            ("跪立", "kneeling, upright torso"),
            ("跪坐", "kneeling, seiza"),
            ("跪姿", "kneeling"),
            ("蹲姿", "squatting, crouching low"),
            ("前倾", "leaning forward, bending over slightly"),
            ("后仰", "leaning back, arching back"),
            ("趴卧", "lying on stomach, prone"),
            ("仰卧", "lying on back"),
            ("躺姿", "lying"),
            ("坐姿", "sitting"),
            ("站姿", "standing"),
            ("撑地", "hands on floor"),
            ("举手", "arms up"),
            ("剪刀手", "peace sign"),
            ("对立式平衡", "contrapposto"),
            ("手扶腰", "hand on hip"),
            ("手扶膝", "hands on knees"),
            ("双手扶腿", "hands on thighs"),
            ("扭身", "twisting torso, looking back"),
            ("跳跃", "jumping, in midair"),
            ("背面", "from behind, back view"),
            ("侧面", "from side, side view, profile"),
            ("斜侧", "three-quarter view"),
            ("斜前", "three-quarter view"),
            ("俯视", "from above, high angle"),
            ("仰视", "from below, low angle"),
            ("正面", "front view"),
            ("_back", "from behind, back view"),
            ("_side", "from side, side view, profile"),
            ("_diag", "three-quarter view"),
            ("_high", "from above, high angle"),
            ("_low", "from below, low angle"),
            ("_front", "front view"),
        ]

        global_idx = 0
        for fn in files:
            fp = os.path.join(folder_path, fn)
            im = ImageOps.exif_transpose(Image.open(fp)).convert("RGB")
            # Resize preserving aspect ratio and pad with dark background (far depth)
            im = ImageOps.pad(im, (int(width), int(height)), method=Image.Resampling.LANCZOS, color=(20, 20, 20))
            raw_arr = np.asarray(im, dtype=np.float32)
            if normalize_depth:
                lo, hi = float(np.percentile(raw_arr, 15)), float(np.percentile(raw_arr, 99.5))
                out_arr = np.clip((raw_arr - lo) / max(1.0, hi - lo), 0.0, 1.0).astype(np.float32)
            else:
                out_arr = np.clip(raw_arr / 255.0, 0.0, 1.0).astype(np.float32)
            tensor = torch.from_numpy(out_arr).unsqueeze(0)

            stem = _sanitize_name(os.path.splitext(fn)[0])
            stem_lower = stem.lower()
            auto_tags = [en for kw, en in pose_keyword_map if kw in stem_lower]
            pose_hint = ", ".join(dict.fromkeys(auto_tags))
            parts = [p for p in [character_prompt.strip(), pose_hint, (common_suffix or "").strip()] if p]
            full_prompt = ", ".join(parts)
            prefix = f"{out_dir}/{stem}" if out_dir else stem

            for _ in range(int(images_per_pose)):
                depth_images.append(tensor)
                prompts.append(full_prompt)
                seeds.append((int(base_seed) + global_idx * int(seed_step)) % 0xFFFFFFFFFFFFFFFF)
                prefixes.append(prefix)
                global_idx += 1

        return (depth_images, prompts, seeds, prefixes)


class PoseLibraryBatch:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "character_prompt": ("STRING", {"forceInput": True}),
                "library_file": (
                    "STRING",
                    {
                        "default": "models/loras/poses_library_70.json",
                        "multiline": False,
                        "tooltip": "动作库 JSON 文件路径（支持相对 ComfyUI 根目录的路径或绝对路径，包含 id / category / name / prompt）",
                    },
                ),
                "pose_range": (
                    "STRING",
                    {
                        "default": "1-10",
                        "multiline": False,
                        "tooltip": "选择要跑的动作编号：支持 all、范围 1-10、单选 1,5,16、或混写 1-5,18,22-25",
                    },
                ),
                "category_filter": (
                    ["全部", "站姿", "坐姿", "侧坐", "蹲姿", "跪立", "前倾", "趴卧", "仰卧", "侧卧", "扭身", "特殊"],
                    {"default": "全部"},
                ),
                "images_per_pose": ("INT", {"default": 1, "min": 1, "max": 50, "step": 1}),
                "base_seed": (
                    "INT",
                    {
                        "default": 202601,
                        "min": 0,
                        "max": 0xFFFFFFFFFFFFFFFF,
                        "control_after_generate": True,
                    },
                ),
                "seed_step": ("INT", {"default": 1, "min": 0, "max": 100000, "step": 1}),
                "output_folder": (
                    "STRING",
                    {"default": "pose_lib/Claude_ixy_barefoot", "multiline": False},
                ),
                "common_suffix": (
                    "STRING",
                    {
                        "default": "clean simple bright indoor studio floor background, soft natural lighting, detailed anime illustration",
                        "multiline": True,
                    },
                ),
            }
        }

    RETURN_TYPES = ("STRING", "INT", "STRING")
    RETURN_NAMES = ("prompt", "seed", "filename_prefix")
    OUTPUT_IS_LIST = (True, True, True)
    FUNCTION = "select_poses"
    CATEGORY = "AI娘批量工作流 / Pose Batch"

    def select_poses(
        self,
        character_prompt: str,
        library_file: str,
        pose_range: str,
        category_filter: str,
        images_per_pose: int,
        base_seed: int,
        seed_step: int,
        output_folder: str,
        common_suffix: str,
    ):
        import json as _json

        comfy_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        raw_path = (library_file or "").strip().strip('"').strip("'")
        candidates = []
        if raw_path:
            candidates.append(raw_path)
            if not os.path.isabs(raw_path):
                candidates.append(os.path.join(comfy_root, raw_path))
            base_name = os.path.basename(raw_path.replace("\\", "/"))
            if base_name:
                candidates.append(os.path.join(comfy_root, "models", "loras", base_name))
                candidates.append(os.path.join(os.path.dirname(__file__), base_name))
        else:
            candidates.append(os.path.join(comfy_root, "models", "loras", "poses_library_70.json"))

        fpath = next((p for p in candidates if os.path.isfile(p)), "")
        if not fpath:
            raise ValueError(
                f"动作库文件不存在：{raw_path}\n"
                f"已自动查找路径：{candidates}\n"
                "请确认 poses_library_70.json 已放在 ComfyUI/models/loras/ 目录下。"
            )

        with open(fpath, "r", encoding="utf-8") as f:
            entries = _json.load(f)

        by_id = {int(e["id"]): e for e in entries}
        all_ids = [int(e["id"]) for e in entries]

        spec = (pose_range or "all").strip().lower().replace("，", ",").replace(" ", "")
        selected_ids = []
        if spec in ("", "all", "*"):
            selected_ids = list(all_ids)
        else:
            for token in spec.split(","):
                if not token:
                    continue
                if "-" in token:
                    parts = token.split("-", 1)
                    a, b = int(parts[0]), int(parts[1])
                    step = 1 if b >= a else -1
                    for i in range(a, b + step, step):
                        if i in by_id:
                            selected_ids.append(i)
                else:
                    i = int(token)
                    if i in by_id:
                        selected_ids.append(i)

        # Deduplicate preserving user order, then apply optional category filter
        ordered_unique = list(dict.fromkeys(selected_ids))
        chosen = []
        for pid in ordered_unique:
            item = by_id[pid]
            if category_filter and category_filter != "全部":
                if item.get("category") != category_filter:
                    continue
            chosen.append(item)

        if not chosen:
            raise ValueError(f"未匹配到任何动作！请检查 pose_range='{pose_range}' 和 category_filter='{category_filter}'。")

        prompts = []
        seeds = []
        prefixes = []

        folder = (output_folder or "pose_lib").strip().strip("/\\")
        suffix = (common_suffix or "").strip()
        char_clean = (character_prompt or "").strip()

        global_idx = 0
        for item in chosen:
            pose_text = (item.get("prompt") or "").strip()
            pname = _sanitize_name(item.get("name") or f"pose_{item['id']:02d}")
            parts = [p for p in [char_clean, pose_text, suffix] if p]
            full_prompt = ", ".join(parts)
            prefix = f"{folder}/{pname}" if folder else pname

            for _ in range(int(images_per_pose)):
                prompts.append(full_prompt)
                seeds.append((int(base_seed) + global_idx * int(seed_step)) % 0xFFFFFFFFFFFFFFFF)
                prefixes.append(prefix)
                global_idx += 1

        return (prompts, seeds, prefixes)


NODE_CLASS_MAPPINGS = {
    "PosePromptNode": PosePromptNode,
    "PoseBatchExpander": PoseBatchExpander,
    "PoseGridOverview": PoseGridOverview,
    "DepthPoseFolderBatch": DepthPoseFolderBatch,
    "PoseLibraryBatch": PoseLibraryBatch,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "PosePromptNode": "动作节点 (Pose Node)",
    "PoseBatchExpander": "动作批量展开器 (Pose Batch Expander)",
    "PoseGridOverview": "批量总览拼图 (Pose Grid Overview)",
    "DepthPoseFolderBatch": "深度图文件夹批量控姿 (Depth Pose Folder Batch)",
    "PoseLibraryBatch": "70动作库批量选择器 (Pose Library Batch)",
}
