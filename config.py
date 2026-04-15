# =============================================================================
# config.py — Central Configuration File
# =============================================================================
# All tuneable parameters are kept here so individual modules stay clean.
#
# ── Camera options ───────────────────────────────────────────────────────
#
#  Option A — DroidCam (after connecting via DroidCam Windows Desktop Client):
#    1. Download DroidCam for Windows from https://droidcam.app
#    2. Open the Windows app, enter your phone IP + port 4747, click Start
#    3. Set CAMERA_URL = None and CAMERA_INDEX = 0
#
#  Option B — IP Webcam (RECOMMENDED - works directly with OpenCV, no driver):
#    1. Install "IP Webcam" from Google Play Store
#    2. Open app -> scroll to bottom -> "Start server"
#    3. Note the IP shown (e.g. 192.168.1.28:8080)
#    4. Set CAMERA_URL = "http://192.168.1.28:8080/video"
#       Replace IP with what your phone shows.
#
#  Option C — USB webcam / built-in webcam:
#    Set CAMERA_URL = None and CAMERA_INDEX = 0 (or 1, 2...)
# =============================================================================

# ── Camera ───────────────────────────────────────────────────────────────
# Use CAMERA_URL for any HTTP stream (IP Webcam, DroidCam Wi-Fi, RTSP, etc.)
# Set to None to use the local camera by index instead.
CAMERA_URL  = None 
CAMERA_INDEX = 1 
                       # e.g. "http://192.168.1.28:4747/video"  (DroidCam old)
CAMERA_INDEX = 1     # Used only when CAMERA_URL is None

# Set to True to auto-scan indices 0-4 and pick the first working camera
AUTO_SCAN_CAMERA = False

FRAME_WIDTH  = 1280     # Desired capture width  (pixels)
FRAME_HEIGHT = 720      # Desired capture height (pixels)

# ── MediaPipe Hand Tracking ───────────────────────────────────────────────────
MAX_HANDS            = 1     # Track only one hand (keeps FPS high)
DETECTION_CONFIDENCE = 0.5   # Min confidence to detect a hand (lower = easier detection)
TRACKING_CONFIDENCE  = 0.5   # Min confidence to keep tracking

# Set True to show landmark count, gesture state, and finger states on screen
DEBUG_MODE = True

# ── Smoothing ────────────────────────────────────────────────────────────────
# Exponential Moving Average for fingertip coordinates.
# 0.3 = very smooth (slight lag)  |  0.7 = more responsive (slight jitter)
# Recommended range for writing: 0.4 – 0.55
LANDMARK_SMOOTH_ALPHA = 0.5

# Enable Kalman filtering for better prediction and reduced lag
# NOTE: Keep False — np.linalg.inv() per frame per landmark kills FPS
USE_KALMAN_FILTER = False

# Velocity-based dynamic smoothing (faster movement = less smoothing)
# NOTE: Keep False — adds per-frame cost; One Euro Filter handles this better
ENABLE_VELOCITY_SMOOTHING = False
VELOCITY_SMOOTH_THRESHOLD = 15.0  # pixels per frame
VELOCITY_SMOOTH_ALPHA_LOW = 0.3   # smoothing when moving slowly
VELOCITY_SMOOTH_ALPHA_HIGH = 0.7  # smoothing when moving fast

# Ignore moves smaller than this many pixels (eliminates micro-jitter dots)
DRAW_DEADZONE_PX = 2

# ── Drawing ───────────────────────────────────────────────────────────────────
# Available colours (BGR format for OpenCV)
COLORS = {
    "cyan":   (255, 220,  57),   # default drawing colour
    "red":    (  0,   0, 255),
    "green":  (  0, 255,   0),
    "blue":   (255,   0,   0),
    "white":  (255, 255, 255),
    "yellow": (  0, 255, 255),
    "purple": (255,   0, 255),
}

DEFAULT_COLOR     = COLORS["cyan"]  # Colour active on startup
DRAW_THICKNESS    = 6               # Pen stroke width (pixels)
FINGER_TIP_RADIUS = 10              # Circle drawn at fingertip

# Eraser radius (pixels) — how big the eraser circle is
ERASER_THICKNESS  = 30

# Canvas blending: controls how strongly the drawing overlay appears on video
# 1.0 = fully opaque strokes; lower values make strokes semi-transparent
CANVAS_ALPHA = 1.0

# ── AR Features ───────────────────────────────────────────────────────────────
# Enable AR-style effects and enhancements
ENABLE_AR_FEATURES = True

# Particle trail effect for drawing
ENABLE_PARTICLE_TRAIL = False  # Set to True for particle effects
PARTICLE_COUNT = 20
PARTICLE_LIFETIME = 30  # frames

# Glowing stroke effect
ENABLE_GLOW_STROKES = False
GLOW_INTENSITY = 0.3
GLOW_BLUR_AMOUNT = 5

# Shape auto-completion (detects and completes shapes)
ENABLE_SHAPE_COMPLETION = False
SHAPE_COMPLETION_THRESHOLD = 0.85  # confidence threshold

# Emoji/sticker stamps
ENABLE_STICKERS = True
STICKER_SIZE = 60

# ── Drawing Tools ─────────────────────────────────────────────────────────────
# Available drawing modes
DRAWING_MODES = ["freehand", "line", "rectangle", "circle", "arrow"]

# Shape preview settings
SHAPE_PREVIEW_COLOR = (120, 120, 120)
SHAPE_PREVIEW_THICKNESS = 2

# History settings
MAX_HISTORY = 50  # Maximum undo/redo steps

# ── Toolbar ──────────────────────────────────────────────────────────────────
# Height (px) of the top color-picker / thickness toolbar panel
TOOLBAR_HEIGHT = 70

# ── Output ────────────────────────────────────────────────────────────────────
OUTPUT_DIR = "outputs"   # Folder where saved screenshots go

# ── UI Text ───────────────────────────────────────────────────────────────────
FONT_SCALE   = 0.65
FONT_COLOR   = (200, 200, 200)
FONT_COLOR_ACTIVE = (80, 255, 140)   # Bright green when drawing is active
STATUS_ORIGIN = (20, 40)             # Top-left corner of status text
