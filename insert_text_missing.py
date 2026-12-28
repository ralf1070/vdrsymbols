#!/usr/bin/env python3
"""Insert the symbol "text missing" at U+E01D into VDRSymbols fonts.

The symbol is a text page that is struck through. The fonts are changed
in place; a font that already has U+E01D stays unchanged.

Usage: insert_text_missing.py VDRSymbolsSans.ttf VDRSymbolsSans-Bold.ttf
"""

import argparse
import sys

from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

CODE_POINT = 0xE01D
GLYPH_NAME = 'uniE01D'
ADVANCE_WIDTH = 1700

FRAME_LEFT = 130
FRAME_BOTTOM = 0
FRAME_RIGHT = 1570
FRAME_TOP = 1150
FRAME_STROKE = 128

LINE_STROKE = 110
LINES = [
    # left, right, vertical center
    (340, 1360, 800),
    (340, 1150, 575),
    (340, 1360, 350),
]

BAR_START = (100, -110)
BAR_END = (1600, 1270)
BAR_WIDTH = 160
BAR_GAP = 80

MINIMUM_AREA = 2000


def rectangle(left, bottom, right, top):
    return [(left, bottom), (left, top), (right, top), (right, bottom)]


def dot(vector, point):
    return vector[0] * point[0] + vector[1] * point[1]


def clip(polygon, normal, offset):
    """Keep the part of a convex polygon where dot(normal, p) >= offset."""
    result = []
    for index, current in enumerate(polygon):
        previous = polygon[index - 1]
        is_current_inside = dot(normal, current) >= offset
        is_previous_inside = dot(normal, previous) >= offset
        if is_current_inside != is_previous_inside:
            delta = (current[0] - previous[0], current[1] - previous[1])
            ratio = (offset - dot(normal, previous)) / dot(normal, delta)
            result.append((
                    previous[0] + ratio * delta[0],
                    previous[1] + ratio * delta[1]))
        if is_current_inside:
            result.append(current)
    return result


def area(polygon):
    """Signed area, positive for counterclockwise polygons."""
    total = 0
    for index, current in enumerate(polygon):
        previous = polygon[index - 1]
        total += previous[0] * current[1] - current[0] * previous[1]
    return total / 2


def to_contour(polygon):
    """Round to font units, drop duplicates, turn clockwise."""
    points = []
    for x, y in polygon:
        point = (round(x), round(y))
        if not points or points[-1] != point:
            points.append(point)
    while len(points) > 1 and points[0] == points[-1]:
        points.pop()
    if len(points) < 3 or abs(area(points)) < MINIMUM_AREA:
        return None
    if area(points) > 0:
        points.reverse()
    return points


def shapes():
    """The frame and the text lines as non-overlapping convex polygons."""
    inner_bottom = FRAME_BOTTOM + FRAME_STROKE
    inner_top = FRAME_TOP - FRAME_STROKE
    result = [
        rectangle(FRAME_LEFT, FRAME_BOTTOM, FRAME_RIGHT, inner_bottom),
        rectangle(FRAME_LEFT, inner_top, FRAME_RIGHT, FRAME_TOP),
        rectangle(
                FRAME_LEFT, inner_bottom,
                FRAME_LEFT + FRAME_STROKE, inner_top),
        rectangle(
                FRAME_RIGHT - FRAME_STROKE, inner_bottom,
                FRAME_RIGHT, inner_top),
    ]
    for left, right, center in LINES:
        result.append(rectangle(
                left, center - LINE_STROKE / 2,
                right, center + LINE_STROKE / 2))
    return result


def contours():
    dx = BAR_END[0] - BAR_START[0]
    dy = BAR_END[1] - BAR_START[1]
    length = (dx * dx + dy * dy) ** 0.5
    normal = (-dy / length, dx / length)
    opposite = (-normal[0], -normal[1])
    center = dot(normal, BAR_START)
    half_width = BAR_WIDTH / 2
    clearance = half_width + BAR_GAP
    polygons = []
    for shape in shapes():
        polygons.append(clip(shape, normal, center + clearance))
        polygons.append(clip(shape, opposite, -center + clearance))
    shift = (normal[0] * half_width, normal[1] * half_width)
    polygons.append([
        (BAR_START[0] - shift[0], BAR_START[1] - shift[1]),
        (BAR_END[0] - shift[0], BAR_END[1] - shift[1]),
        (BAR_END[0] + shift[0], BAR_END[1] + shift[1]),
        (BAR_START[0] + shift[0], BAR_START[1] + shift[1]),
    ])
    result = []
    for polygon in polygons:
        contour = to_contour(polygon)
        if contour:
            result.append(contour)
    return result


def draw_glyph():
    pen = TTGlyphPen(None)
    for contour in contours():
        pen.moveTo(contour[0])
        for point in contour[1:]:
            pen.lineTo(point)
        pen.closePath()
    return pen.glyph()


def insert(path):
    font = TTFont(path, recalcTimestamp=False)
    if CODE_POINT in font.getBestCmap():
        print(f'{path}: U+{CODE_POINT:04X} exists, unchanged')
        return
    glyph = draw_glyph()
    glyph_table = font['glyf']
    glyph_order = list(font.getGlyphOrder()) + [GLYPH_NAME]
    font.setGlyphOrder(glyph_order)
    glyph_table.setGlyphOrder(glyph_order)
    glyph_table.glyphs[GLYPH_NAME] = glyph
    glyph.recalcBounds(glyph_table)
    font['hmtx'][GLYPH_NAME] = (ADVANCE_WIDTH, glyph.xMin)
    for table in font['cmap'].tables:
        if table.isUnicode() and table.format in (4, 12):
            table.cmap[CODE_POINT] = GLYPH_NAME
    font.save(path)
    print(f'{path}: U+{CODE_POINT:04X} inserted')


def main():
    parser = argparse.ArgumentParser(
            description='Insert the symbol "text missing" at U+E01D.')
    parser.add_argument('fonts', nargs='+', help='TrueType font files')
    arguments = parser.parse_args()
    for path in arguments.fonts:
        insert(path)
    return 0


if __name__ == '__main__':
    sys.exit(main())
