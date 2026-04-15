# =============================================================================
# src/hand_tracking/hand_detector.py
# =============================================================================
# Wraps the MediaPipe Hands solution into a clean, reusable class.
#
# Responsibilities:
#   - Initialise and run the MediaPipe Hands graph.
#   - Parse the raw landmark data into pixel coordinates.
#   - Apply EMA smoothing to reduce jitter (key for accurate drawing).
#   - Draw landmark skeleton on the frame for visual debugging.
# =============================================================================

import math
import cv2
import mediapipe as mp
import numpy as np

from config import (
    MAX_HANDS,
    DETECTION_CONFIDENCE,
    TRACKING_CONFIDENCE,
    LANDMARK_SMOOTH_ALPHA,
    USE_KALMAN_FILTER,
    ENABLE_VELOCITY_SMOOTHING,
    VELOCITY_SMOOTH_THRESHOLD,
    VELOCITY_SMOOTH_ALPHA_LOW,
    VELOCITY_SMOOTH_ALPHA_HIGH,
)


# ── Kalman Filter for 2D points ───────────────────────────────────────────────

class KalmanFilter2D:
    """
    Simple Kalman filter for tracking 2D points with better prediction.
    Uses a constant velocity model for smoother tracking.
    """

    def __init__(self, process_noise: float = 0.1, measurement_noise: float = 1.0) -> None:
        # State: [x, y, vx, vy] (position and velocity)
        self._state = np.zeros(4)
        self._covariance = np.eye(4) * 100.0

        # State transition matrix (constant velocity model)
        self._F = np.array([
            [1, 0, 1, 0],  # x = x + vx
            [0, 1, 0, 1],  # y = y + vy
            [0, 0, 1, 0],  # vx = vx
            [0, 0, 0, 1],  # vy = vy
        ], dtype=np.float64)

        # Measurement matrix (we only observe x, y)
        self._H = np.array([
            [1, 0, 0, 0],
            [0, 1, 0, 0],
        ], dtype=np.float64)

        # Process noise covariance
        self._Q = np.eye(4) * process_noise

        # Measurement noise covariance
        self._R = np.eye(2) * measurement_noise

        self._initialized = False

    def update(self, measurement: tuple[float, float]) -> tuple[float, float]:
        """
        Update the filter with a new measurement and return the predicted position.
        """
        x, y = measurement

        if not self._initialized:
            # Initialize with first measurement
            self._state = np.array([x, y, 0.0, 0.0], dtype=np.float64)
            self._initialized = True
            return (x, y)

        # Prediction step
        self._state = self._F @ self._state
        self._covariance = self._F @ self._covariance @ self._F.T + self._Q

        # Update step
        z = np.array([x, y], dtype=np.float64)
        y_residual = z - self._H @ self._state
        S = self._H @ self._covariance @ self._H.T + self._R
        K = self._covariance @ self._H.T @ np.linalg.inv(S)

        self._state = self._state + K @ y_residual
        self._covariance = (np.eye(4) - K @ self._H) @ self._covariance

        return (self._state[0], self._state[1])

    def reset(self) -> None:
        """Reset the filter state."""
        self._initialized = False
        self._state = np.zeros(4)
        self._covariance = np.eye(4) * 100.0


# ── EMA Landmark Smoother ─────────────────────────────────────────────────────

class SmoothLandmarks:
    """
    Enhanced landmark smoother with EMA, Kalman filtering, and velocity-based smoothing.

    For each of the 21 hand landmarks it maintains a running (x, y) estimate:
        smoothed = alpha * raw + (1 - alpha) * prev_smoothed

    Features:
    - EMA smoothing with configurable alpha
    - Optional Kalman filtering for better prediction
    - Velocity-based dynamic smoothing (reduces lag during fast movements)

    Parameters
    ----------
    alpha : float
        Base blend factor in [0, 1].
        • 1.0 → no smoothing (pass-through)
        • 0.3 → very smooth but slightly laggy
        • 0.5 → good balance for handwriting
    n_landmarks : int
        Number of landmarks to smooth (21 for MediaPipe Hands).
    use_kalman : bool
        Enable Kalman filtering for better prediction.
    enable_velocity_smoothing : bool
        Enable velocity-based dynamic smoothing.
    """

    def __init__(
        self,
        alpha: float = LANDMARK_SMOOTH_ALPHA,
        n_landmarks: int = 21,
        use_kalman: bool = USE_KALMAN_FILTER,
        enable_velocity_smoothing: bool = ENABLE_VELOCITY_SMOOTHING,
    ) -> None:
        self._alpha = alpha
        self._n = n_landmarks
        self._use_kalman = use_kalman
        self._enable_velocity = enable_velocity_smoothing
        self._smooth: list[tuple[float, float]] | None = None
        self._prev_raw: list[tuple[float, float]] | None = None

        # Kalman filters for each landmark (only for key landmarks to save CPU)
        self._kalman_filters: dict[int, KalmanFilter2D] = {}

        # Key landmarks to filter (fingertips and palm center)
        self._key_landmarks = {4, 8, 12, 16, 20, 0, 5, 9, 13, 17}

    def reset(self) -> None:
        """Call when tracking is lost to avoid stale state on next detection."""
        self._smooth = None
        self._prev_raw = None
        self._kalman_filters.clear()

    def _get_velocity(self, raw: list[tuple[float, float]]) -> float:
        """Calculate average velocity of movement."""
        if self._prev_raw is None:
            return 0.0

        total_dist = 0.0
        for (rx, ry), (px, py) in zip(raw, self._prev_raw):
            total_dist += math.hypot(rx - px, ry - py)

        return total_dist / len(raw)

    def _get_dynamic_alpha(self, velocity: float) -> float:
        """Calculate dynamic smoothing alpha based on velocity."""
        if not self._enable_velocity:
            return self._alpha

        # Linear interpolation between low and high alpha based on velocity
        t = min(velocity / VELOCITY_SMOOTH_THRESHOLD, 1.0)
        return VELOCITY_SMOOTH_ALPHA_LOW + t * (VELOCITY_SMOOTH_ALPHA_HIGH - VELOCITY_SMOOTH_ALPHA_LOW)

    def update(
        self, landmarks: list[tuple[int, int]]
    ) -> list[tuple[int, int]]:
        """
        Apply smoothing to a list of raw landmark (x, y) tuples.

        If this is the first frame after reset, the smoothed value is
        initialised to the raw value (no lag on first sight).

        Returns integer pixel coordinates.
        """
        if not landmarks:
            self.reset()
            return landmarks

        raw = [(float(x), float(y)) for x, y in landmarks]

        # Apply Kalman filter to key landmarks if enabled
        if self._use_kalman:
            for idx in self._key_landmarks:
                if idx < len(raw):
                    if idx not in self._kalman_filters:
                        self._kalman_filters[idx] = KalmanFilter2D()

                    # Create new list with Kalman-filtered positions
                    filtered_pos = self._kalman_filters[idx].update(raw[idx])
                    raw = raw[:idx] + [filtered_pos] + raw[idx + 1:]

        # Calculate velocity for dynamic smoothing
        velocity = self._get_velocity(raw)
        dynamic_alpha = self._get_dynamic_alpha(velocity)

        if self._smooth is None:
            # First frame: seed with raw values
            self._smooth = raw[:]
        else:
            a = dynamic_alpha
            b = 1.0 - a
            self._smooth = [
                (a * rx + b * sx, a * ry + b * sy)
                for (rx, ry), (sx, sy) in zip(raw, self._smooth)
            ]

        self._prev_raw = raw
        return [(int(round(x)), int(round(y))) for x, y in self._smooth]


# ── Hand Detector ─────────────────────────────────────────────────────────────

class HandDetector:
    """
    Detects and tracks one or more hands in a video frame using MediaPipe.

    Usage
    -----
        detector = HandDetector()
        frame, landmarks = detector.find_hands(frame, draw=True)
        if landmarks:
            index_tip = landmarks[8]   # (x_px, y_px)
    """

    # MediaPipe landmark index constants (for readability across modules)
    INDEX_FINGER_TIP = 8
    INDEX_FINGER_PIP = 6   # proximal interphalangeal joint (middle knuckle)
    MIDDLE_FINGER_TIP = 12
    MIDDLE_FINGER_PIP = 10
    RING_FINGER_TIP = 16
    RING_FINGER_PIP = 14
    PINKY_TIP = 20
    PINKY_PIP = 18
    THUMB_TIP = 4

    def __init__(self) -> None:
        # Initialise MediaPipe drawing utilities
        self._mp_draw  = mp.solutions.drawing_utils
        self._mp_hands = mp.solutions.hands
        self._mp_styles = mp.solutions.drawing_styles

        # Custom landmark / connection drawing specs for a cleaner look
        self._lm_spec = self._mp_draw.DrawingSpec(
            color=(0, 255, 180), thickness=2, circle_radius=4
        )
        self._conn_spec = self._mp_draw.DrawingSpec(
            color=(180, 180, 255), thickness=2
        )

        # Initialise the Hands graph (context manager keeps resources clean)
        # model_complexity=0 → lightest/fastest model (~2× faster than default 1)
        # One Euro Filter in main.py compensates for any extra jitter
        self._hands = self._mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=MAX_HANDS,
            model_complexity=0,
            min_detection_confidence=DETECTION_CONFIDENCE,
            min_tracking_confidence=TRACKING_CONFIDENCE,
        )

        # EMA smoother — applied to every detected hand's landmarks
        self._smoother = SmoothLandmarks()

    # ── Public API ────────────────────────────────────────────────────────────

    def find_hands(
        self,
        frame: "numpy.ndarray",
        draw: bool = True,
    ) -> tuple["numpy.ndarray", list[tuple[int, int]]]:
        """
        Process a BGR frame and return the annotated frame plus landmark list.

        The returned landmark list is EMA-smoothed to reduce jitter, making
        drawing strokes significantly more stable.

        Parameters
        ----------
        frame : np.ndarray
            Raw BGR frame from OpenCV.
        draw : bool
            If True, draw skeleton on the frame (good during development).

        Returns
        -------
        frame : np.ndarray
            Frame with (optional) hand skeleton drawn on it.
        landmarks : list[tuple[int,int]]
            List of 21 (x, y) pixel coordinates, one per MediaPipe landmark.
            Empty list if no hand is detected.
        """
        # MediaPipe expects RGB; OpenCV captures in BGR
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        # Improves performance by marking the frame as non-writeable
        rgb_frame.flags.writeable = False
        results = self._hands.process(rgb_frame)
        rgb_frame.flags.writeable = True

        landmarks: list[tuple[int, int]] = []

        if not results.multi_hand_landmarks:
            self._smoother.reset()   # reset EMA when hand disappears
            return frame, landmarks

        # We only process the first detected hand (MAX_HANDS = 1)
        hand_landmarks = results.multi_hand_landmarks[0]

        # Convert normalised [0,1] landmark coords → pixel coords
        h, w, _ = frame.shape
        raw_landmarks = [
            (int(lm.x * w), int(lm.y * h))
            for lm in hand_landmarks.landmark
        ]

        # Apply EMA smoothing (key fix for drawing accuracy)
        landmarks = self._smoother.update(raw_landmarks)

        # Optionally draw the skeleton overlay
        if draw:
            self._mp_draw.draw_landmarks(
                frame,
                hand_landmarks,
                self._mp_hands.HAND_CONNECTIONS,
                self._lm_spec,
                self._conn_spec,
            )

        return frame, landmarks

    def get_index_tip(
        self, landmarks: list[tuple[int, int]]
    ) -> tuple[int, int] | None:
        """
        Convenience method: return the index finger tip (landmark 8).

        Returns None when no landmarks are available.
        """
        if not landmarks:
            return None
        return landmarks[self.INDEX_FINGER_TIP]

    def close(self) -> None:
        """Release MediaPipe resources."""
        self._hands.close()
