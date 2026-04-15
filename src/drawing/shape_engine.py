"""
shape_engine.py — Advanced Shape Drawing Engine

Provides sophisticated shape drawing tools with real-time preview:
- Lines (with optional arrows)
- Rectangles (filled or outline)
- Circles (filled or outline)
- Ellipses (filled or outline)

Features:
- Real-time preview while drawing
- Anti-aliased rendering
- Fill options
- Size and color customization
"""

import cv2
import numpy as np
import math
from enum import Enum
from typing import Optional, Tuple, List


class ShapeType(Enum):
    """Types of shapes that can be drawn."""
    LINE = "line"
    RECTANGLE = "rectangle"
    CIRCLE = "circle"
    ELLIPSE = "ellipse"
    ARROW = "arrow"


class FillMode(Enum):
    """Fill modes for shapes."""
    OUTLINE = "outline"    # Just the border
    FILLED = "filled"      # Completely filled
    SEMI = "semi"          # Semi-transparent fill


class Shape:
    """
    Represents a single shape with all its properties.

    Attributes:
        shape_type: Type of shape
        start_point: Starting point (x, y)
        end_point: Ending point (x, y)
        color: BGR color tuple
        thickness: Line thickness
        fill_mode: Fill mode (outline/filled/semi)
        extra_params: Additional shape-specific parameters
    """

    def __init__(
        self,
        shape_type: ShapeType,
        start_point: Tuple[int, int],
        end_point: Tuple[int, int],
        color: Tuple[int, int, int],
        thickness: int = 2,
        fill_mode: FillMode = FillMode.OUTLINE,
        extra_params: dict = None
    ):
        self.shape_type = shape_type
        self.start_point = start_point
        self.end_point = end_point
        self.color = color
        self.thickness = max(1, thickness)
        self.fill_mode = fill_mode
        self.extra_params = extra_params or {}

    def draw(self, canvas: np.ndarray) -> None:
        """
        Draw the shape on the canvas.

        Args:
            canvas: NumPy array to draw on (modified in-place)
        """
        if self.shape_type == ShapeType.LINE:
            self._draw_line(canvas)
        elif self.shape_type == ShapeType.RECTANGLE:
            self._draw_rectangle(canvas)
        elif self.shape_type == ShapeType.CIRCLE:
            self._draw_circle(canvas)
        elif self.shape_type == ShapeType.ELLIPSE:
            self._draw_ellipse(canvas)
        elif self.shape_type == ShapeType.ARROW:
            self._draw_arrow(canvas)

    def _draw_line(self, canvas: np.ndarray) -> None:
        """Draw a straight line."""
        cv2.line(
            canvas,
            self.start_point,
            self.end_point,
            self.color,
            self.thickness,
            lineType=cv2.LINE_AA
        )

    def _draw_rectangle(self, canvas: np.ndarray) -> None:
        """Draw a rectangle."""
        if self.fill_mode == FillMode.FILLED:
            cv2.rectangle(
                canvas,
                self.start_point,
                self.end_point,
                self.color,
                -1,  # Filled
                lineType=cv2.LINE_AA
            )
        elif self.fill_mode == FillMode.SEMI:
            # Semi-transparent fill
            overlay = canvas.copy()
            cv2.rectangle(
                overlay,
                self.start_point,
                self.end_point,
                self.color,
                -1,
                lineType=cv2.LINE_AA
            )
            cv2.addWeighted(overlay, 0.3, canvas, 0.7, 0, canvas)
            # Draw outline
            cv2.rectangle(
                canvas,
                self.start_point,
                self.end_point,
                self.color,
                self.thickness,
                lineType=cv2.LINE_AA
            )
        else:  # OUTLINE
            cv2.rectangle(
                canvas,
                self.start_point,
                self.end_point,
                self.color,
                self.thickness,
                lineType=cv2.LINE_AA
            )

    def _draw_circle(self, canvas: np.ndarray) -> None:
        """Draw a circle."""
        center = (
            (self.start_point[0] + self.end_point[0]) // 2,
            (self.start_point[1] + self.end_point[1]) // 2
        )
        radius = int(math.hypot(
            self.end_point[0] - self.start_point[0],
            self.end_point[1] - self.start_point[1]
        ) / 2)

        if radius <= 0:
            return

        if self.fill_mode == FillMode.FILLED:
            cv2.circle(
                canvas,
                center,
                radius,
                self.color,
                -1,  # Filled
                lineType=cv2.LINE_AA
            )
        elif self.fill_mode == FillMode.SEMI:
            # Semi-transparent fill
            overlay = canvas.copy()
            cv2.circle(
                overlay,
                center,
                radius,
                self.color,
                -1,
                lineType=cv2.LINE_AA
            )
            cv2.addWeighted(overlay, 0.3, canvas, 0.7, 0, canvas)
            # Draw outline
            cv2.circle(
                canvas,
                center,
                radius,
                self.color,
                self.thickness,
                lineType=cv2.LINE_AA
            )
        else:  # OUTLINE
            cv2.circle(
                canvas,
                center,
                radius,
                self.color,
                self.thickness,
                lineType=cv2.LINE_AA
            )

    def _draw_ellipse(self, canvas: np.ndarray) -> None:
        """Draw an ellipse."""
        center = (
            (self.start_point[0] + self.end_point[0]) // 2,
            (self.start_point[1] + self.end_point[1]) // 2
        )
        axes = (
            abs(self.end_point[0] - self.start_point[0]) // 2,
            abs(self.end_point[1] - self.start_point[1]) // 2
        )

        if axes[0] <= 0 or axes[1] <= 0:
            return

        if self.fill_mode == FillMode.FILLED:
            cv2.ellipse(
                canvas,
                center,
                axes,
                0,  # angle
                0,  # startAngle
                360,  # endAngle
                self.color,
                -1,  # Filled
                lineType=cv2.LINE_AA
            )
        elif self.fill_mode == FillMode.SEMI:
            # Semi-transparent fill
            overlay = canvas.copy()
            cv2.ellipse(
                overlay,
                center,
                axes,
                0,
                0,
                360,
                self.color,
                -1,
                lineType=cv2.LINE_AA
            )
            cv2.addWeighted(overlay, 0.3, canvas, 0.7, 0, canvas)
            # Draw outline
            cv2.ellipse(
                canvas,
                center,
                axes,
                0,
                0,
                360,
                self.color,
                self.thickness,
                lineType=cv2.LINE_AA
            )
        else:  # OUTLINE
            cv2.ellipse(
                canvas,
                center,
                axes,
                0,
                0,
                360,
                self.color,
                self.thickness,
                lineType=cv2.LINE_AA
            )

    def _draw_arrow(self, canvas: np.ndarray) -> None:
        """Draw a line with an arrowhead at the end."""
        # Draw the main line
        cv2.line(
            canvas,
            self.start_point,
            self.end_point,
            self.color,
            self.thickness,
            lineType=cv2.LINE_AA
        )

        # Calculate arrowhead
        arrow_length = self.thickness * 3
        angle = math.atan2(
            self.end_point[1] - self.start_point[1],
            self.end_point[0] - self.start_point[0]
        )

        # Arrowhead points
        arrow_angle = math.pi / 6  # 30 degrees
        left_wing = (
            int(self.end_point[0] - arrow_length * math.cos(angle - arrow_angle)),
            int(self.end_point[1] - arrow_length * math.sin(angle - arrow_angle))
        )
        right_wing = (
            int(self.end_point[0] - arrow_length * math.cos(angle + arrow_angle)),
            int(self.end_point[1] - arrow_length * math.sin(angle + arrow_angle))
        )

        # Draw arrowhead
        arrow_points = [self.end_point, left_wing, right_wing]
        cv2.polylines(
            canvas,
            [np.array(arrow_points)],
            True,
            self.color,
            self.thickness,
            lineType=cv2.LINE_AA
        )


class ShapeEngine:
    """
    Manages shape drawing with real-time preview.

    Features:
    - Start/update/finalize shape drawing workflow
    - Real-time preview on frame
    - Multiple shape types
    - Fill mode support
    """

    def __init__(self, preview_color: Tuple[int, int, int] = (120, 120, 120)):
        """
        Initialize shape engine.

        Args:
            preview_color: Color for shape preview (BGR)
        """
        self.current_shape: Optional[Shape] = None
        self.is_drawing = False
        self.preview_color = preview_color
        self.current_tool: ShapeType = ShapeType.LINE
        self.fill_mode: FillMode = FillMode.OUTLINE

    def set_tool(self, tool: ShapeType) -> None:
        """Set the current drawing tool."""
        self.current_tool = tool

    def set_fill_mode(self, mode: FillMode) -> None:
        """Set the fill mode for shapes."""
        self.fill_mode = mode

    def start_shape(
        self,
        point: Tuple[int, int],
        color: Tuple[int, int, int],
        thickness: int
    ) -> None:
        """
        Start drawing a new shape.

        Args:
            point: Starting point (x, y)
            color: BGR color tuple
            thickness: Line thickness
        """
        self.current_shape = Shape(
            self.current_tool,
            point,
            point,  # Initially start == end
            color,
            thickness,
            self.fill_mode
        )
        self.is_drawing = True

    def update_shape(self, point: Tuple[int, int]) -> None:
        """
        Update the end point of the current shape.

        Args:
            point: New end point (x, y)
        """
        if self.is_drawing and self.current_shape is not None:
            self.current_shape.end_point = point

    def finalize_shape(self, canvas: np.ndarray) -> Optional[Shape]:
        """
        Finalize and draw the shape on canvas.

        Args:
            canvas: Canvas to draw on

        Returns:
            The finalized shape, or None if no shape was being drawn
        """
        if not self.is_drawing or self.current_shape is None:
            return None

        # Draw the shape on canvas
        self.current_shape.draw(canvas)

        # Store the shape for return
        shape = self.current_shape

        # Reset state
        self.reset()

        return shape

    def draw_preview(self, frame: np.ndarray) -> None:
        """
        Draw shape preview on frame.

        Args:
            frame: Frame to draw preview on (modified in-place)
        """
        if not self.is_drawing or self.current_shape is None:
            return

        # Create a preview shape with gray color and thinner lines
        preview_shape = Shape(
            self.current_shape.shape_type,
            self.current_shape.start_point,
            self.current_shape.end_point,
            self.preview_color,
            max(2, self.current_shape.thickness // 2),
            self.current_shape.fill_mode
        )

        # Draw preview on frame
        preview_shape.draw(frame)

        # Draw start and end points
        cv2.circle(frame, self.current_shape.start_point, 3, (255, 255, 0), -1)
        cv2.circle(frame, self.current_shape.end_point, 3, (0, 255, 255), -1)

        # Draw dimensions
        self._draw_dimensions(frame)

    def _draw_dimensions(self, frame: np.ndarray) -> None:
        """Draw shape dimensions on frame."""
        if self.current_shape is None:
            return

        start = self.current_shape.start_point
        end = self.current_shape.end_point

        # Calculate dimensions
        width = abs(end[0] - start[0])
        height = abs(end[1] - start[1])
        distance = math.sqrt(width**2 + height**2)

        # Format dimension text
        if self.current_shape.shape_type == ShapeType.LINE:
            text = f"{distance:.0f}px"
        elif self.current_shape.shape_type == ShapeType.RECTANGLE:
            text = f"{width:.0f}x{height:.0f}"
        elif self.current_shape.shape_type == ShapeType.CIRCLE:
            text = f"r={distance/2:.0f}px"
        else:
            text = f"{width:.0f}x{height:.0f}"

        # Draw text near end point
        text_pos = (end[0] + 10, end[1] + 10)
        cv2.putText(
            frame,
            text,
            text_pos,
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 255, 255),
            1,
            cv2.LINE_AA
        )

    def reset(self) -> None:
        """Reset the shape engine (cancel current shape)."""
        self.current_shape = None
        self.is_drawing = False

    def is_active(self) -> bool:
        """Check if currently drawing a shape."""
        return self.is_drawing

    def get_current_tool(self) -> ShapeType:
        """Get the current tool."""
        return self.current_tool