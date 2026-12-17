"""PPTXの図形を再帰走査し、文字列と色を読み取る補助関数"""

from pptx.enum.dml import MSO_COLOR_TYPE
from pptx.enum.shapes import MSO_SHAPE_TYPE

# group shapeも再帰展開し、見た目上の包含関係でtextを取りこぼさない


def _iter_shapes(shapes):
    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from _iter_shapes(shape.shapes)
        else:
            yield shape


def _iter_shape_paragraphs(shape):
    if getattr(shape, "has_text_frame", False):
        for number, paragraph in enumerate(shape.text_frame.paragraphs, start=1):
            yield number, paragraph
    if getattr(shape, "has_table", False):
        for row_number, row in enumerate(shape.table.rows, start=1):
            for cell_number, cell in enumerate(row.cells, start=1):
                for paragraph_number, paragraph in enumerate(
                    cell.text_frame.paragraphs,
                    start=1,
                ):
                    synthetic = (
                        row_number * 10_000 + cell_number * 100 + paragraph_number
                    )
                    yield synthetic, paragraph


def _iter_shape_runs(shape):
    for paragraph_number, paragraph in _iter_shape_paragraphs(shape):
        for run_number, run in enumerate(paragraph.runs, start=1):
            yield paragraph_number, run_number, run


def _shape_fill_rgb(shape) -> str | None:
    try:
        if shape.fill.type is None:
            return None
        color = shape.fill.fore_color
        return str(color.rgb) if color.type == MSO_COLOR_TYPE.RGB else None
    except (AttributeError, TypeError, ValueError):
        return None


def _run_font_rgb(run) -> str | None:
    try:
        color = run.font.color
        return str(color.rgb) if color.type == MSO_COLOR_TYPE.RGB else None
    except (AttributeError, TypeError, ValueError):
        return None
