"""The charts of the Excel reports: native ones that read the tables of the workbook."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from openpyxl.chart import BarChart, Reference
from openpyxl.chart.axis import ChartLines
from openpyxl.chart.data_source import (
    AxDataSource,
    NumData,
    NumDataSource,
    NumRef,
    NumVal,
    StrData,
    StrRef,
    StrVal,
)
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.series import Series, SeriesLabel
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.chart.text import RichText, Text
from openpyxl.chart.title import Title
from openpyxl.drawing.line import LineProperties
from openpyxl.drawing.text import CharacterProperties, Paragraph, ParagraphProperties, RegularTextRun
from openpyxl.worksheet.worksheet import Worksheet

from app.services.exports import look

DAY_ZERO = date(1899, 12, 30)  # Excel stores a day as a number, counted from here
MAX_DAY_LABELS = 12  # more dates than that do not fit under the bars


def daily_chart(title: str, table: Worksheet, rows: Sequence[int], colors: dict[str, str]) -> BarChart:
    """Bars for every day; `colors` names the columns, a later one stands in front of the others."""
    chart = _bar_chart(title, table, rows, colors)
    chart.x_axis.number_format = "dd.mm"
    chart.x_axis.tickLblSkip = len(rows) // MAX_DAY_LABELS + 1  # every second or third day of a month
    chart.overlap, chart.gapWidth = 100, 60
    chart.legend.position = "t"
    return chart


def ranking_chart(title: str, table: Worksheet, rows: Sequence[int], column: str) -> BarChart:
    """Lying bars with their numbers, in the order of the table: names of courses and stages are long."""
    chart = _bar_chart(title, table, rows, {column: look.ACCENT})
    chart.type, chart.gapWidth, chart.legend = "bar", 40, None
    chart.x_axis.scaling.orientation = "maxMin"  # the first row on top
    chart.x_axis.tickLblSkip = 1  # every name is shown, also when one of them takes two lines
    chart.y_axis.delete, chart.y_axis.majorGridlines = True, None
    longest = max(int(point.v) for point in chart.series[0].val.numRef.numCache.pt)
    chart.y_axis.scaling.max = max(longest, 1) * 1.15  # room for the number at the end of the longest bar
    chart.series[0].dLbls = DataLabelList(
        showVal=True, showSerName=False, showCatName=False, showLegendKey=False, showPercent=False
    )
    return chart


def _bar_chart(title: str, table: Worksheet, rows: Sequence[int], colors: dict[str, str]) -> BarChart:
    chart = BarChart()
    chart.title, chart.roundedCorners = _title(title), False
    chart.x_axis.delete = chart.y_axis.delete = False  # Excel hides axes that say nothing about it
    chart.y_axis.majorGridlines = ChartLines(GraphicalProperties(ln=LineProperties(solidFill=look.RULE)))
    names = _names(table, rows)
    for column, color in colors.items():
        number = len(chart.series)
        bars = GraphicalProperties(solidFill=color, ln=LineProperties(noFill=True))
        values = _numbers(table, rows, column)
        series = Series(number, number, SeriesLabel(v=column), bars, cat=names, val=values)
        chart.series.append(series)
    return chart


def _numbers(table: Worksheet, rows: Sequence[int], column: str) -> NumDataSource:
    """The column under a title. Its numbers also stand in the chart: some viewers do not read the table."""
    titles = table[rows[0] - 1]
    position = next(cell.column for cell in titles if cell.value == column)
    values = [table.cell(row, position).value for row in rows]
    # A dash, for what is not known, leaves a gap.
    points = [NumVal(idx=i, v=value) for i, value in enumerate(values) if isinstance(value, int)]
    numbers = NumData(formatCode="General", ptCount=len(values), pt=points)
    return NumDataSource(NumRef(f=_range(table, rows, position), numCache=numbers))


def _names(table: Worksheet, rows: Sequence[int]) -> AxDataSource:
    """The first column of the table: days or names."""
    values, where = [table.cell(row, 1).value for row in rows], _range(table, rows, 1)
    if isinstance(values[0], date):
        days = [
            NumVal(idx=i, v=(day - DAY_ZERO).days) for i, day in enumerate(values) if isinstance(day, date)
        ]
        return AxDataSource(
            numRef=NumRef(f=where, numCache=NumData(formatCode="dd.mm", ptCount=len(days), pt=days))
        )
    names = [StrVal(idx=i, v=str(name)) for i, name in enumerate(values)]
    return AxDataSource(strRef=StrRef(f=where, strCache=StrData(ptCount=len(names), pt=names)))


def _range(table: Worksheet, rows: Sequence[int], column: int) -> str:
    return str(Reference(table, min_col=column, min_row=rows[0], max_row=rows[-1]))


def _title(text: str) -> Title:
    font = CharacterProperties(sz=1200, b=True, solidFill=look.INK)
    paragraph = Paragraph(pPr=ParagraphProperties(defRPr=font), r=[RegularTextRun(rPr=font, t=text)])
    return Title(tx=Text(rich=RichText(p=[paragraph])), overlay=False)
