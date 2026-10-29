"""Colour math for plot-style token checks (standard library only).

WCAG 2.x relative luminance and contrast ratio; CIELAB L* (D65), used for the PAL-1
lightness ceiling on light paper (L* <= 85); and OKLab lightness and chroma (Ottosson 2020),
used for the advisory PAL-1 band (light paper 0.43-0.77, dark paper 0.48-0.67, chroma >= 0.10).
"""

from __future__ import annotations


def hex_to_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))
    return r, g, b


def _linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else float(((c + 0.055) / 1.055) ** 2.4)


def luminance(h: str) -> float:
    r, g, b = (_linear(c) for c in hex_to_rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def cielab_lightness(h: str) -> float:
    """CIELAB L* (D65 white) from the WCAG relative luminance, which is CIE Y for sRGB."""
    y = luminance(h)
    return 116 * float(y ** (1 / 3)) - 16 if y > 216 / 24389 else 24389 / 27 * y


def oklab(h: str) -> tuple[float, float, float]:
    r, g, b = (_linear(c) for c in hex_to_rgb(h))
    L = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    M = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    S = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    L, M, S = (float(x ** (1 / 3)) for x in (L, M, S))
    return (
        0.2104542553 * L + 0.7936177850 * M - 0.0040720468 * S,
        1.9779984951 * L - 2.4285922050 * M + 0.4505937099 * S,
        0.0259040371 * L + 0.7827717662 * M - 0.8086757660 * S,
    )


def ok_lightness(h: str) -> float:
    return oklab(h)[0]


def ok_chroma(h: str) -> float:
    _, a, b = oklab(h)
    return float((a * a + b * b) ** 0.5)
