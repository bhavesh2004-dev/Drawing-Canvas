# =============================================================================
# test_gestures.py — Quick Gesture Test
# =============================================================================
# Run this to test if your gestures are being detected correctly.
# Press 'D' to enable debug mode and see finger states in real-time.
# =============================================================================

import sys
import os
import time
sys.path.insert(0, os.path.dirname(__file__))

import cv2
from src.hand_tracking.hand_detector import HandDetector
from src.gestures.gesture_control import GestureController

def main():
    print("=" * 70)
    print("  🖐️ GESTURE TESTING TOOL - IMPROVED VERSION")
    print("=" * 70)
    print("\n✋ TEST THESE GESTURES:")
    print("  • ☝ Index ONLY → Should show: DRAW")
    print("  • ✌ Index+Middle → Should show: TWO_FINGERS")
    print("  • 🤟 Index+Middle+Ring → Should show: THREE_FINGERS")
    print("  • 🤚 All 4 fingers (spread) → Should show: FOUR_FINGERS (Circle)")
    print("  • ✋ Open palm (wide + thumb out) → Should show: ERASE")
    print("  • 🤟 Thumb+Pinky only → Should show: ERASE (alternative)")
    print("  • ✊ Fist → Should show: IDLE")
    print("\n🔧 TROUBLESHOOTING:")
    print("  • Press 'D' → Debug mode (shows finger states)")
    print("  • Press 'T' → Test gesture stability (hold gesture for 5 sec)")
    print("  • Press 'R' → Reset gesture history")
    print("  • Press 'ESC' or 'Q' → Quit")
    print("\n💡 TIP: If gestures flicker, hold them more steadily!")
    print("=" * 70)

    # Initialize
    detector = HandDetector()
    gesture_ctrl = GestureController()
    debug_mode = False
    test_mode = False
    test_start_time = None
    gesture_history = []

    # Open camera
    print("\n[Gesture Test] Opening camera...")
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("[Error] Camera not found!")
        return

    print("[Gesture Test] Camera ready! Start making gestures...\n")

    while True:
        ret, frame = cap.read()
        if not ret:
            continue

        # Mirror frame
        frame = cv2.flip(frame, 1)

        # Detect hands
        frame, landmarks = detector.find_hands(frame, draw=True)

        # Get gesture
        gesture = gesture_ctrl.get_gesture(landmarks, debug=debug_mode)

        # Track gesture history for stability testing
        if test_mode and landmarks:
            gesture_history.append(gesture.name)
            if len(gesture_history) > 150:  # Keep ~5 seconds at 30fps
                gesture_history.pop(0)

        # Get finger states for display
        if landmarks:
            fingers = gesture_ctrl.fingers_extended(landmarks)
            finger_text = ", ".join([f"{k}:{'↑' if v else '↓'}" for k, v in fingers.items()])

            # Count extended fingers
            extended_count = sum([1 for v in fingers.values() if v])
        else:
            finger_text = "No hand detected"
            extended_count = 0

        # Display results on screen
        # Main gesture display
        gesture_color = (0, 255, 0) if gesture.name != "IDLE" else (0, 0, 255)
        cv2.putText(frame, f"Gesture: {gesture.name}", (10, 30),
                   cv2.FONT_HERSHEY_SIMPLEX, 1, gesture_color, 2)

        # Finger states
        cv2.putText(frame, f"Fingers: {finger_text}", (10, 70),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)

        # Extended finger count
        cv2.putText(frame, f"Extended: {extended_count}/4", (10, 100),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)

        # Debug status
        cv2.putText(frame, f"Debug: {'ON' if debug_mode else 'OFF'} (Press D)", (10, 130),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1)

        # Test mode status
        if test_mode:
            elapsed = time.time() - test_start_time if test_start_time else 0
            cv2.putText(frame, f"Testing: {elapsed:.1f}s / 5.0s", (10, 160),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 200, 0), 1)

            # Show gesture stability
            if len(gesture_history) > 30:
                most_common = max(set(gesture_history[-30:]), key=gesture_history[-30:].count)
                stability = gesture_history[-30:].count(most_common) / 30 * 100
                cv2.putText(frame, f"Stability: {stability:.0f}% ({most_common})", (10, 190),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 1)

        # Display what gesture SHOULD be detected
        cv2.putText(frame, "Expected gestures:", (10, frame.shape[0] - 120),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        cv2.putText(frame, "1 finger up = DRAW", (10, frame.shape[0] - 95),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        cv2.putText(frame, "2 fingers up = TWO_FINGERS (Line)", (10, frame.shape[0] - 70),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        cv2.putText(frame, "3 fingers up = THREE_FINGERS (Rect)", (10, frame.shape[0] - 45),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        cv2.putText(frame, "4 fingers up = FOUR_FINGERS (Circle)", (10, frame.shape[0] - 20),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)

        cv2.imshow("Gesture Testing Tool", frame)

        # Keyboard input
        key = cv2.waitKey(1) & 0xFF
        if key == 27 or key == ord("q"):
            break
        elif key == ord("d") or key == ord("D"):
            debug_mode = not debug_mode
            print(f"[Gesture Test] Debug mode: {'ON' if debug_mode else 'OFF'}")
        elif key == ord("t") or key == ord("T"):
            test_mode = not test_mode
            if test_mode:
                test_start_time = time.time()
                gesture_history = []
                print("[Gesture Test] Test mode ON - Hold gesture for 5 seconds")
            else:
                if len(gesture_history) > 30:
                    most_common = max(set(gesture_history), key=gesture_history.count)
                    count = gesture_history.count(most_common)
                    total = len(gesture_history)
                    print(f"[Gesture Test] Result: {most_common} ({count}/{total} = {count/total*100:.1f}%)")
                print("[Gesture Test] Test mode OFF")
        elif key == ord("r") or key == ord("R"):
            gesture_ctrl.reset()
            gesture_history = []
            print("[Gesture Test] Gesture history reset")

    cap.release()
    cv2.destroyAllWindows()
    print("\n[Gesture Test] Testing complete!")

if __name__ == "__main__":
    main()
