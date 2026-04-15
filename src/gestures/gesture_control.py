# =============================================================================
# src/gestures/gesture_control.py — ENHANCED VERSION
# =============================================================================
# Interprets raw landmark data and produces high-level gesture states.
#
# Gesture definitions:
#   DRAW           – ONLY index finger is extended upward
#   ERASE          – All fingers extended upward (open palm)
#   IDLE           – Fist or other hand configuration
#   PINCH          – Thumb and index finger touching (precision mode)
#   TWO_FINGERS    – Index and middle fingers extended (line tool)
#   THREE_FINGERS  – Index, middle, and ring fingers extended (rectangle tool)
#   FOUR_FINGERS   – Four fingers extended (circle tool)
#   POINT_UP       – Index, middle, and pinky extended (text tool)
#
# Enhanced features:
#   - Debouncing with gesture history for stable mode switching
#   - Confidence threshold to prevent accidental switches
#   - Multiple gesture types for tool selection
#
# The finger-up rule:
#   A finger is considered "up" when its tip y-coordinate is ABOVE (numerically
#   less than, because y grows downward) the pip (middle knuckle) y-coordinate.
# =============================================================================

from __future__ import annotations
from enum import Enum, auto
import math
from collections import deque

from src.hand_tracking.hand_detector import HandDetector


class GestureState(Enum):
    """High-level gesture states used by the main loop."""
    DRAW          = auto()   # Drawing is active (index finger only up)
    ERASE         = auto()   # Eraser is active (open palm — all fingers up)
    IDLE          = auto()   # Hand present but not drawing or erasing
    PINCH         = auto()   # Pinch gesture (thumb + index touching)
    TWO_FINGERS   = auto()   # Two fingers up (index + middle) - line tool
    THREE_FINGERS = auto()   # Three fingers up - rectangle tool
    FOUR_FINGERS  = auto()   # Four fingers up - circle tool
    POINT_UP      = auto()   # Point up gesture (index + middle + pinky) - text tool


class GestureController:
    """
    Translates a list of 21 MediaPipe landmark (x, y) tuples into a
    ``GestureState`` that the main loop can act on.

    Enhanced features:
    - Gesture history with debouncing for stable mode switching
    - Confidence threshold to prevent accidental switches
    - Multiple gesture types for tool selection

    Gesture table
    -------------
    Index UP | Middle UP | Ring UP | Pinky UP | Thumb pos | → GestureState
    ---------+-----------+---------+----------+-----------+---------------
       ✓     |     ✗     |   ✗     |    ✗     |   any     | DRAW   (index finger only)
       ✓     |     ✓     |   ✓     |    ✓     |   any     | ERASE  (open palm)
       ✓     |     ✓     |   ✗     |    ✗     |   any     | TWO_FINGERS (line tool)
       ✓     |     ✓     |   ✓     |    ✗     |   any     | THREE_FINGERS (rectangle)
       ✓     |     ✓     |   ✓     |    ✓     | touching  | PINCH  (precision)
       ✗     |    any    |  any    |   any    |   any     | IDLE

    Design notes
    ------------
    * Maintains gesture history for debouncing (confidence threshold = 3)
    * All logic is pure Python / NumPy-free for clarity.
    * The class is stateful — tracks gesture history across frames.
    """

    def __init__(self, confidence_threshold: int = 5) -> None:
        """
        Initialize gesture controller.

        Args:
            confidence_threshold: Number of consecutive detections required
                                 to switch gestures (default: 5 - increased for stability)
        """
        # MediaPipe landmark indices, mirrored from HandDetector for clarity
        self._IDX_TIP = HandDetector.INDEX_FINGER_TIP   # 8
        self._IDX_PIP = HandDetector.INDEX_FINGER_PIP   # 6
        self._MID_TIP = HandDetector.MIDDLE_FINGER_TIP  # 12
        self._MID_PIP = HandDetector.MIDDLE_FINGER_PIP  # 10
        self._RING_TIP = HandDetector.RING_FINGER_TIP   # 16
        self._RING_PIP = HandDetector.RING_FINGER_PIP   # 14
        self._PINKY_TIP = HandDetector.PINKY_TIP        # 20
        self._PINKY_PIP = HandDetector.PINKY_PIP        # 18
        self._THUMB_TIP = HandDetector.THUMB_TIP        # 4

        # Gesture history for debouncing
        self._gesture_history = deque(maxlen=10)
        self._current_gesture = GestureState.IDLE
        self._confidence_threshold = confidence_threshold

    # ── Public API ────────────────────────────────────────────────────────────

    def get_gesture(
        self,
        landmarks: list[tuple[int, int]],
        debug: bool = False
    ) -> GestureState:
        """
        Return the current gesture given a list of 21 landmark points.

        Parameters
        ----------
        landmarks : list[tuple[int, int]]
            Pixel coordinates produced by HandDetector.find_hands().
            Must have at least 21 entries; returns IDLE if empty.
        debug : bool
            If True, print debug information about gesture detection.

        Returns
        -------
        GestureState
        """
        if not landmarks:
            return GestureState.IDLE

        # Detect raw gesture based on finger positions
        detected_gesture = self._detect_raw_gesture(landmarks)

        # Add to history for debouncing
        self._gesture_history.append(detected_gesture)

        # Count consecutive detections of the same gesture
        consecutive_count = sum(1 for g in self._gesture_history if g == detected_gesture)

        # Debug output for finger states
        if debug:
            fingers = self.fingers_extended(landmarks)
            finger_states = ", ".join([f"{k}:{'UP' if v else 'DOWN'}" for k, v in fingers.items()])
            print(f"FINGER STATES: {finger_states}")
            print(f"DETECTED: {detected_gesture.name} (confidence: {consecutive_count}/{self._confidence_threshold})")

        # Only switch gesture if confidence threshold is met
        if consecutive_count >= self._confidence_threshold:
            if self._current_gesture != detected_gesture:
                if debug:
                    print(f"✓ Gesture change: {self._current_gesture.name} → {detected_gesture.name} (confidence: {consecutive_count})")
            self._current_gesture = detected_gesture

        return self._current_gesture

    def reset(self) -> None:
        """Reset gesture history and current gesture state."""
        self._gesture_history.clear()
        self._current_gesture = GestureState.IDLE

    def fingers_extended(
        self,
        landmarks: list[tuple[int, int]]
    ) -> dict[str, bool]:
        """
        Return a dictionary of finger-extension states.

        Useful for debugging or future gesture expansion.
        """
        if not landmarks:
            return {}
        return {
            "index":  self._is_finger_up(landmarks, self._IDX_TIP, self._IDX_PIP),
            "middle": self._is_finger_up(landmarks, self._MID_TIP, self._MID_PIP),
            "ring":   self._is_finger_up(landmarks, self._RING_TIP, self._RING_PIP),
            "pinky":  self._is_finger_up(landmarks, self._PINKY_TIP, self._PINKY_PIP),
        }

    # ── Private helpers ───────────────────────────────────────────────────────

    def _detect_raw_gesture(
        self,
        landmarks: list[tuple[int, int]]
    ) -> GestureState:
        """
        Detect gesture from landmarks without debouncing.

        Returns the raw gesture detection for the current frame.
        """
        index_up  = self._is_finger_up(landmarks, self._IDX_TIP, self._IDX_PIP)
        middle_up = self._is_finger_up(landmarks, self._MID_TIP, self._MID_PIP)
        ring_up   = self._is_finger_up(landmarks, self._RING_TIP, self._RING_PIP)
        pinky_up  = self._is_finger_up(landmarks, self._PINKY_TIP, self._PINKY_PIP)
        thumb_extended = self._is_thumb_extended(landmarks)

        # Check for pinch gesture (thumb and index touching)
        is_pinching = self._is_pinch(landmarks)
        if is_pinching and index_up:
            return GestureState.PINCH

        # Helper count: how many of the 4 non-thumb fingers are up?
        extended_count = sum([index_up, middle_up, ring_up, pinky_up])

        # Priority 1: Clear 4-finger vs 5-finger (eraser vs circle) logic
        if extended_count == 4:
            if thumb_extended:
                return GestureState.ERASE         # All 5 fingers (Open Palm)
            else:
                return GestureState.FOUR_FINGERS  # 4 fingers without thumb (Circle)

        # Priority 2: 3 fingers (Rectangle)
        if index_up and middle_up and ring_up and not pinky_up:
            return GestureState.THREE_FINGERS

        # Priority 3: 2 fingers (Line) or unusual Point-Up (Text)
        if index_up and middle_up and not ring_up:
            if pinky_up:
                return GestureState.POINT_UP      # index, middle, pinky
            else:
                return GestureState.TWO_FINGERS   # index, middle only

        # Priority 4: 1 finger (Draw)
        if index_up and not middle_up and not ring_up and not pinky_up:
            return GestureState.DRAW

        # Alternative Eraser gesture (if all fingers are down but palm is flat)
        if extended_count == 0 and self._is_palm_facing_camera(landmarks):
            return GestureState.ERASE

        # Otherwise
        return GestureState.IDLE

    def _is_pinch(
        self,
        landmarks: list[tuple[int, int]],
        threshold: float = 30.0
    ) -> bool:
        """
        Check if thumb and index finger are touching (pinch gesture).

        Args:
            landmarks: List of 21 landmark points
            threshold: Maximum distance in pixels to consider as "touching"

        Returns:
            True if thumb and index are touching, False otherwise
        """
        thumb_tip = landmarks[self._THUMB_TIP]
        index_tip = landmarks[self._IDX_TIP]

        distance = math.hypot(
            thumb_tip[0] - index_tip[0],
            thumb_tip[1] - index_tip[1]
        )

        return distance < threshold

    def _is_open_palm(
        self,
        landmarks: list[tuple[int, int]]
    ) -> bool:
        """
        Check if hand is making an open palm gesture.

        Uses finger spread and thumb position to determine if palm is open.

        Args:
            landmarks: List of 21 landmark points

        Returns:
            True if hand is open palm (eraser gesture), False otherwise
        """
        # Check thumb position relative to hand
        thumb_tip = landmarks[self._THUMB_TIP]
        wrist = landmarks[0]
        middle_finger_mcp = landmarks[9]

        # Thumb should be far from wrist for open palm
        thumb_distance = math.hypot(
            thumb_tip[0] - wrist[0],
            thumb_tip[1] - wrist[1]
        )

        # Check if fingers are spread (distance between tips)
        index_tip = landmarks[self._IDX_TIP]
        pinky_tip = landmarks[self._PINKY_TIP]

        finger_spread = math.hypot(
            index_tip[0] - pinky_tip[0],
            index_tip[1] - pinky_tip[1]
        )

        # Open palm: thumb extended from wrist AND fingers spread wide
        return (thumb_distance > 80 and finger_spread > 150)

    def _is_thumb_extended(
        self,
        landmarks: list[tuple[int, int]]
    ) -> bool:
        """
        Check if thumb is extended outward from hand.

        Args:
            landmarks: List of 21 landmark points

        Returns:
            True if thumb is extended, False if curled
        """
        thumb_tip = landmarks[self._THUMB_TIP]
        thumb_ip = landmarks[3]  # Thumb IP joint
        index_mcp = landmarks[5]  # Index finger base

        # Thumb is extended if tip is far from hand base
        thumb_distance = math.hypot(
            thumb_tip[0] - index_mcp[0],
            thumb_tip[1] - index_mcp[1]
        )

        return thumb_distance > 50

    def _is_palm_facing_camera(
        self,
        landmarks: list[tuple[int, int]]
    ) -> bool:
        """
        Check if palm is facing the camera (using hand orientation).

        Args:
            landmarks: List of 21 landmark points

        Returns:
            True if palm is likely facing camera, False otherwise
        """
        # Use wrist and finger tips to determine orientation
        wrist = landmarks[0]
        index_tip = landmarks[self._IDX_TIP]
        middle_tip = landmarks[self._MID_TIP]
        ring_tip = landmarks[self._RING_TIP]
        pinky_tip = landmarks[self._PINKY_TIP]

        # If all fingertips are below wrist (in image coordinates), palm might be facing
        fingertips_below_wrist = all(
            tip[1] > wrist[1] for tip in [index_tip, middle_tip, ring_tip, pinky_tip]
        )

        # Also check if fingertips are spread horizontally
        tips_x = [index_tip[0], middle_tip[0], ring_tip[0], pinky_tip[0]]
        spread = max(tips_x) - min(tips_x)

        return fingertips_below_wrist and spread > 100

    @staticmethod
    def _is_finger_up(
        landmarks: list[tuple[int, int]],
        tip_id: int,
        pip_id: int,
    ) -> bool:
        """
        A finger is "up" if the tip is above the PIP joint in image space.

        In OpenCV, y=0 is the TOP of the frame, so a smaller y value means
        higher on screen. Hence: tip.y < pip.y → finger is extended.
        """
        tip_y = landmarks[tip_id][1]
        pip_y = landmarks[pip_id][1]

        # Add small tolerance (5 pixels) for more robust detection
        return tip_y < (pip_y - 5)
