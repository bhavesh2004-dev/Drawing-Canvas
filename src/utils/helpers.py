# =============================================================================
# src/utils/helpers.py
# =============================================================================
# Shared utility functions used by multiple modules.
# Keep these pure (no side effects) and dependency-light.
# =============================================================================

from __future__ import annotations

import math
import time
from typing import Any

import cv2
import numpy as np

from config import (
    FONT_SCALE,
    FONT_COLOR,
    FONT_COLOR_ACTIVE,
    COLORS,
    TOOLBAR_HEIGHT,
    ERASER_THICKNESS,
)


# ── Text rendering ────────────────────────────────────────────────────────────

def put_text(
    frame: np.ndarray,
    text: str,
    origin: tuple[int, int],
    *,
    color: tuple[int, int, int] = FONT_COLOR,
    scale: float = FONT_SCALE,
    thickness: int = 1,
    shadow: bool = True,
) -> None:
    """
    Render text with an optional drop-shadow for legibility on any background.

    Parameters
    ----------
    frame    : BGR frame to draw on (modified in-place).
    text     : The string to render.
    origin   : (x, y) bottom-left corner of the text.
    color    : BGR text colour.
    scale    : Font scale multiplier.
    thickness: Stroke thickness.
    shadow   : Draw a dark shadow 1 px below-right for contrast.
    """
    font = cv2.FONT_HERSHEY_SIMPLEX
    x, y = origin

    if shadow:
        # Dark semi-transparent shadow
        cv2.putText(frame, text, (x + 1, y + 1), font, scale,
                    (20, 20, 20), thickness + 1, cv2.LINE_AA)

    cv2.putText(frame, text, (x, y), font, scale, color, thickness, cv2.LINE_AA)


# ── Toolbar ───────────────────────────────────────────────────────────────────

# TOOLBAR_RECTS: populated by draw_toolbar() on first call; used for hit-testing
# Structure: list of dicts with keys: type, x1, y1, x2, y2, color | delta | action
_toolbar_rects: list[dict] = []


def draw_toolbar(
    frame: np.ndarray,
    colors: dict[str, tuple[int, int, int]],
    current_color_idx: int,
    thickness: int,
    eraser_thickness: int,
    mode: str,           # "draw" | "erase" | "idle"
    *,
    fingertip: tuple[int, int] | None = None,
    can_undo: bool = False,
    can_redo: bool = False,
    current_tool: str = "freehand",  # Current drawing tool
) -> None:
    """
    Draw the top toolbar on the frame (in-place) with:
      • Colour swatches — hover index fingertip to select
      • Eraser button  — shows active state when in erase mode
      • Thickness display with − / + buttons
      • Undo/Redo buttons — for canvas history navigation
      • Mode indicator
      • Current tool indicator

    Also populates the global ``_toolbar_rects`` list used by
    ``toolbar_hit_test()`` to handle fingertip selection.

    Parameters
    ----------
    frame            : BGR frame to annotate (modified in-place).
    colors           : Ordered dict of color name → BGR values (from config).
    current_color_idx: Index into list(colors.values()) for active color.
    thickness        : Current pen stroke width.
    eraser_thickness : Current eraser radius.
    mode             : Current gesture mode string.
    fingertip        : (x, y) of index fingertip, or None if not detected.
    can_undo         : Whether undo is available.
    can_redo         : Whether redo is available.
    current_tool     : Current drawing tool (freehand, line, rectangle, circle).
    """
    global _toolbar_rects
    _toolbar_rects = []

    h, w = frame.shape[:2]
    tb_h = TOOLBAR_HEIGHT

    # ── Toolbar background (dark panel) ───────────────────────────────────────
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, tb_h), (18, 18, 28), -1)
    # subtle gradient effect via a second darker strip at top
    cv2.rectangle(overlay, (0, 0), (w, 6), (10, 10, 18), -1)
    cv2.addWeighted(overlay, 0.88, frame, 0.12, 0, frame)

    # bottom border line
    cv2.line(frame, (0, tb_h), (w, tb_h), (60, 60, 90), 1)

    # ── Section: Mode indicator ────────────────────────────────────────────────
    padding = 10
    x_cursor = padding

    mode_label = {"draw": "DRAW", "erase": "ERASE", "idle": "IDLE"}.get(mode, "IDLE")
    mode_col   = {
        "draw":  (80, 255, 140),
        "erase": (80, 100, 255),
        "idle":  (160, 160, 160),
    }.get(mode, (160, 160, 160))

    put_text(frame, "MODE:", (x_cursor, 20), color=(130, 130, 150), scale=0.45)
    put_text(frame, mode_label, (x_cursor, 42), color=mode_col, scale=0.60, thickness=2)
    x_cursor += 85

    # divider
    cv2.line(frame, (x_cursor, 8), (x_cursor, tb_h - 8), (55, 55, 75), 1)
    x_cursor += 12

    # ── Section: Tool indicator ─────────────────────────────────────────────────
    tool_icons = {
        "freehand": "✎",
        "line": "📏",
        "rectangle": "⬜",
        "circle": "⭕",
        "erase": "🧹",
        "precision": "🎯",
        "text": "📝"
    }

    tool_labels = {
        "freehand": "FREEHAND",
        "line": "LINE",
        "rectangle": "RECT",
        "circle": "CIRCLE",
        "erase": "ERASE",
        "precision": "PRECISION",
        "text": "TEXT"
    }

    tool_colors = {
        "freehand": (80, 255, 140),
        "line": (100, 200, 255),
        "rectangle": (255, 200, 100),
        "circle": (255, 150, 200),
        "erase": (80, 100, 255),
        "precision": (255, 255, 100),
        "text": (200, 200, 200)
    }

    icon = tool_icons.get(current_tool, "✎")
    label = tool_labels.get(current_tool, "FREEHAND")
    tcolor = tool_colors.get(current_tool, (80, 255, 140))

    put_text(frame, f"TOOL:", (x_cursor, 20), color=(130, 130, 150), scale=0.45)
    put_text(frame, f"{icon} {label}", (x_cursor, 42), color=tcolor, scale=0.50, thickness=2)
    x_cursor += 120

    # divider
    cv2.line(frame, (x_cursor, 8), (x_cursor, tb_h - 8), (55, 55, 75), 1)
    x_cursor += 12

    # ── Section: Colour swatches ───────────────────────────────────────────────
    put_text(frame, "COLOR", (x_cursor, 16), color=(130, 130, 150), scale=0.40)

    color_list = list(colors.items())
    swatch_size  = 32
    swatch_gap   = 6
    swatch_y     = 24

    for i, (name, bgr) in enumerate(color_list):
        sx1 = x_cursor + i * (swatch_size + swatch_gap)
        sy1 = swatch_y
        sx2 = sx1 + swatch_size
        sy2 = sy1 + swatch_size

        # Draw filled swatch with rounded feel (border shows selection)
        is_selected = (i == current_color_idx) and (mode != "erase")
        border_color = (255, 255, 255) if is_selected else (70, 70, 85)
        border_thick = 3 if is_selected else 1

        cv2.rectangle(frame, (sx1, sy1), (sx2, sy2), bgr, -1)
        cv2.rectangle(frame, (sx1, sy1), (sx2, sy2), border_color, border_thick)

        # Hover glow: fingertip is close to the swatch
        if fingertip is not None:
            fx, fy = fingertip
            if sx1 - 5 <= fx <= sx2 + 5 and sy1 - 5 <= fy <= sy2 + 5:
                cv2.rectangle(frame, (sx1 - 3, sy1 - 3), (sx2 + 3, sy2 + 3),
                               (255, 255, 255), 2)

        # Register hit rect for toolbar_hit_test()
        _toolbar_rects.append({
            "type": "color",
            "x1": sx1, "y1": sy1, "x2": sx2, "y2": sy2,
            "index": i,
        })

    x_cursor += len(color_list) * (swatch_size + swatch_gap) + 4

    # divider
    cv2.line(frame, (x_cursor, 8), (x_cursor, tb_h - 8), (55, 55, 75), 1)
    x_cursor += 12

    # ── Section: Eraser button ─────────────────────────────────────────────────
    put_text(frame, "ERASER", (x_cursor, 16), color=(130, 130, 150), scale=0.40)

    ex1, ey1 = x_cursor, swatch_y
    ex2, ey2 = ex1 + 50, ey1 + swatch_size

    eraser_active = (mode == "erase")
    eraser_bg  = (60, 60, 200) if eraser_active else (35, 35, 50)
    eraser_brd = (120, 120, 255) if eraser_active else (70, 70, 85)
    eraser_brd_thick = 2 if eraser_active else 1

    cv2.rectangle(frame, (ex1, ey1), (ex2, ey2), eraser_bg, -1)
    cv2.rectangle(frame, (ex1, ey1), (ex2, ey2), eraser_brd, eraser_brd_thick)

    # Little eraser icon: white square with lines through it
    ec = ((ex1 + ex2) // 2, (ey1 + ey2) // 2)
    cv2.rectangle(frame, (ec[0] - 8, ec[1] - 6), (ec[0] + 8, ec[1] + 6),
                   (220, 220, 220), -1)
    cv2.rectangle(frame, (ec[0] - 8, ec[1] - 6), (ec[0] + 8, ec[1] + 6),
                   (100, 100, 100), 1)
    # Pink top part of eraser
    cv2.rectangle(frame, (ec[0] - 8, ec[1] - 6), (ec[0] + 8, ec[1]),
                   (120, 120, 255), -1)

    _toolbar_rects.append({
        "type": "eraser",
        "x1": ex1, "y1": ey1, "x2": ex2, "y2": ey2,
    })

    x_cursor = ex2 + 16

    # divider
    cv2.line(frame, (x_cursor, 8), (x_cursor, tb_h - 8), (55, 55, 75), 1)
    x_cursor += 12

    # ── Section: Thickness control ─────────────────────────────────────────────
    put_text(frame, "SIZE", (x_cursor, 16), color=(130, 130, 150), scale=0.40)

    # − button
    bw, bh = 24, 24
    btn_y = swatch_y + (swatch_size - bh) // 2

    mx1, my1 = x_cursor, btn_y
    mx2, my2 = mx1 + bw, my1 + bh
    cv2.rectangle(frame, (mx1, my1), (mx2, my2), (40, 40, 55), -1)
    cv2.rectangle(frame, (mx1, my1), (mx2, my2), (80, 80, 100), 1)
    put_text(frame, "-", (mx1 + 7, my1 + 17), scale=0.7, thickness=2)
    _toolbar_rects.append({"type": "thickness_dec", "x1": mx1, "y1": my1, "x2": mx2, "y2": my2})
    x_cursor = mx2 + 6

    # Thickness display (mini stroke preview)
    display_w = 60
    dx1, dy1 = x_cursor, swatch_y
    dx2, dy2 = dx1 + display_w, dy1 + swatch_size
    cv2.rectangle(frame, (dx1, dy1), (dx2, dy2), (28, 28, 40), -1)
    cv2.rectangle(frame, (dx1, dy1), (dx2, dy2), (60, 60, 80), 1)

    # draw a preview stroke using current pen color and thickness
    mid_y = (dy1 + dy2) // 2
    preview_thick = min(thickness, swatch_size - 6)
    current_bgr = list(colors.values())[current_color_idx] if mode != "erase" else (80, 80, 255)
    cv2.line(frame, (dx1 + 8, mid_y), (dx2 - 8, mid_y), current_bgr, preview_thick, cv2.LINE_AA)
    put_text(frame, f"{thickness}px", (dx1 + 10, dy2 - 6), scale=0.38, color=(200, 200, 200))
    x_cursor = dx2 + 6

    # + button
    px1, py1 = x_cursor, btn_y
    px2, py2 = px1 + bw, py1 + bh
    cv2.rectangle(frame, (px1, py1), (px2, py2), (40, 40, 55), -1)
    cv2.rectangle(frame, (px1, py1), (px2, py2), (80, 80, 100), 1)
    put_text(frame, "+", (px1 + 5, py1 + 17), scale=0.7, thickness=2)
    _toolbar_rects.append({"type": "thickness_inc", "x1": px1, "y1": py1, "x2": px2, "y2": py2})
    x_cursor = px2 + 16

    # divider
    cv2.line(frame, (x_cursor, 8), (x_cursor, tb_h - 8), (55, 55, 75), 1)
    x_cursor += 12

    # ── Section: Undo/Redo buttons ─────────────────────────────────────────────
    put_text(frame, "HISTORY", (x_cursor, 16), color=(130, 130, 150), scale=0.40)

    # Undo button
    ux1, uy1 = x_cursor, swatch_y
    ux2, uy2 = ux1 + 50, uy1 + swatch_size

    undo_enabled = can_undo
    undo_bg  = (60, 120, 60) if undo_enabled else (35, 35, 50)
    undo_brd = (80, 180, 80) if undo_enabled else (70, 70, 85)
    undo_txt = (200, 255, 200) if undo_enabled else (100, 100, 120)

    cv2.rectangle(frame, (ux1, uy1), (ux2, uy2), undo_bg, -1)
    cv2.rectangle(frame, (ux1, uy1), (ux2, uy2), undo_brd, 2 if undo_enabled else 1)
    put_text(frame, "↶ UNDO", (ux1 + 4, uy1 + 22), scale=0.45, color=undo_txt, thickness=2 if undo_enabled else 1)

    _toolbar_rects.append({
        "type": "undo",
        "x1": ux1, "y1": uy1, "x2": ux2, "y2": uy2,
        "enabled": undo_enabled
    })

    # Redo button
    rx1, ry1 = ux2 + 6, swatch_y
    rx2, ry2 = rx1 + 50, ry1 + swatch_size

    redo_enabled = can_redo
    redo_bg  = (60, 120, 60) if redo_enabled else (35, 35, 50)
    redo_brd = (80, 180, 80) if redo_enabled else (70, 70, 85)
    redo_txt = (200, 255, 200) if redo_enabled else (100, 100, 120)

    cv2.rectangle(frame, (rx1, ry1), (rx2, ry2), redo_bg, -1)
    cv2.rectangle(frame, (rx1, ry1), (rx2, ry2), redo_brd, 2 if redo_enabled else 1)
    put_text(frame, "↷ REDO", (rx1 + 4, ry1 + 22), scale=0.45, color=redo_txt, thickness=2 if redo_enabled else 1)

    _toolbar_rects.append({
        "type": "redo",
        "x1": rx1, "y1": ry1, "x2": rx2, "y2": ry2,
        "enabled": redo_enabled
    })

    x_cursor = rx2 + 16

    # ── Gesture hints (right side) ────────────────────────────────────────────
    hints = [
        "☝  = draw",
        "✌  = erase",
        "C = clear  S = save  ESC = quit",
    ]
    hint_x = w - 260
    for i, h_txt in enumerate(hints):
        put_text(frame, h_txt, (hint_x, 18 + i * 19), scale=0.40, color=(120, 120, 140))


def toolbar_hit_test(
    point: tuple[int, int]
) -> dict | None:
    """
    Check whether *point* (fingertip) is over any toolbar element.

    Returns the matching rect dict, or None if the point is not in the toolbar.
    The rect dict has at minimum a ``type`` key:
      - "color"         → also has ``index``
      - "eraser"        → eraser button
      - "thickness_inc" → increase thickness
      - "thickness_dec" → decrease thickness
      - "undo"          → undo button (also has ``enabled``)
      - "redo"          → redo button (also has ``enabled``)
    """
    x, y = point
    if y > TOOLBAR_HEIGHT:
        return None
    for rect in _toolbar_rects:
        if rect["x1"] <= x <= rect["x2"] and rect["y1"] <= y <= rect["y2"]:
            return rect
    return None


# ── Legacy HUD (kept for compatibility — now simplified) ──────────────────────

def draw_hud(
    frame: np.ndarray,
    *,
    is_drawing: bool,
    current_color: tuple[int, int, int],
    thickness: int,
    fps: float,
) -> None:
    """
    Render a compact status line in the top-right corner (FPS only).
    The main status info is now shown in the toolbar via draw_toolbar().
    """
    h, w = frame.shape[:2]
    fps_txt = f"FPS: {fps:.0f}"
    (tw, _), _ = cv2.getTextSize(fps_txt, cv2.FONT_HERSHEY_SIMPLEX, 0.60, 1)
    put_text(frame, fps_txt, (w - tw - 15, TOOLBAR_HEIGHT + 26),
             scale=0.60, thickness=1, color=(180, 220, 255))


def draw_debug_overlay(
    frame: np.ndarray,
    *,
    landmarks: list,
    gesture_name: str,
    fingers: dict,
) -> None:
    """
    Draw a diagnostic panel in the bottom-left corner showing:
      - Whether a hand is detected
      - Number of landmarks found
      - State of each finger (UP / down)
      - Current gesture name

    Parameters
    ----------
    frame        : BGR frame to annotate (modified in-place).
    landmarks    : Raw landmark list from HandDetector (may be empty).
    gesture_name : String name of the current GestureState.
    fingers      : Dict of finger-name → bool from GestureController.
    """
    h, w = frame.shape[:2]

    # Panel position: bottom-left
    panel_w, panel_h = 270, 140
    x0, y0 = 10, h - panel_h - 10

    # Semi-transparent background
    overlay = frame.copy()
    cv2.rectangle(overlay, (x0, y0), (x0 + panel_w, y0 + panel_h), (10, 10, 40), -1)
    cv2.addWeighted(overlay, 0.65, frame, 0.35, 0, frame)
    cv2.rectangle(frame, (x0, y0), (x0 + panel_w, y0 + panel_h), (80, 80, 200), 1)

    # Title
    put_text(frame, "DEBUG", (x0 + 8, y0 + 18),
             color=(150, 150, 255), scale=0.55, thickness=1)

    # Hand detected?
    if landmarks:
        hand_txt = f"Hand: DETECTED ({len(landmarks)} pts)"
        hand_col = (80, 255, 120)
    else:
        hand_txt = "Hand: NOT DETECTED"
        hand_col = (80, 80, 255)
    put_text(frame, hand_txt, (x0 + 8, y0 + 38), color=hand_col, scale=0.50, thickness=1)

    # Finger states
    if fingers:
        finger_line = "  ".join(
            f"{name[:3].upper()}:{'UP' if up else 'dn'}"
            for name, up in fingers.items()
        )
        put_text(frame, finger_line, (x0 + 8, y0 + 58),
                 color=(220, 220, 100), scale=0.48, thickness=1)
    else:
        put_text(frame, "Fingers: --", (x0 + 8, y0 + 58),
                 color=(120, 120, 120), scale=0.48, thickness=1)

    # Gesture
    g_color_map = {
        "DRAW":  (80, 255, 120),
        "ERASE": (80, 100, 255),
        "IDLE":  (160, 160, 160),
    }
    g_color = g_color_map.get(gesture_name, (160, 160, 160))
    put_text(frame, f"Gesture: {gesture_name}", (x0 + 8, y0 + 78),
             color=g_color, scale=0.52, thickness=1)

    # Tips
    put_text(frame, "Draw=index only  Erase=2 fingers up", (x0 + 8, y0 + 100),
             color=(140, 140, 140), scale=0.38, thickness=1)
    put_text(frame, "Good light + 30-60cm from camera", (x0 + 8, y0 + 118),
             color=(140, 140, 140), scale=0.38, thickness=1)
    put_text(frame, "Hover fingertip over toolbar to select colour", (x0 + 8, y0 + 136),
             color=(140, 140, 140), scale=0.38, thickness=1)


# ── FPS tracker ──────────────────────────────────────────────────────────────

class FPSTracker:
    """
    Rolling-average FPS counter.

    Usage
    -----
        tracker = FPSTracker(window=30)
        tracker.tick()
        fps = tracker.fps
    """

    def __init__(self, window: int = 30) -> None:
        self._times: list[float] = []
        self._window = window

    def tick(self) -> None:
        """Record the current timestamp."""
        self._times.append(time.perf_counter())
        if len(self._times) > self._window:
            self._times.pop(0)

    @property
    def fps(self) -> float:
        """Return the rolling-average FPS."""
        if len(self._times) < 2:
            return 0.0
        elapsed = self._times[-1] - self._times[0]
        return (len(self._times) - 1) / elapsed if elapsed > 0 else 0.0


# ── Geometry helpers ─────────────────────────────────────────────────────────

def distance(p1: tuple[int, int], p2: tuple[int, int]) -> float:
    """Euclidean distance between two points."""
    return math.hypot(p2[0] - p1[0], p2[1] - p1[1])


def clamp(value: float, lo: float, hi: float) -> float:
    """Clamp *value* to [lo, hi]."""
    return max(lo, min(hi, value))


# ── Palm calculation helpers for open palm eraser ─────────────────────────────

def calculate_palm_center(landmarks: list) -> tuple[float, float] | None:
    """
    Calculate the center of the palm from hand landmarks.

    Uses the wrist and finger MCP (metacarpophalangeal) joints to find
    the approximate center of the palm.

    Parameters
    ----------
    landmarks : list
        List of 21 hand landmarks from MediaPipe

    Returns
    -------
    tuple[float, float] or None
        (x, y) coordinates of palm center, or None if not enough landmarks
    """
    if not landmarks or len(landmarks) < 21:
        return None

    # Key palm points: wrist (0) and finger MCP joints (5, 9, 13, 17)
    palm_indices = [0, 5, 9, 13, 17]

    x_sum = sum(landmarks[i][0] for i in palm_indices if i < len(landmarks))
    y_sum = sum(landmarks[i][1] for i in palm_indices if i < len(landmarks))

    count = min(len(palm_indices), len(landmarks))
    return (x_sum / count, y_sum / count)


def calculate_palm_radius(landmarks: list) -> int | None:
    """
    Calculate the radius of the palm from hand landmarks.

    Measures the distance from wrist to middle finger MCP joint
    to estimate palm size for eraser.

    Parameters
    ----------
    landmarks : list
        List of 21 hand landmarks from MediaPipe

    Returns
    -------
    int or None
        Palm radius in pixels, or None if not enough landmarks
    """
    if not landmarks or len(landmarks) < 10:
        return None

    # Distance from wrist (0) to middle finger MCP (9)
    wrist = landmarks[0]
    middle_mcp = landmarks[9]

    distance = math.hypot(
        middle_mcp[0] - wrist[0],
        middle_mcp[1] - wrist[1]
    )

    # Use this distance as the base radius, multiply for larger eraser
    return int(distance * 1.8)
