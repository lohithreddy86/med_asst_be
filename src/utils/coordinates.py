"""Coordinate conversion utilities.

Implements FR-013: Convert normalized coordinates from PDF coordinate system
(origin bottom-left) to image coordinates (origin top-left).

The frontend sends normalized coordinates with origin at bottom-left (PDF standard).
The backend must convert these to pixel coordinates for image cropping.
"""

from typing import TypedDict


class NormalizedRect(TypedDict):
    """Normalized rectangle coordinates (0-1 range).

    PDF coordinate system: origin at bottom-left, Y increases upward.
    """

    x: float  # Left edge (0-1)
    y: float  # Bottom edge (0-1, PDF coords)
    width: float  # Width (0-1)
    height: float  # Height (0-1)


class PixelCoords(TypedDict):
    """Pixel coordinates for image cropping.

    Image coordinate system: origin at top-left, Y increases downward.
    """

    left: int
    top: int
    right: int
    bottom: int


def normalized_to_pixels(
    rect: NormalizedRect, page_width: int, page_height: int
) -> PixelCoords:
    """Convert normalized PDF coordinates to pixel coordinates for image cropping.

    Args:
        rect: Normalized coordinates with origin at bottom-left (PDF standard)
            - x: Left edge as fraction of page width (0-1)
            - y: Bottom edge as fraction of page height (0-1)
            - width: Width as fraction of page width (0-1)
            - height: Height as fraction of page height (0-1)
        page_width: Width of rendered page image in pixels
        page_height: Height of rendered page image in pixels

    Returns:
        Pixel coordinates for PIL crop with origin at top-left:
            - left: Left edge in pixels
            - top: Top edge in pixels
            - right: Right edge in pixels
            - bottom: Bottom edge in pixels

    Example:
        >>> rect = {"x": 0.2, "y": 0.3, "width": 0.4, "height": 0.2}
        >>> normalized_to_pixels(rect, 612, 792)
        {'left': 122, 'top': 396, 'right': 367, 'bottom': 554}
    """
    # Convert normalized to pixels for X axis (straightforward)
    left = int(rect["x"] * page_width)
    right = int((rect["x"] + rect["width"]) * page_width)

    # Invert Y-axis: PDF bottom-left → Image top-left
    # PDF y=0 is at bottom, image y=0 is at top
    # PDF rect.y is the BOTTOM edge of the selection
    # We need to convert to image coordinates where y=0 is at TOP

    # In PDF coords: y is the bottom of the rect, y+height is the top
    # In image coords: top = page_height - (y + height), bottom = page_height - y
    bottom = int((1.0 - rect["y"]) * page_height)
    top = int((1.0 - rect["y"] - rect["height"]) * page_height)

    return {
        "left": left,
        "top": top,
        "right": right,
        "bottom": bottom,
    }


def validate_normalized_rect(rect: NormalizedRect) -> tuple[bool, str | None]:
    """Validate that normalized rectangle coordinates are within valid range.

    Args:
        rect: Normalized coordinates to validate

    Returns:
        Tuple of (is_valid, error_message)
        - If valid: (True, None)
        - If invalid: (False, "error description")

    Validates:
        - All values are between 0 and 1
        - x + width <= 1
        - y + height <= 1
    """
    # Check all values are in valid range
    for key in ["x", "y", "width", "height"]:
        value = rect.get(key)
        if value is None:
            return False, f"Missing required field: {key}"
        if not isinstance(value, (int, float)):
            return False, f"Invalid type for {key}: expected number"
        if value < 0 or value > 1:
            return False, f"Invalid {key}: must be between 0 and 1"

    # Check bounds
    if rect["x"] + rect["width"] > 1:
        return False, "Invalid rect: x + width exceeds 1"
    if rect["y"] + rect["height"] > 1:
        return False, "Invalid rect: y + height exceeds 1"

    # Check positive dimensions
    if rect["width"] <= 0:
        return False, "Invalid rect: width must be positive"
    if rect["height"] <= 0:
        return False, "Invalid rect: height must be positive"

    return True, None
