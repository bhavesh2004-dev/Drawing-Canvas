import base64
import time
from typing import Any

import cv2
import numpy as np

from src.gestures.gesture_control import GestureController, GestureState
from src.hand_tracking.hand_detector import HandDetector
from src.utils.helpers import calculate_palm_center


class DrawingEngine:
    """
    Stateless-ish frame processor for websocket clients.
    Returns only gesture and key points to keep bandwidth low.
    """

    def __init__(self) -> None:
        self.detector = HandDetector()
        self.gesture_ctrl = GestureController()

    @staticmethod
    def _decode_data_url(frame_data: str) -> np.ndarray | None:
        try:
            # Accept both raw base64 and data URL prefixed payloads.
            encoded = frame_data.split(",", 1)[1] if "," in frame_data else frame_data
            image_bytes = base64.b64decode(encoded)
            np_arr = np.frombuffer(image_bytes, np.uint8)
            frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
            return frame
        except Exception:
            return None

    @staticmethod
    def _resize_for_speed(frame: np.ndarray) -> np.ndarray:
        h, w = frame.shape[:2]
        max_w = 640
        if w <= max_w:
            return frame
        scale = max_w / float(w)
        new_w = int(w * scale)
        new_h = int(h * scale)
        return cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_AREA)

    def process_frame(self, frame_data: str) -> dict[str, Any]:
        started = time.perf_counter()
        frame = self._decode_data_url(frame_data)
        if frame is None:
            return {
                "gesture": "IDLE",
                "index_tip": None,
                "palm_center": None,
                "latency_ms": 0,
                "error": "invalid_frame",
            }

        frame = self._resize_for_speed(frame)
        frame = cv2.flip(frame, 1)

        frame, landmarks = self.detector.find_hands(frame, draw=False)
        gesture = self.gesture_ctrl.get_gesture(landmarks, debug=False)
        index_tip = self.detector.get_index_tip(landmarks)
        palm_center = calculate_palm_center(landmarks) if gesture == GestureState.ERASE and landmarks else None

        return {
            "gesture": gesture.name,
            "index_tip": list(index_tip) if index_tip else None,
            "palm_center": [int(palm_center[0]), int(palm_center[1])] if palm_center else None,
            "frame_size": [frame.shape[1], frame.shape[0]],
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        }
