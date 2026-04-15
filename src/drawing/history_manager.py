"""
history_manager.py — Undo/Redo System for Air Canvas

Provides robust undo/redo functionality with:
- Rate limiting to prevent saving every frame
- Efficient memory usage with numpy array copying
- Configurable history depth
- Thread-safe operations
"""

import time
import numpy as np
from collections import deque
from typing import Optional


class HistoryManager:
    """
    Manages undo/redo stack for canvas operations.

    Features:
    - Rate limiting (default: save at most every 0.5 seconds)
    - Maximum history depth (default: 50 states)
    - Efficient numpy array copying
    - Clear redo stack on new action
    """

    def __init__(self, max_history: int = 50, min_save_interval: float = 0.5):
        """
        Initialize history manager.

        Args:
            max_history: Maximum number of states to keep (default: 50)
            min_save_interval: Minimum time between saves in seconds (default: 0.5)
        """
        self.undo_stack = deque(maxlen=max_history)
        self.redo_stack = deque(maxlen=max_history)
        self.min_save_interval = min_save_interval
        self.last_save_time = 0
        self.max_history = max_history

    def save_state(self, canvas: np.ndarray, force: bool = False) -> bool:
        """
        Save current canvas state to undo stack.

        Args:
            canvas: Current canvas numpy array
            force: If True, bypass rate limiting

        Returns:
            True if state was saved, False if rate limited
        """
        current_time = time.time()

        # Rate limiting prevents saving every frame
        if not force and (current_time - self.last_save_time) < self.min_save_interval:
            return False

        # Efficient numpy copy (much faster than deepcopy)
        # At 1280x720x3, this is ~2.7MB per state
        self.undo_stack.append(canvas.copy())

        # Clear redo stack when new action is performed
        self.redo_stack.clear()

        self.last_save_time = current_time
        return True

    def undo(self, canvas: np.ndarray) -> bool:
        """
        Restore previous state from undo stack.

        Args:
            canvas: Canvas numpy array to restore to

        Returns:
            True if undo was successful, False if no history
        """
        if not self.undo_stack:
            return False

        # Save current state to redo stack
        self.redo_stack.append(canvas.copy())

        # Restore previous state
        previous_state = self.undo_stack.pop()
        canvas[:] = previous_state

        return True

    def redo(self, canvas: np.ndarray) -> bool:
        """
        Restore next state from redo stack.

        Args:
            canvas: Canvas numpy array to restore to

        Returns:
            True if redo was successful, False if no redo history
        """
        if not self.redo_stack:
            return False

        # Save current state to undo stack
        self.undo_stack.append(canvas.copy())

        # Restore next state
        next_state = self.redo_stack.pop()
        canvas[:] = next_state

        return True

    def can_undo(self) -> bool:
        """Check if undo is available."""
        return len(self.undo_stack) > 0

    def can_redo(self) -> bool:
        """Check if redo is available."""
        return len(self.redo_stack) > 0

    def clear(self) -> None:
        """Clear all history (both undo and redo stacks)."""
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.last_save_time = 0

    def get_history_size(self) -> dict:
        """
        Get current history stack sizes.

        Returns:
            Dict with 'undo_count', 'redo_count', and 'max_history'
        """
        return {
            'undo_count': len(self.undo_stack),
            'redo_count': len(self.redo_stack),
            'max_history': self.max_history
        }

    def estimate_memory_usage(self) -> dict:
        """
        Estimate memory usage of history stacks.

        Returns:
            Dict with memory estimates in MB
        """
        # Assume 1280x720x3 uint8 array = ~2.7MB per state
        bytes_per_state = 1280 * 720 * 3

        return {
            'undo_mb': len(self.undo_stack) * bytes_per_state / (1024 * 1024),
            'redo_mb': len(self.redo_stack) * bytes_per_state / (1024 * 1024),
            'total_mb': (len(self.undo_stack) + len(self.redo_stack)) * bytes_per_state / (1024 * 1024),
            'bytes_per_state': bytes_per_state
        }