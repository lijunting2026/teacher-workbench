#!/usr/bin/env python3
"""生成教师工作台「晨光教室」品牌氛围视频。

产物：
- demo/assets/brand-ambient.mp4
- demo/assets/brand-ambient-poster.jpg

视频为 8 秒无缝循环，1280×720，24fps，无音轨。所有画面均由程序绘制，
不依赖网络素材；修改配色或时长后可重复运行本脚本。
"""

from __future__ import annotations

import math
import random
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = ROOT / "demo" / "assets"
VIDEO_PATH = ASSET_DIR / "brand-ambient.mp4"
POSTER_PATH = ASSET_DIR / "brand-ambient-poster.jpg"

WIDTH = 1280
HEIGHT = 720
FPS = 24
DURATION = 8
FRAME_COUNT = FPS * DURATION
LOW_W = 320
LOW_H = 180

GOLD = (231, 198, 139)
WARM = (214, 156, 76)
DEEP = (7, 22, 18)


def smoothstep(value: float) -> float:
    value = max(0.0, min(1.0, value))
    return value * value * (3 - 2 * value)


def make_base() -> Image.Image:
    """低分辨率渐变底图，放大后得到柔和、无断层的绿色纸张感。"""
    x = np.linspace(0.0, 1.0, LOW_W, dtype=np.float32)[None, :]
    y = np.linspace(0.0, 1.0, LOW_H, dtype=np.float32)[:, None]

    top = np.array([13, 43, 36], dtype=np.float32)
    bottom = np.array([4, 16, 13], dtype=np.float32)
    mid = np.array([25, 76, 63], dtype=np.float32)

    arr = top[None, None, :] * (1 - y[..., None]) + bottom[None, None, :] * y[..., None]
    arr = np.broadcast_to(arr, (LOW_H, LOW_W, 3)).copy()
    diagonal = np.exp(-(((x - 0.78) / 0.54) ** 2 + ((y - 0.08) / 0.46) ** 2))
    arr += (mid - top) * diagonal[..., None] * 0.95

    sun = np.sqrt(((x - 0.83) / 0.36) ** 2 + ((y - 0.15) / 0.34) ** 2)
    sun_glow = np.clip(1 - sun, 0, 1) ** 2.2
    arr += np.array([146, 96, 39], dtype=np.float32) * sun_glow[..., None] * 0.86

    floor_glow = np.exp(-(((x - 0.57) / 0.33) ** 2 + ((y - 0.72) / 0.21) ** 2))
    arr += np.array([58, 37, 17], dtype=np.float32) * floor_glow[..., None] * 0.62

    lower_dim = np.clip((y - 0.58) / 0.42, 0, 1) ** 1.5
    arr *= 1 - lower_dim[..., None] * 0.22

    rng = np.random.default_rng(20261207)
    arr += rng.normal(0, 1.65, (LOW_H, LOW_W, 1))
    arr = np.uint8(np.clip(arr, 0, 255))
    image = Image.fromarray(arr, "RGB").resize((WIDTH, HEIGHT), Image.Resampling.BICUBIC)
    return image.filter(ImageFilter.GaussianBlur(0.35))


def add_window_frame(base: Image.Image) -> Image.Image:
    """把抽象窗格作为很轻的建筑线条，给画面一个“教室”的暗示。"""
    overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    x_lines = [752, 928, 1104, 1280]
    y_lines = [-28, 168, 364, 560]
    for x in x_lines:
        draw.line([(x, -40), (x, 590)], fill=(0, 0, 0, 42), width=5)
        draw.line([(x, -40), (x, 590)], fill=(*GOLD, 34), width=1)
    for y in y_lines:
        draw.line([(724, y), (1285, y)], fill=(0, 0, 0, 42), width=5)
        draw.line([(724, y), (1285, y)], fill=(*GOLD, 30), width=1)

    draw.line([(724, 560), (1285, 560)], fill=(*GOLD, 52), width=2)
    draw.line([(724, 568), (1285, 568)], fill=(0, 0, 0, 32), width=7)
    draw.arc([820, 16, 1460, 860], 180, 270, fill=(*GOLD, 17), width=2)

    return Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB")


def make_ray_layer(phase: float) -> Image.Image:
    """四束高度柔化的斜向晨光，周期性摆动，确保首尾可无缝循环。"""
    layer = Image.new("RGBA", (LOW_W, LOW_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    origin_x, origin_y = LOW_W * 1.02, -LOW_H * 0.12

    for index in range(4):
        base_angle = math.radians(122 + index * 8.5)
        spread = math.radians(1.2 + index * 0.42)
        wobble = math.sin(phase + index * 1.35) * math.radians(1.2)
        length = LOW_W * 2.3
        start = base_angle + wobble - spread
        end = base_angle + wobble + spread
        p2 = (origin_x + math.cos(start) * length, origin_y + math.sin(start) * length)
        p3 = (origin_x + math.cos(end) * length, origin_y + math.sin(end) * length)
        alpha = 22 + index * 5
        draw.polygon([(origin_x, origin_y), p2, p3], fill=(*WARM, alpha))

    layer = layer.filter(ImageFilter.GaussianBlur(5.2))
    return layer.resize((WIDTH, HEIGHT), Image.Resampling.BICUBIC)


PARTICLES = []
rng_particles = random.Random(8127)
for index in range(44):
    PARTICLES.append(
        {
            "x": rng_particles.uniform(0.32, 0.97),
            "y": rng_particles.uniform(0.07, 0.9),
            "radius": rng_particles.choice([0.35, 0.45, 0.55, 0.7, 0.85, 1.05]),
            "phase_x": rng_particles.uniform(0, math.tau),
            "phase_y": rng_particles.uniform(0, math.tau),
            "amp_x": rng_particles.uniform(0.003, 0.016),
            "amp_y": rng_particles.uniform(0.005, 0.021),
            "alpha": rng_particles.randint(12, 38),
        }
    )


def make_dust_layer(phase: float) -> Image.Image:
    """粉笔尘：只做轻微漂移和呼吸，不形成可识别的闪烁点。"""
    layer = Image.new("RGBA", (LOW_W, LOW_H), (0, 0, 0, 0))
    glow = Image.new("RGBA", (LOW_W, LOW_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    glow_draw = ImageDraw.Draw(glow)

    for particle in PARTICLES:
        x = (particle["x"] + particle["amp_x"] * math.sin(phase + particle["phase_x"])) * LOW_W
        y = (particle["y"] + particle["amp_y"] * math.cos(phase + particle["phase_y"])) * LOW_H
        twinkle = 0.58 + 0.42 * math.sin(phase * 2 + particle["phase_x"])
        alpha = max(4, int(particle["alpha"] * twinkle))
        radius = particle["radius"] * (0.9 + 0.12 * math.sin(phase + particle["phase_y"]))
        box = [x - radius, y - radius, x + radius, y + radius]
        draw.ellipse(box, fill=(244, 224, 188, alpha))
        if particle["radius"] > 0.75:
            halo = radius * 3.6
            glow_draw.ellipse([x - halo, y - halo, x + halo, y + halo], fill=(*GOLD, max(1, alpha // 7)))

    dust = Image.alpha_composite(glow.filter(ImageFilter.GaussianBlur(2.4)), layer)
    dust = dust.filter(ImageFilter.GaussianBlur(0.42))
    return dust.resize((WIDTH, HEIGHT), Image.Resampling.BICUBIC)


def make_vignette() -> Image.Image:
    x = np.linspace(0.0, 1.0, LOW_W, dtype=np.float32)[None, :]
    y = np.linspace(0.0, 1.0, LOW_H, dtype=np.float32)[:, None]
    edge = np.maximum(np.abs(x - 0.5) * 2.0, np.abs(y - 0.5) * 2.0)
    alpha = np.clip((edge - 0.26) / 0.74, 0, 1) ** 1.85 * 132
    alpha += np.clip((y - 0.52) / 0.48, 0, 1) ** 2 * 28
    arr = np.zeros((LOW_H, LOW_W, 4), dtype=np.uint8)
    arr[..., 3] = np.uint8(np.clip(alpha, 0, 180))
    return Image.fromarray(arr, "RGBA").resize((WIDTH, HEIGHT), Image.Resampling.BICUBIC)


def make_frame(base: Image.Image, vignette: Image.Image, phase: float) -> Image.Image:
    frame = base.convert("RGBA")
    frame = Image.alpha_composite(frame, make_ray_layer(phase))
    frame = Image.alpha_composite(frame, make_dust_layer(phase))
    frame = frame.convert("RGB")

    margin = int(round(8 + 5 * math.sin(phase)))
    margin = max(3, margin)
    frame = frame.crop((margin, margin, WIDTH - margin, HEIGHT - margin)).resize(
        (WIDTH, HEIGHT), Image.Resampling.BICUBIC
    )
    frame = Image.alpha_composite(frame.convert("RGBA"), vignette).convert("RGB")
    return frame


def main() -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("未找到 ffmpeg，请先安装并加入 PATH")

    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    base = add_window_frame(make_base())
    vignette = make_vignette()

    with tempfile.TemporaryDirectory(prefix="teacher-workbench-video-") as temp:
        temp_dir = Path(temp)
        poster_frame = None
        for index in range(FRAME_COUNT):
            phase = math.tau * index / FRAME_COUNT
            frame = make_frame(base, vignette, phase)
            frame.save(temp_dir / f"{index:04d}.jpg", quality=93, subsampling=0)
            if index == 34:
                poster_frame = frame.copy()

        if poster_frame is None:
            poster_frame = make_frame(base, vignette, 0)
        poster_frame.save(POSTER_PATH, quality=90, subsampling=0)

        command = [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-framerate",
            str(FPS),
            "-i",
            str(temp_dir / "%04d.jpg"),
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-crf",
            "20",
            "-profile:v",
            "high",
            "-level",
            "4.0",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(VIDEO_PATH),
        ]
        subprocess.run(command, check=True)

    print(f"视频：{VIDEO_PATH} ({VIDEO_PATH.stat().st_size / 1024 / 1024:.2f} MB)")
    print(f"海报：{POSTER_PATH} ({POSTER_PATH.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
