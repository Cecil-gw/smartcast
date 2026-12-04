from __future__ import annotations

import re
from dataclasses import dataclass

from core.device_info import DeviceInfo
from core.encoder_detector import CodecCandidate


BITRATE_TIERS = (8, 12, 16, 24, 32, 48, 64, 96, 128)
_RESOLUTION_RE = re.compile(r"(\d+)\s*[x×]\s*(\d+)", re.I)


@dataclass(frozen=True)
class BitrateRecommendation:
    mbps: int
    summary: str
    detail: str
    codec: str
    hardware: bool
    pixels_million: float


def recommend_bitrate(
    device: DeviceInfo,
    candidates: list[CodecCandidate] | None,
    requested_codec: str = "auto",
    resolution: str = "original",
) -> BitrateRecommendation | None:
    native = _parse_resolution(device.resolution)
    effective_width, effective_height, resolution_label = _effective_resolution(native, resolution)
    pixels_million = (effective_width * effective_height) / 1_000_000 if effective_width and effective_height else 2.07

    selected = _select_codec(candidates or [], requested_codec)
    if selected is None:
        return None
    codec, hardware, encoder_note = selected
    if hardware:
        factor = 9.0 if codec == "H.265" else 14.0
    else:
        factor = 5.0
    raw_mbps = pixels_million * factor
    mbps = min(BITRATE_TIERS, key=lambda value: abs(value - raw_mbps))
    if not hardware:
        mbps = min(mbps, 16)
    mbps = max(8, min(128, mbps))
    detail = f"{resolution_label} · {codec} {'硬件' if hardware else '软件'}编码 · 约 {pixels_million:.1f} MP"
    if encoder_note:
        detail += f"（{encoder_note}）"
    return BitrateRecommendation(
        mbps=mbps,
        summary=f"推荐 {mbps} Mbps",
        detail=detail,
        codec=codec,
        hardware=hardware,
        pixels_million=pixels_million,
    )


def _parse_resolution(text: str) -> tuple[int, int] | None:
    match = _RESOLUTION_RE.search(text or "")
    if not match:
        return None
    width, height = int(match.group(1)), int(match.group(2))
    return (width, height) if width > 0 and height > 0 else None


def _effective_resolution(native: tuple[int, int] | None, resolution: str) -> tuple[int, int, str]:
    resolution = str(resolution or "original").lower().replace("p", "").strip()
    if native:
        native_long = max(native)
        native_short = min(native)
    else:
        native_long, native_short = 1920, 1080
    if resolution.isdigit():
        requested_long = int(resolution)
        scale = min(1.0, requested_long / native_long)
        width = max(1, round(native[0] * scale))
        height = max(1, round(native[1] * scale))
        return width, height, f"长边 {requested_long}px（约 {width}×{height}）"
    if native:
        return native[0], native[1], f"原生 {native[0]}×{native[1]}"
    return 1920, 1080, "原始分辨率（估算 1080p）"


def _select_codec(candidates: list[CodecCandidate], requested: str) -> tuple[str, bool, str] | None:
    requested = (requested or "auto").strip()
    if not candidates:
        codec = requested if requested in {"H.264", "H.265"} else "H.264"
        return codec, True, "编码器尚未检测，按硬件编码估算"
    aliases = {"h.264": "H.264", "h.265": "H.265", "h264": "H.264", "h265": "H.265", "hevc": "H.265"}
    wanted = aliases.get(requested.lower(), requested)
    if wanted in {"H.264", "H.265"}:
        matches = [item for item in candidates if item.codec == wanted]
        if not matches:
            return None
        best = max(matches, key=lambda item: (item.hardware, item.priority, item.encoder))
        return best.codec, best.hardware, best.encoder
    supported = [item for item in candidates if item.codec in {"H.264", "H.265"}]
    if not supported:
        return None
    best = max(supported, key=lambda item: (item.hardware, item.priority, item.encoder))
    return best.codec, best.hardware, best.encoder


@dataclass(frozen=True)
class AutoTuning:
    """启动投屏时自动匹配出的实际参数。"""

    resolution: str
    fps: int
    reason: str


def auto_tune(device: DeviceInfo, resolution: str, fps: int) -> AutoTuning:
    """按设备屏幕尺寸自动匹配投屏参数。

    规则（仅在用户选择「自动」时生效）：
    - 分辨率 auto：屏幕长边 > 1080 时限制到 1080，兼顾清晰度与解码压力；
    - 帧率 0（不限制）或 > 90：自动收敛到 60，避免软件解码压力过大导致模糊。
    用户显式填写的数值一律尊重，不做覆盖。
    """
    reasons: list[str] = []

    tuned_resolution = (resolution or "").lower().replace("p", "")
    if tuned_resolution in {"auto", ""}:
        # 一切以原生投屏为基准：始终按设备原生分辨率抓屏，
        # 降采样会让放大后的窗口比原始画面更模糊
        tuned_resolution = "original"
        native = _parse_resolution(device.resolution)
        if native:
            reasons.append(f"保持原生分辨率（{native[0]}×{native[1]}）")

    tuned_fps = int(fps or 0)
    if tuned_fps <= 0:
        tuned_fps = 60
        reasons.append("帧率 60（不限制）")
    elif tuned_fps > 90:
        # >90fps 对软解压力极大，自动收敛到 60
        tuned_fps = 60
        reasons.append(f"帧率 {fps} → 60")

    return AutoTuning(tuned_resolution, tuned_fps, "、".join(reasons) if reasons else "")


@dataclass(frozen=True)
class EffectiveCastParams:
    """启动投屏时实际生效的参数（存储配置保持不变）。"""

    resolution: str
    fps: int
    bitrate_mbps: int
    reason: str = ""
    bitrate_auto_raised: bool = False


def effective_cast_parameters(
    device: DeviceInfo,
    candidates: list[CodecCandidate] | None,
    parameters: dict,
    selected_codec: str = "auto",
) -> EffectiveCastParams:
    """计算一次投屏真正使用的参数：分辨率/帧率收敛 + 码率质量下限。

    低码率（如默认 8 Mbps）叠加不限帧率会让画面长时间模糊；
    这里只在启动时抬高实际使用的码率，不回写 settings.json / devices.json。
    """
    raw_resolution = str(parameters.get("resolution", "original"))
    raw_fps = int(parameters.get("fps", 0))
    stored_bitrate = max(8, min(128, int(parameters.get("bitrate_mbps", 8))))
    tuning = auto_tune(device, raw_resolution, raw_fps)

    reasons: list[str] = []
    if tuning.reason:
        reasons.append(tuning.reason)

    # 虚拟显示器按目标分辨率重新渲染，推荐码率也应按目标分辨率估算
    bitrate_resolution = tuning.resolution
    virtual = _normalize_virtual_display(parameters.get("virtual_display", ""))
    if virtual:
        bitrate_resolution = _virtual_long_edge(virtual)
        reasons.append(f"超清虚拟显示器 {virtual}（按目标分辨率重新渲染）")

    bitrate = stored_bitrate
    raised = False
    recommendation = recommend_bitrate(
        device, candidates, (selected_codec or "auto"), bitrate_resolution
    )
    if recommendation is not None and recommendation.mbps > bitrate:
        bitrate = recommendation.mbps
        raised = True
        reasons.append(
            f"码率提升至 {bitrate} Mbps（原 {stored_bitrate}，避免低码率长时间模糊）"
        )

    return EffectiveCastParams(
        resolution=tuning.resolution,
        fps=tuning.fps,
        bitrate_mbps=bitrate,
        reason="、".join(reasons),
        bitrate_auto_raised=raised,
    )


_VIRTUAL_DISPLAY_RE = re.compile(r"^(\d{2,5})x(\d{2,5})(?:/(\d{2,4}))?$")


def _normalize_virtual_display(value: object) -> str:
    """校验虚拟显示器参数，返回 `宽x高[/dpi]` 或空串。"""
    text = str(value or "").strip().lower()
    match = _VIRTUAL_DISPLAY_RE.match(text)
    if not match:
        return ""
    width, height, dpi = int(match.group(1)), int(match.group(2)), match.group(3)
    if width < 480 or height < 480 or width * height > 8_400_000:
        return ""
    return f"{width}x{height}/{dpi}" if dpi else f"{width}x{height}"


def _virtual_long_edge(virtual: str) -> str:
    return max(int(part) for part in virtual.split("/")[0].split("x"))
