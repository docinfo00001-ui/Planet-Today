"""Regression tests for Pillow CVE-2026-137940.

The upstream fixed commit is pinned in requirements.txt until a fixed PyPI
release is available. The exact INT32_MIN / -1 inputs reproduce the upstream
advisory's crash on vulnerable builds.
"""
from __future__ import annotations

from PIL import Image, ImageMath, __version__


def _int32_image(value: int) -> Image.Image:
    image = Image.new("I", (1, 1))
    image.putpixel((0, 0), value)
    return image


def test_pillow_runtime_uses_upstream_fixed_source_version() -> None:
    # Upstream fix commit identifies itself as 13.1.0.dev0; this is newer than
    # the advisory's affected range (<=13.0.0) and is source-pinned by SHA.
    assert __version__ == "13.1.0.dev0"


def test_imagemath_integer_division_handles_int32_min_divided_by_minus_one() -> None:
    minimum = _int32_image(-(2**31))
    minus_one = _int32_image(-1)

    result = ImageMath.lambda_eval(
        lambda args: args["minimum"] / args["minus_one"],
        minimum=minimum,
        minus_one=minus_one,
    )

    assert result.getpixel((0, 0)) == -(2**31)


def test_imagemath_integer_modulo_handles_int32_min_modulo_minus_one() -> None:
    minimum = _int32_image(-(2**31))
    minus_one = _int32_image(-1)

    result = ImageMath.lambda_eval(
        lambda args: args["minimum"] % args["minus_one"],
        minimum=minimum,
        minus_one=minus_one,
    )

    assert result.getpixel((0, 0)) == 0
