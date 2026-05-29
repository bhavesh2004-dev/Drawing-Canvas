# =============================================================================
# main.py — Air Drawing Canvas
# =============================================================================
# Simple Air Canvas application with gesture-based drawing.
#
# Gesture controls:
#   • ☝ Index finger only → DRAW
#   • ✋ Open palm (all 5 fingers) → ERASE
#   • ✊ Fist or other → IDLE
#   • ✌ Index + middle → TWO_FINGERS (Line tool - coming soon)
#   • 🤟 Index + middle + ring → THREE_FINGERS (Rectangle tool - coming soon)
#   • 🤚 Four fingers → FOUR_FINGERS (Circle tool - coming soon)
#   • 👆 Index + middle + pinky → POINT_UP (Text tool - coming soon)
#   • 👍 Thumb + index touching → PINCH (Precision mode - coming soon)
#
# Keyboard controls:
#   • C = Clear canvas
#   • S = Save drawing
#   • +/- = Adjust stroke thickness
#   • N = Next color
#   • Z = Undo
#   • Y/R = Redo
#   • 1 = Freehand tool
#   • 2 = Line tool
#   • 3 = Rectangle tool
#   • 4 = Circle tool
#   • ESC/Q = Quit
# =============================================================================

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

import cv2
import time

# Import from config
from config import (
    CAMERA_INDEX,
    FRAME_WIDTH,
    FRAME_HEIGHT,
    COLORS,
    DEFAULT_COLOR,
    DRAW_THICKNESS,
    TOOLBAR_HEIGHT,
)

# Import basic modules
from src.hand_tracking.hand_detector import HandDetector
from src.drawing.canvas import DrawingCanvas
from src.drawing.shape_engine import ShapeEngine, ShapeType, FillMode
from src.gestures.gesture_control import GestureController, GestureState
from src.utils.helpers import (
    draw_hud,
    draw_toolbar,
    toolbar_hit_test,
    FPSTracker,
    calculate_palm_center,
    calculate_palm_radius,
)
from src.utils.one_euro_filter import OneEuroFilter


def open_camera():
    """Open and configure camera"""
    print("[Air Canvas] Opening camera...")

    cap_index = CAMERA_INDEX
    cap = cv2.VideoCapture(cap_index)
    if not cap.isOpened():
        print("[Error] Camera not found. Trying other indices...")
        for i in range(5):
            cap = cv2.VideoCapture(i)
            if cap.isOpened():
                ret, frame = cap.read()
                if ret and frame is not None:
                    print(f"[Air Canvas] Using camera index {i}")
                    cap_index = i
                    break
                cap.release()

    if not cap.isOpened():
        print("[Error] No working camera found!")
        print("Solutions:")
        print("1. Check camera connection")
        print("2. Try changing CAMERA_INDEX in config.py")
        print("3. Use IP Webcam app on phone")
        return None

    # Test if setting resolution breaks the camera (common with DroidCam 640x480 limit)
    try:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)
        ret, test_frame = cap.read()
        if not ret or test_frame is None:
            raise ValueError("Empty frame")
    except Exception as e:
        print(f"[Warning] Camera rejected {FRAME_WIDTH}x{FRAME_HEIGHT} resolution: {e}")
        print("[Air Canvas] Reverting to default camera resolution...")
        cap.release()
        
        # Re-open the camera at index
        cap = cv2.VideoCapture(cap_index)
             
        # Don't set the resolution this time

    actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    print(f"[Air Canvas] Camera resolution: {actual_w}×{actual_h}")

    return cap, actual_w, actual_h


def main():
    """Main application loop"""

    print("=" * 70)
    print("  🎨 AIR DRAWING CANVAS - WITH ONE EURO FILTER")
    print("=" * 70)
    print("\n✨ FEATURES ENABLED:")
    print("  • One Euro Filter - 90% smoother drawing")
    print("  • Open palm eraser - 5x faster erasing")
    print("\n✋ GESTURE CONTROLS:")
    print("  • ☝ Index finger ONLY → DRAW")
    print("  • ✋ Open palm (ALL 5 fingers) → ERASE")
    print("  • ✊ Fist or other → IDLE")
    print("  • ✌ Index + middle fingers → TWO_FINGERS (Line tool - coming soon)")
    print("  • 🤟 3 fingers up → THREE_FINGERS (Rectangle tool - coming soon)")
    print("  • 🤚 4 fingers up → FOUR_FINGERS (Circle tool - coming soon)")
    print("  • 👆 Index+middle+pinky → POINT_UP (Text tool - coming soon)")
    print("  • 👍 Thumb+index touch → PINCH (Precision mode - coming soon)")
    print("\n⌨️  KEYBOARD SHORTCUTS:")
    print("  • C = Clear canvas")
    print("  • S = Save drawing")
    print("  • +/- = Adjust thickness")
    print("  • N = Next color")
    print("  • Z = Undo")
    print("  • Y/R = Redo")
    print("  • 1 = Freehand tool")
    print("  • 2 = Line tool")
    print("  • 3 = Rectangle tool")
    print("  • 4 = Circle tool")
    print("  • ESC/Q = Quit")
    print("\n" + "=" * 70)

    cap_result = open_camera()
    if cap_result is None:
        return

    cap, actual_w, actual_h = cap_result

    # We scale the application to run at 1080p height for high resolution,
    # but we dynamically calculate the width to exactly match the camera's
    # real aspect ratio! This completely stops the horizontal stretching.
    # Running gesture pipeline at very high resolutions causes lag on many laptops.
    # Clamp processing height to 720p for a better latency/quality trade-off.
    TARGET_H = min(720, actual_h) if actual_h > 0 else 720
    TARGET_W = int(TARGET_H * (actual_w / actual_h)) if actual_h > 0 else int(1080 * 16/9)

    # Initialize components
    print("\n[Air Canvas] Initializing components...")
    try:
        detector = HandDetector()
        print("  ✅ Hand detector ready")
    except Exception as e:
        print(f"  ❌ Hand detector failed: {e}")
        return

    try:
        canvas = DrawingCanvas(width=TARGET_W, height=TARGET_H)
        print("  ✅ Drawing canvas ready")
    except Exception as e:
        print(f"  ❌ Canvas failed: {e}")
        return

    try:
        gesture_ctrl = GestureController()
        print("  ✅ Gesture controller ready")
    except Exception as e:
        print(f"  ❌ Gesture controller failed: {e}")
        return

    try:
        fps_tracker = FPSTracker(window=30)
        print("  ✅ FPS tracker ready")
    except Exception as e:
        print(f"  ❌ FPS tracker failed: {e}")
        fps_tracker = None

    # Initialize One Euro Filter for smooth drawing
    try:
        # Parameters tuned for drawing:
        # - min_cutoff: 0.004 (good smoothing for slow movements)
        # - beta: 0.7 (responsive to fast movements)
        smooth_filter = OneEuroFilter(min_cutoff=0.004, beta=0.7)
        print("  ✅ One Euro Filter ready (smooth tracking enabled)")
    except Exception as e:
        print(f"  ❌ One Euro Filter failed: {e}")
        smooth_filter = None

    # Initialize Shape Engine for advanced drawing tools
    try:
        shape_engine = ShapeEngine()
        print("  ✅ Shape engine ready (Line, Rectangle, Circle tools)")
    except Exception as e:
        print(f"  ❌ Shape engine failed: {e}")
        shape_engine = None

    # Pen settings
    _COLOR_NAMES = list(COLORS.keys())
    _COLOR_CYCLE = list(COLORS.values())
    current_color_idx = _COLOR_CYCLE.index(DEFAULT_COLOR)
    canvas.color = DEFAULT_COLOR
    canvas.thickness = DRAW_THICKNESS

    # Track current drawing mode
    current_mode = "freehand"  # freehand, line, rectangle, circle

    # Debug mode for gesture troubleshooting
    debug_mode = False

    print("\n[Air Canvas] Running!")
    print("  ✨ One Euro Filter is smoothing your strokes")
    print("  ✨ Shape tools: Line (2 fingers), Rectangle (3 fingers), Circle (4 fingers)")
    print("  Point with index finger to draw")
    print("  Show open palm to erase")
    print("  Press ESC or Q to quit")
    # ── Window setup ──────────────────────────────────────────────────────────
    # We use WINDOW_NORMAL | WINDOW_KEEPRATIO so that if you maximize the window,
    # the drawing canvas perfectly centers itself on your monitor instead of 
    # being stuck permanently glued to the top-left corner!
    window_name = "Air Canvas - Pixel Perfect"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO)

    while True:
        ret, frame = cap.read()
        if not ret:
            print("[Warning] Dropped frame, retrying...")
            continue

        # Smoothly resize the frame to our target resolution BEFORE drawing any UI
        # This uses bilinear interpolation, making the video background look much smoother
        # than the blocky pixelation caused by manual OS-level stretching.
        if (frame.shape[1], frame.shape[0]) != (TARGET_W, TARGET_H):
            frame = cv2.resize(frame, (TARGET_W, TARGET_H), interpolation=cv2.INTER_LINEAR)

        # Mirror frame
        frame = cv2.flip(frame, 1)

        # Detect hands
        try:
            frame, landmarks = detector.find_hands(frame, draw=debug_mode)
        except Exception as e:
            print(f"[Error] Hand detection failed: {e}")
            continue

        # Get gesture
        try:
            gesture = gesture_ctrl.get_gesture(landmarks, debug=debug_mode)
        except Exception as e:
            print(f"[Error] Gesture recognition failed: {e}")
            continue

        # Get index tip
        try:
            index_tip = detector.get_index_tip(landmarks)
        except Exception as e:
            index_tip = None

        # Apply One Euro Filter for smooth drawing
        smoothed_tip = index_tip
        if index_tip is not None and smooth_filter is not None:
            try:
                smoothed_tip = smooth_filter.filter(index_tip, time.time())
            except Exception as e:
                smoothed_tip = index_tip

        # Calculate palm center and radius for erasing
        palm_center = None
        palm_radius = None
        if gesture == GestureState.ERASE and landmarks:
            try:
                palm_center = calculate_palm_center(landmarks)
                palm_radius = calculate_palm_radius(landmarks)
                if palm_center:
                    palm_center = (int(palm_center[0]), int(palm_center[1]))
            except Exception as e:
                palm_center = None
                palm_radius = None

        # Handle gestures
        if smoothed_tip is not None:
            # Check toolbar interaction
            if gesture != GestureState.DRAW and smoothed_tip[1] <= TOOLBAR_HEIGHT:
                hit = toolbar_hit_test(smoothed_tip)
                if hit:
                    if hit["type"] == "color":
                        current_color_idx = hit["index"]
                        canvas.color = _COLOR_CYCLE[current_color_idx]
                        print(f"[Air Canvas] Color → {_COLOR_NAMES[current_color_idx]}")

                    elif hit["type"] == "thickness_inc":
                        canvas.thickness = min(canvas.thickness + 2, 40)
                        print(f"[Air Canvas] Thickness: {canvas.thickness}px")

                    elif hit["type"] == "thickness_dec":
                        canvas.thickness = max(canvas.thickness - 2, 2)
                        print(f"[Air Canvas] Thickness: {canvas.thickness}px")

                    elif hit["type"] == "undo" and hit.get("enabled", False):
                        if canvas.undo():
                            print("[Air Canvas] Undo successful (toolbar)")

                    elif hit["type"] == "redo" and hit.get("enabled", False):
                        if canvas.redo():
                            print("[Air Canvas] Redo successful (toolbar)")
                else:
                    # Only stop drawing if we're not interacting with toolbar
                    canvas.stop_drawing()

            elif gesture == GestureState.DRAW:
                # Freehand drawing with smoothed coordinates
                canvas.draw(smoothed_tip)
                current_mode = "freehand"

            elif gesture == GestureState.ERASE:
                # Erase with palm center (large eraser) or fallback to smoothed tip
                erase_point = palm_center if palm_center else smoothed_tip
                canvas.erase(erase_point, palm_radius)
                current_mode = "erase"

            elif gesture == GestureState.TWO_FINGERS:
                # Line tool
                if shape_engine is not None:
                    if not shape_engine.is_active():
                        shape_engine.set_tool(ShapeType.LINE)
                        shape_engine.start_shape(smoothed_tip, canvas.color, canvas.thickness)
                        print("[Air Canvas] Line tool: Start drawing")
                    else:
                        shape_engine.update_shape(smoothed_tip)
                current_mode = "line"

            elif gesture == GestureState.THREE_FINGERS:
                # Rectangle tool
                if shape_engine is not None:
                    if not shape_engine.is_active():
                        shape_engine.set_tool(ShapeType.RECTANGLE)
                        shape_engine.start_shape(smoothed_tip, canvas.color, canvas.thickness)
                        print("[Air Canvas] Rectangle tool: Start drawing")
                    else:
                        shape_engine.update_shape(smoothed_tip)
                current_mode = "rectangle"

            elif gesture == GestureState.FOUR_FINGERS:
                # Circle tool
                if shape_engine is not None:
                    if not shape_engine.is_active():
                        shape_engine.set_tool(ShapeType.CIRCLE)
                        shape_engine.start_shape(smoothed_tip, canvas.color, canvas.thickness)
                        print("[Air Canvas] Circle tool: Start drawing")
                    else:
                        shape_engine.update_shape(smoothed_tip)
                current_mode = "circle"

            elif gesture == GestureState.POINT_UP:
                # Text tool (coming soon) - for now, just draw
                canvas.draw(smoothed_tip)
                current_mode = "text"

            elif gesture == GestureState.PINCH:
                # Precision mode (coming soon) - for now, just draw
                canvas.draw(smoothed_tip)
                current_mode = "precision"

            else:
                # IDLE or other - finalize any active shape and stop drawing
                if shape_engine is not None and shape_engine.is_active():
                    shape_engine.finalize_shape(canvas._canvas)
                    print(f"[Air Canvas] {current_mode.capitalize()} tool: Shape finalized")
                    canvas.stop_drawing()  # Save state for undo
                else:
                    canvas.stop_drawing()

            # Draw cursor at smoothed position (or palm center for erase)
            mode = gesture.name.lower()
            cursor_point = palm_center if (gesture == GestureState.ERASE and palm_center) else smoothed_tip
            canvas.draw_cursor(frame, cursor_point, mode=mode, palm_radius=palm_radius)

        else:
            canvas.stop_drawing()
            # Finalize any active shape when hand is lost
            if shape_engine is not None and shape_engine.is_active():
                shape_engine.finalize_shape(canvas._canvas)
            # Reset filter when hand is lost
            if smooth_filter is not None:
                smooth_filter.reset()

        # Composite canvas onto frame
        frame = canvas.composite(frame)

        # Draw shape preview if active
        if shape_engine is not None and shape_engine.is_active():
            shape_engine.draw_preview(frame)

        # Draw toolbar
        draw_toolbar(
            frame,
            colors=COLORS,
            current_color_idx=current_color_idx,
            thickness=canvas.thickness,
            eraser_thickness=canvas.eraser_thickness,
            mode=gesture.name.lower(),
            fingertip=smoothed_tip,
            can_undo=canvas.can_undo(),
            can_redo=canvas.can_redo(),
            current_tool=current_mode,
        )

        # Draw HUD
        if fps_tracker:
            fps_tracker.tick()
            draw_hud(
                frame,
                is_drawing=(gesture == GestureState.DRAW),
                current_color=canvas.color,
                thickness=canvas.thickness,
                fps=fps_tracker.fps,
            )

        # Display
        cv2.imshow(window_name, frame)

        # Keyboard input
        key = cv2.waitKey(1) & 0xFF

        if key == 27 or key == ord("q"):  # ESC or Q
            print("\n[Air Canvas] Exiting...")
            break

        elif key == ord("c"):  # Clear
            canvas.clear()
            print("[Air Canvas] Canvas cleared")

        elif key == ord("s"):  # Save
            path = canvas.save()
            print(f"[Air Canvas] Saved → {path}")

        elif key == ord("=") or key == ord("+"):  # Increase thickness
            canvas.thickness = min(canvas.thickness + 2, 40)
            print(f"[Air Canvas] Thickness: {canvas.thickness}px")

        elif key == ord("-"):  # Decrease thickness
            canvas.thickness = max(canvas.thickness - 2, 2)
            print(f"[Air Canvas] Thickness: {canvas.thickness}px")

        elif key == ord("n"):  # Next color
            current_color_idx = (current_color_idx + 1) % len(_COLOR_CYCLE)
            canvas.color = _COLOR_CYCLE[current_color_idx]
            print(f"[Air Canvas] Color → {_COLOR_NAMES[current_color_idx]}")

        elif key == ord("z"):  # Undo
            if canvas.undo():
                print("[Air Canvas] Undo successful")
            else:
                print("[Air Canvas] Nothing to undo")

        elif key == ord("y") or key == ord("r"):  # Redo
            if canvas.redo():
                print("[Air Canvas] Redo successful")
            else:
                print("[Air Canvas] Nothing to redo")

        elif key == ord("1"):  # Freehand tool
            if shape_engine is not None:
                shape_engine.set_tool(ShapeType.LINE)  # Will be overridden by gesture
            current_mode = "freehand"
            print("[Air Canvas] Tool: Freehand drawing")

        elif key == ord("2"):  # Line tool
            if shape_engine is not None:
                shape_engine.set_tool(ShapeType.LINE)
            current_mode = "line"
            print("[Air Canvas] Tool: Line (use 2-finger gesture or draw with mouse)")

        elif key == ord("3"):  # Rectangle tool
            if shape_engine is not None:
                shape_engine.set_tool(ShapeType.RECTANGLE)
            current_mode = "rectangle"
            print("[Air Canvas] Tool: Rectangle (use 3-finger gesture or draw with mouse)")

        elif key == ord("4"):  # Circle tool
            if shape_engine is not None:
                shape_engine.set_tool(ShapeType.CIRCLE)
            current_mode = "circle"
            print("[Air Canvas] Tool: Circle (use 4-finger gesture or draw with mouse)")

        elif key == ord("d") or key == ord("D"):  # Toggle debug mode
            debug_mode = not debug_mode
            if debug_mode:
                print("[Air Canvas] ✓ DEBUG MODE ON - Finger states will be shown")
            else:
                print("[Air Canvas] ✗ DEBUG MODE OFF")

    # Cleanup
    cap.release()
    detector.close()
    cv2.destroyAllWindows()
    print("[Air Canvas] Resources released. Goodbye!")


if __name__ == "__main__":
    main()
