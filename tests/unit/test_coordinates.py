"""Unit tests for coordinate conversion utilities.

Tests FR-013: Convert normalized coordinates from PDF coordinate system
(origin bottom-left) to image coordinates (origin top-left).

Per Constitution Principle VI: "Balanced Testing Strategy" - unit tests
are mandatory for all utilities.
"""

import pytest

from src.utils.coordinates import (
    normalized_to_pixels,
    validate_normalized_rect,
    NormalizedRect,
)


class TestNormalizedToPixels:
    """Tests for normalized_to_pixels coordinate conversion function."""

    def test_basic_conversion(self) -> None:
        """Test basic coordinate conversion with standard values."""
        rect: NormalizedRect = {"x": 0.2, "y": 0.3, "width": 0.4, "height": 0.2}
        result = normalized_to_pixels(rect, page_width=1000, page_height=1000)

        assert result["left"] == 200  # 0.2 * 1000
        assert result["right"] == 600  # (0.2 + 0.4) * 1000
        # Y-axis inverted: PDF y=0.3 bottom edge, height=0.2
        # Image top = (1 - 0.3 - 0.2) * 1000 = 500 (±1 for rounding)
        # Image bottom = (1 - 0.3) * 1000 = 700
        assert abs(result["top"] - 500) <= 1
        assert result["bottom"] == 700

    def test_full_page_selection(self) -> None:
        """Test selecting the entire page."""
        rect: NormalizedRect = {"x": 0.0, "y": 0.0, "width": 1.0, "height": 1.0}
        result = normalized_to_pixels(rect, page_width=612, page_height=792)

        assert result["left"] == 0
        assert result["top"] == 0
        assert result["right"] == 612
        assert result["bottom"] == 792

    def test_bottom_left_corner(self) -> None:
        """Test selection at bottom-left corner (PDF origin)."""
        rect: NormalizedRect = {"x": 0.0, "y": 0.0, "width": 0.1, "height": 0.1}
        result = normalized_to_pixels(rect, page_width=1000, page_height=1000)

        assert result["left"] == 0
        assert result["right"] == 100
        # PDF bottom-left maps to image bottom-left
        assert result["top"] == 900  # (1 - 0 - 0.1) * 1000
        assert result["bottom"] == 1000  # (1 - 0) * 1000

    def test_top_right_corner(self) -> None:
        """Test selection at top-right corner (PDF coordinates)."""
        rect: NormalizedRect = {"x": 0.9, "y": 0.9, "width": 0.1, "height": 0.1}
        result = normalized_to_pixels(rect, page_width=1000, page_height=1000)

        assert result["left"] == 900
        assert result["right"] == 1000
        # PDF top-right maps to image top-right (±1 for rounding)
        assert result["top"] == 0  # (1 - 0.9 - 0.1) * 1000
        assert abs(result["bottom"] - 100) <= 1  # (1 - 0.9) * 1000

    def test_center_selection(self) -> None:
        """Test selection centered on page."""
        rect: NormalizedRect = {"x": 0.25, "y": 0.25, "width": 0.5, "height": 0.5}
        result = normalized_to_pixels(rect, page_width=800, page_height=1000)

        assert result["left"] == 200  # 0.25 * 800
        assert result["right"] == 600  # 0.75 * 800
        assert result["top"] == 250  # (1 - 0.75) * 1000
        assert result["bottom"] == 750  # (1 - 0.25) * 1000

    def test_us_letter_at_300_dpi(self) -> None:
        """Test with US Letter page dimensions at 300 DPI (8.5x11 inches)."""
        # US Letter: 8.5" x 11" = 2550 x 3300 pixels at 300 DPI
        rect: NormalizedRect = {"x": 0.1, "y": 0.1, "width": 0.8, "height": 0.8}
        result = normalized_to_pixels(rect, page_width=2550, page_height=3300)

        assert result["left"] == 255  # 0.1 * 2550
        assert result["right"] == 2295  # 0.9 * 2550
        assert abs(result["top"] - 330) <= 1  # (1 - 0.9) * 3300 (±1 for rounding)
        assert result["bottom"] == 2970  # (1 - 0.1) * 3300

    def test_small_selection(self) -> None:
        """Test very small selection region."""
        rect: NormalizedRect = {"x": 0.5, "y": 0.5, "width": 0.01, "height": 0.01}
        result = normalized_to_pixels(rect, page_width=1000, page_height=1000)

        assert result["left"] == 500
        assert result["right"] == 510
        assert result["top"] == 490  # (1 - 0.51) * 1000
        assert result["bottom"] == 500  # (1 - 0.5) * 1000

    def test_integer_rounding(self) -> None:
        """Test that results are properly rounded to integers."""
        rect: NormalizedRect = {"x": 0.333, "y": 0.667, "width": 0.111, "height": 0.222}
        result = normalized_to_pixels(rect, page_width=100, page_height=100)

        # All values should be integers
        assert isinstance(result["left"], int)
        assert isinstance(result["top"], int)
        assert isinstance(result["right"], int)
        assert isinstance(result["bottom"], int)


class TestValidateNormalizedRect:
    """Tests for validate_normalized_rect validation function."""

    def test_valid_rect(self) -> None:
        """Test validation passes for valid rectangle."""
        rect: NormalizedRect = {"x": 0.2, "y": 0.3, "width": 0.4, "height": 0.2}
        is_valid, error = validate_normalized_rect(rect)

        assert is_valid is True
        assert error is None

    def test_full_page_valid(self) -> None:
        """Test full page selection is valid."""
        rect: NormalizedRect = {"x": 0.0, "y": 0.0, "width": 1.0, "height": 1.0}
        is_valid, error = validate_normalized_rect(rect)

        assert is_valid is True
        assert error is None

    def test_missing_x(self) -> None:
        """Test validation fails when x is missing."""
        rect = {"y": 0.3, "width": 0.4, "height": 0.2}  # type: ignore
        is_valid, error = validate_normalized_rect(rect)

        assert is_valid is False
        assert error is not None
        assert "x" in error.lower()

    def test_missing_y(self) -> None:
        """Test validation fails when y is missing."""
        rect = {"x": 0.2, "width": 0.4, "height": 0.2}  # type: ignore
        is_valid, error = validate_normalized_rect(rect)

        assert is_valid is False
        assert error is not None
        assert "y" in error.lower()

    def test_missing_width(self) -> None:
        """Test validation fails when width is missing."""
        rect = {"x": 0.2, "y": 0.3, "height": 0.2}  # type: ignore
        is_valid, error = validate_normalized_rect(rect)

        assert is_valid is False
        assert error is not None
        assert "width" in error.lower()

    def test_missing_height(self) -> None:
        """Test validation fails when height is missing."""
        rect = {"x": 0.2, "y": 0.3, "width": 0.4}  # type: ignore
        is_valid, error = validate_normalized_rect(rect)

        assert is_valid is False
        assert error is not None
        assert "height" in error.lower()

    def test_negative_x(self) -> None:
        """Test validation fails for negative x."""
        rect: NormalizedRect = {"x": -0.1, "y": 0.3, "width": 0.4, "height": 0.2}
        is_valid, error = validate_normalized_rect(rect)

        assert is_valid is False
        assert error is not None
        assert "x" in error.lower()

    def test_x_greater_than_1(self) -> None:
        """Test validation fails for x > 1."""
        rect: NormalizedRect = {"x": 1.1, "y": 0.3, "width": 0.4, "height": 0.2}
        is_valid, error = validate_normalized_rect(rect)

        assert is_valid is False
        assert error is not None

    def test_negative_y(self) -> None:
        """Test validation fails for negative y."""
        rect: NormalizedRect = {"x": 0.2, "y": -0.5, "width": 0.4, "height": 0.2}
        is_valid, error = validate_normalized_rect(rect)

        assert is_valid is False
        assert error is not None

    def test_y_greater_than_1(self) -> None:
        """Test validation fails for y > 1."""
        rect: NormalizedRect = {"x": 0.2, "y": 1.5, "width": 0.4, "height": 0.2}
        is_valid, error = validate_normalized_rect(rect)

        assert is_valid is False
        assert error is not None

    def test_x_plus_width_exceeds_1(self) -> None:
        """Test validation fails when x + width > 1."""
        rect: NormalizedRect = {"x": 0.7, "y": 0.3, "width": 0.5, "height": 0.2}
        is_valid, error = validate_normalized_rect(rect)

        assert is_valid is False
        assert error is not None
        assert "x + width" in error.lower()

    def test_y_plus_height_exceeds_1(self) -> None:
        """Test validation fails when y + height > 1."""
        rect: NormalizedRect = {"x": 0.2, "y": 0.9, "width": 0.4, "height": 0.2}
        is_valid, error = validate_normalized_rect(rect)

        assert is_valid is False
        assert error is not None
        assert "y + height" in error.lower()

    def test_zero_width(self) -> None:
        """Test validation fails for zero width."""
        rect: NormalizedRect = {"x": 0.2, "y": 0.3, "width": 0.0, "height": 0.2}
        is_valid, error = validate_normalized_rect(rect)

        assert is_valid is False
        assert error is not None
        assert "width" in error.lower()

    def test_zero_height(self) -> None:
        """Test validation fails for zero height."""
        rect: NormalizedRect = {"x": 0.2, "y": 0.3, "width": 0.4, "height": 0.0}
        is_valid, error = validate_normalized_rect(rect)

        assert is_valid is False
        assert error is not None
        assert "height" in error.lower()

    def test_negative_width(self) -> None:
        """Test validation fails for negative width."""
        rect: NormalizedRect = {"x": 0.2, "y": 0.3, "width": -0.1, "height": 0.2}
        is_valid, error = validate_normalized_rect(rect)

        assert is_valid is False
        assert error is not None

    def test_negative_height(self) -> None:
        """Test validation fails for negative height."""
        rect: NormalizedRect = {"x": 0.2, "y": 0.3, "width": 0.4, "height": -0.1}
        is_valid, error = validate_normalized_rect(rect)

        assert is_valid is False
        assert error is not None

    def test_invalid_type_string(self) -> None:
        """Test validation fails for string values."""
        rect = {"x": "0.2", "y": 0.3, "width": 0.4, "height": 0.2}  # type: ignore
        is_valid, error = validate_normalized_rect(rect)

        assert is_valid is False
        assert error is not None
        assert "type" in error.lower()

    def test_edge_case_exact_bounds(self) -> None:
        """Test edge case where x + width = 1 exactly."""
        rect: NormalizedRect = {"x": 0.5, "y": 0.5, "width": 0.5, "height": 0.5}
        is_valid, error = validate_normalized_rect(rect)

        assert is_valid is True
        assert error is None
