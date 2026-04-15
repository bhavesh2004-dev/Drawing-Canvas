# =============================================================================
# src/utils/one_euro_filter.py — One Euro Filter for Smooth Tracking
# =============================================================================
# A simple implementation of the One Euro Filter.
#
# What it does:
#   - Smooths out jittery hand movements
#   - Keeps fast movements responsive (no lag)
#   - Perfect for drawing applications
#
# Algorithm:
#   - Uses two low-pass filters (exponential smoothing)
#   - Adapts cutoff frequency based on velocity
#   - Fast movements = less smoothing (responsive)
#   - Slow movements = more smoothing (stable)
# =============================================================================

import math


class OneEuroFilter:
    """
    One Euro Filter reduces jitter while keeping fast movements responsive.

    Parameters
    ----------
    min_cutoff : float
        Minimum cutoff frequency (default: 0.004).
        Lower = more smoothing, Higher = more responsive.
    beta : float
        Speed coefficient (default: 0.7).
        Higher = more responsive to speed changes.
    d_cutoff : float
        Derivative cutoff frequency (default: 1.0).

    Example
    -------
    >>> filter = OneEuroFilter()
    >>> smoothed_point = filter.filter((x, y), timestamp)
    """

    def __init__(
        self,
        min_cutoff: float = 0.004,
        beta: float = 0.7,
        d_cutoff: float = 1.0,
    ) -> None:
        """
        Initialize the One Euro Filter.

        Parameters
        ----------
        min_cutoff : float
            Minimum cutoff frequency. Lower = smoother but more lag.
            Default: 0.004 (good for drawing)
        beta : float
            Speed coefficient. Higher = more responsive to fast movements.
            Default: 0.7 (good balance)
        d_cutoff : float
            Derivative cutoff frequency.
            Default: 1.0
        """
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff

        # Previous values
        self._prev_x: float | None = None
        self._prev_y: float | None = None
        self._prev_dx: float | None = None
        self._prev_dy: float | None = None
        self._prev_timestamp: float | None = None

        # Filtered values
        self._filtered_x: float = 0.0
        self._filtered_y: float = 0.0

    def _alpha(self, cutoff: float, dt: float) -> float:
        """
        Compute the smoothing coefficient for a given cutoff frequency.

        Parameters
        ----------
        cutoff : float
            Cutoff frequency
        dt : float
            Time delta

        Returns
        -------
        float
            Smoothing coefficient (0 to 1)
        """
        tau = 1.0 / (2.0 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def filter(self, point: tuple[int, int], timestamp: float) -> tuple[int, int]:
        """
        Filter a new point and return the smoothed coordinates.

        Parameters
        ----------
        point : tuple[int, int]
            Raw (x, y) coordinates from hand tracking
        timestamp : float
            Current timestamp in seconds (use time.time())

        Returns
        -------
        tuple[int, int]
            Smoothed (x, y) coordinates
        """
        x, y = float(point[0]), float(point[1])

        # First call: initialize with raw values
        if self._prev_timestamp is None:
            self._filtered_x = x
            self._filtered_y = y
            self._prev_x = x
            self._prev_y = y
            self._prev_timestamp = timestamp
            self._prev_dx = 0.0
            self._prev_dy = 0.0
            return point

        # Compute time delta
        dt = timestamp - self._prev_timestamp
        if dt <= 0:
            dt = 0.033  # Assume ~30 FPS if timestamp didn't change

        # --- Smooth position ---
        # Compute adaptive cutoff based on speed
        dx = (x - self._prev_x) / dt
        dy = (y - self._prev_y) / dt

        # Smooth the derivative (speed)
        alpha_d = self._alpha(self.d_cutoff, dt)
        smoothed_dx = alpha_d * dx + (1.0 - alpha_d) * (self._prev_dx if self._prev_dx is not None else dx)
        smoothed_dy = alpha_d * dy + (1.0 - alpha_d) * (self._prev_dy if self._prev_dy is not None else dy)

        # Compute adaptive cutoff based on smoothed speed
        speed = math.hypot(smoothed_dx, smoothed_dy)
        cutoff = self.min_cutoff + self.beta * speed

        # Smooth position
        alpha = self._alpha(cutoff, dt)
        self._filtered_x = alpha * x + (1.0 - alpha) * self._filtered_x
        self._filtered_y = alpha * y + (1.0 - alpha) * self._filtered_y

        # Store values for next iteration
        self._prev_x = x
        self._prev_y = y
        self._prev_dx = smoothed_dx
        self._prev_dy = smoothed_dy
        self._prev_timestamp = timestamp

        return (int(self._filtered_x), int(self._filtered_y))

    def reset(self) -> None:
        """Reset the filter state (call when hand is lost)."""
        self._prev_x = None
        self._prev_y = None
        self._prev_dx = None
        self._prev_dy = None
        self._prev_timestamp = None
        self._filtered_x = 0.0
        self._filtered_y = 0.0
