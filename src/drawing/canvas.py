# =============================================================================
# src/drawing/canvas.py
# =============================================================================
# Manages the virtual drawing canvas and blends it with the live video frame.
#
# The canvas is a black NumPy array the same size as the video frame.
# We draw on it using cv2.line() and then blend it on top of the live feed.
# Non-black pixels are drawn; pure-black pixels are transparent.
# =============================================================================

from __future__ import annotations

import math

import cv2
import numpy as np

from config import (
    DEFAULT_COLOR,
    DRAW_THICKNESS,
    FINGER_TIP_RADIUS,
    CANVAS_ALPHA,
    OUTPUT_DIR,
    FRAME_WIDTH,
    FRAME_HEIGHT,
    DRAW_DEADZONE_PX,
    ERASER_THICKNESS,
)
from src.drawing.history_manager import HistoryManager


class DrawingCanvas:
    """
    Maintains an off-screen drawing surface and composites it onto frames.

    Attributes (read-only via properties)
    --------------------------------------
    color            : current pen colour (BGR tuple)
    thickness        : current pen stroke width in pixels
    eraser_thickness : radius of the eraser circle in pixels
    """

    def __init__(self, width: int = FRAME_WIDTH, height: int = FRAME_HEIGHT) -> None:
        self._width  = width
        self._height = height

        # The canvas is a black (all-zero) BGR image; black = transparent
        self._canvas: np.ndarray = np.zeros((height, width, 3), dtype=np.uint8)

        # Drawing state
        self._color:            tuple[int, int, int] = DEFAULT_COLOR
        self._thickness:        int                  = DRAW_THICKNESS
        self._eraser_thickness: int                  = ERASER_THICKNESS
        self._prev_point: tuple[int, int] | None = None  # last fingertip position
        self._stroke_dirty: bool = False

        # Undo/Redo system
        self._history = HistoryManager(max_history=50, min_save_interval=0.5)

    # ── Properties ────────────────────────────────────────────────────────────

    @property
    def color(self) -> tuple[int, int, int]:
        return self._color

    @color.setter
    def color(self, value: tuple[int, int, int]) -> None:
        self._color = value

    @property
    def thickness(self) -> int:
        return self._thickness

    @thickness.setter
    def thickness(self, value: int) -> None:
        self._thickness = max(1, value)

    @property
    def eraser_thickness(self) -> int:
        return self._eraser_thickness

    @eraser_thickness.setter
    def eraser_thickness(self, value: int) -> None:
        self._eraser_thickness = max(5, value)

    # ── Public API ────────────────────────────────────────────────────────────

    def draw(self, point: tuple[int, int]) -> None:
        """
        Draw a line from the previous fingertip position to *point*.

        A deadzone filter skips tiny movements to eliminate micro-jitter dots.
        On the first call after an idle period ``_prev_point`` is None, so
        we draw a single dot to avoid a long jump stroke.
        """
        if self._prev_point is None:
            # First contact: draw a filled circle to start cleanly
            cv2.circle(self._canvas, point, self._thickness // 2, self._color, -1)
            self._stroke_dirty = True
        else:
            # Skip if movement is below the deadzone threshold (anti-jitter)
            dx = point[0] - self._prev_point[0]
            dy = point[1] - self._prev_point[1]
            if math.hypot(dx, dy) < DRAW_DEADZONE_PX:
                return  # don't update prev_point so next real move connects

            cv2.line(
                self._canvas,
                self._prev_point,
                point,
                self._color,
                self._thickness,
                lineType=cv2.LINE_AA,  # anti-aliased for smoother strokes
            )
            self._stroke_dirty = True
        self._prev_point = point

    def erase(self, point: tuple[int, int], palm_radius: int = None) -> None:
        """
        Erase a circular region at *point* by painting black (transparent).

        Black pixels are treated as transparent in composite(), so this
        effectively punches a hole through existing strokes.

        Parameters
        ----------
        point : tuple[int, int]
            Center point for erasing (usually palm center)
        palm_radius : int, optional
            Radius of eraser based on palm size.
            If None, uses default eraser_thickness.
        """
        # Use palm radius if provided, otherwise use default eraser thickness
        eraser_size = palm_radius if palm_radius is not None else self._eraser_thickness

        # Draw eraser circle
        cv2.circle(self._canvas, point, eraser_size, (0, 0, 0), -1)
        self._prev_point = None  # don't connect to a draw stroke
        self._stroke_dirty = True

    def stop_drawing(self) -> None:
        """
        Call this when the finger is no longer in draw mode.
        Resets ``_prev_point`` so the next stroke starts fresh.
        Also saves canvas state for undo functionality.
        """
        self._prev_point = None
        # Save once per completed stroke to avoid expensive per-frame snapshots.
        if self._stroke_dirty:
            self._history.save_state(self._canvas, force=True)
            self._stroke_dirty = False

    def clear(self) -> None:
        """Wipe the entire canvas black (erase all strokes)."""
        # Save state before clearing for undo
        self._history.save_state(self._canvas, force=True)
        self._canvas[:] = 0
        self._prev_point = None
        self._stroke_dirty = False

    def composite(self, frame: np.ndarray) -> np.ndarray:
        """
        Overlay the drawing canvas on *frame* and return the result.

        Strategy
        --------
        1. Create a boolean mask of painted pixels (any non-zero channel).
        2. Copy those pixels from the canvas onto the frame.
        This keeps the live video visible everywhere the canvas is untouched.
        """
        # Resize canvas on-the-fly if the camera returned a different size
        frame_h, frame_w = frame.shape[:2]
        canvas = self._canvas
        if canvas.shape[:2] != (frame_h, frame_w):
            canvas = cv2.resize(canvas, (frame_w, frame_h))

        # Mask: pixels where ANY channel is non-zero
        mask = cv2.cvtColor(canvas, cv2.COLOR_BGR2GRAY)
        _, mask = cv2.threshold(mask, 1, 255, cv2.THRESH_BINARY)

        # Copy canvas strokes onto a copy of the frame
        output = frame.copy()
        if CANVAS_ALPHA >= 1.0:
            # Fully opaque strokes
            output[mask == 255] = canvas[mask == 255]
        else:
            # Blend strokes semi-transparently
            blended = cv2.addWeighted(canvas, CANVAS_ALPHA, frame, 1.0, 0)
            output[mask == 255] = blended[mask == 255]

        return output

    def draw_cursor(
        self,
        frame: np.ndarray,
        point: tuple[int, int],
        mode: str = "draw",   # "draw" | "erase" | "idle"
        palm_radius: int = None
    ) -> None:
        """
        Draw an animated cursor ring at the fingertip position.

        Parameters
        ----------
        frame : frame to annotate (modified in-place)
        point : (x, y) cursor position
        mode  : "draw"  → filled coloured circle
                "erase" → hollow red circle (shows eraser size)
                "idle"  → hollow grey ring
        palm_radius : int, optional
            Palm radius for eraser cursor size
        """
        if mode == "draw":
            color = self._color
            cv2.circle(frame, point, FINGER_TIP_RADIUS, color, -1, cv2.LINE_AA)
            # Outer glow ring
            cv2.circle(frame, point, FINGER_TIP_RADIUS + 4, color, 1, cv2.LINE_AA)
        elif mode == "erase":
            # Show large eraser circle (full palm size)
            eraser_size = palm_radius if palm_radius is not None else self._eraser_thickness
            cv2.circle(frame, point, eraser_size, (80, 80, 255), 3, cv2.LINE_AA)
            cv2.circle(frame, point, 8, (80, 80, 255), -1, cv2.LINE_AA)
            # Add crosshair to show center
            cv2.line(frame, (point[0] - 5, point[1]), (point[0] + 5, point[1]), (80, 80, 255), 1)
            cv2.line(frame, (point[0], point[1] - 5), (point[0], point[1] + 5), (80, 80, 255), 1)
        else:  # idle
            cv2.circle(frame, point, FINGER_TIP_RADIUS, (160, 160, 160), 2, cv2.LINE_AA)

    def save(self, filename: str | None = None) -> str:
        """
        Save the current canvas as a PNG to the outputs directory.

        Returns the file path that was saved.
        """
        import os
        import time

        os.makedirs(OUTPUT_DIR, exist_ok=True)
        if filename is None:
            filename = f"drawing_{int(time.time())}.png"
        filepath = os.path.join(OUTPUT_DIR, filename)
        cv2.imwrite(filepath, self._canvas)
        return filepath

    def resize(self, width: int, height: int) -> None:
        """
        Resize the canvas to match a new frame resolution.
        Existing strokes are discarded (clear is called internally).
        """
        self._width  = width
        self._height = height
        self._canvas = np.zeros((height, width, 3), dtype=np.uint8)
        self._prev_point = None
        self._stroke_dirty = False
        # Clear history when canvas is resized
        self._history.clear()

    # ── Undo/Redo API ───────────────────────────────────────────────────────────

    def undo(self) -> bool:
        """
        Undo the last drawing operation.

        Returns:
            True if undo was successful, False if no history available
        """
        return self._history.undo(self._canvas)

    def redo(self) -> bool:
        """
        Redo the last undone operation.

        Returns:
            True if redo was successful, False if no redo history available
        """
        return self._history.redo(self._canvas)

    def can_undo(self) -> bool:
        """Check if undo is available."""
        return self._history.can_undo()

    def can_redo(self) -> bool:
        """Check if redo is available."""
        return self._history.can_redo()

    def get_history_info(self) -> dict:
        """
        Get information about history state.

        Returns:
            Dict with 'undo_count', 'redo_count', 'max_history', and memory usage info
        """
        return self._history.get_history_size() | self._history.estimate_memory_usage()
