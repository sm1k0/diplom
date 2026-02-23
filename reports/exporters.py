from __future__ import annotations

import csv
import io
import os
import tempfile
from dataclasses import dataclass
from typing import Optional, Tuple

from django.utils import timezone

try:
    from docx import Document  # type: ignore
    from docx.shared import Inches, Pt  # type: ignore
    from docx.enum.text import WD_ALIGN_PARAGRAPH  # type: ignore
except Exception:  # pragma: no cover
    Document = None

try:
    import openpyxl  # type: ignore
    from openpyxl.styles import Font, Alignment  # type: ignore
    from openpyxl.chart import BarChart, LineChart, Reference  # type: ignore
except Exception:  # pragma: no cover
    openpyxl = None
    BarChart = None
    LineChart = None
    Reference = None

try:
    os.environ.setdefault('MPLCONFIGDIR', tempfile.gettempdir())
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt  # type: ignore
except Exception:  # pragma: no cover
    plt = None


# Summary: Класс `ExportPayload` описывает сущность и связанную с ней логику.
@dataclass
class ExportPayload:
    summary: dict
    tasks: list[dict]
    meta: dict
    charts: Optional[dict] = None


# Summary: Служебная функция `_chart_png_bar` выполняет внутренний шаг обработки данных.
def _chart_png_bar(title: str, labels: list[str], values: list[float]) -> Optional[bytes]:
    if plt is None:
        return None
    labels = [str(x) for x in (labels or [])][:18]
    values = [float(x or 0) for x in (values or [])][:18]
    if not labels:
        return None

    fig, ax = plt.subplots(figsize=(8.2, 3.6), dpi=140)
    bars = ax.bar(range(len(labels)), values, color='#5a72ff', alpha=0.85)
    ax.set_title(title, fontsize=11)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=30, ha='right', fontsize=8)
    ax.grid(axis='y', alpha=0.25)

    # add values above bars
    for bar in bars:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, h, f'{h:.0f}', ha='center', va='bottom', fontsize=7)

    fig.tight_layout()
    out = io.BytesIO()
    fig.savefig(out, format='png')
    plt.close(fig)
    return out.getvalue()


# Summary: Служебная функция `_chart_png_line` выполняет внутренний шаг обработки данных.
def _chart_png_line(title: str, series: list[tuple[str, list[dict]]]) -> Optional[bytes]:
    if plt is None:
        return None
    days = sorted({
        str(p.get('day'))
        for _, points in (series or [])
        for p in (points or [])
        if p.get('day')
    })
    if not days:
        return None
    # keep image readable
    if len(days) > 60:
        days = days[-60:]

    fig, ax = plt.subplots(figsize=(8.2, 3.6), dpi=140)
    palette = ['#00c7ff', '#5a72ff', '#2ddc97', '#ffb020', '#ff6b6b']

    for idx, (name, points) in enumerate(series or []):
        mapped = {str(p.get('day')): float(p.get('count') or 0) for p in (points or [])}
        y = [mapped.get(d, 0.0) for d in days]
        ax.plot(range(len(days)), y, label=name, linewidth=1.7, color=palette[idx % len(palette)])

    ax.set_title(title, fontsize=11)
    ax.grid(alpha=0.25)
    step = max(1, len(days) // 8)
    ticks = list(range(0, len(days), step))
    if ticks[-1] != len(days) - 1:
        ticks.append(len(days) - 1)
    ax.set_xticks(ticks)
    ax.set_xticklabels([days[i][5:] if len(days[i]) >= 10 else days[i] for i in ticks], fontsize=8)
    ax.legend(fontsize=8)

    fig.tight_layout()
    out = io.BytesIO()
    fig.savefig(out, format='png')
    plt.close(fig)
    return out.getvalue()


# Summary: Служебная функция `_build_chart_images` выполняет внутренний шаг обработки данных.
def _build_chart_images(charts: Optional[dict]) -> list[tuple[str, bytes]]:
    charts = charts or {}
    images: list[tuple[str, bytes]] = []

    by_status = charts.get('tasks_by_status') or []
    if by_status:
        png = _chart_png_bar(
            'Задачи по статусам',
            [str(x.get('label') or '—') for x in by_status],
            [float(x.get('value') or 0) for x in by_status],
        )
        if png:
            images.append(('Задачи по статусам', png))

    by_priority = charts.get('tasks_by_priority') or []
    if by_priority:
        png = _chart_png_bar(
            'Задачи по приоритетам',
            [str(x.get('label') or '—') for x in by_priority],
            [float(x.get('value') or 0) for x in by_priority],
        )
        if png:
            images.append(('Задачи по приоритетам', png))

    flow_png = _chart_png_line(
        'Поток задач',
        [
            ('Создано', charts.get('created_daily') or []),
            ('Завершено', charts.get('completed_daily') or []),
            ('Просрочено', charts.get('overdue_daily') or []),
        ],
    )
    if flow_png:
        images.append(('Поток задач', flow_png))

    msg_png = _chart_png_line('Активность сообщений', [('Сообщения', charts.get('messages_daily') or [])])
    if msg_png:
        images.append(('Активность сообщений', msg_png))

    return images


# Summary: Служебная функция `_append_charts_csv` выполняет внутренний шаг обработки данных.
def _append_charts_csv(w, charts: Optional[dict]) -> None:
    if not charts:
        return
    w.writerow([])
    w.writerow(['Charts data'])
    if charts.get('tasks_by_status'):
        w.writerow([])
        w.writerow(['tasks_by_status'])
        w.writerow(['label', 'value'])
        for x in charts.get('tasks_by_status') or []:
            w.writerow([x.get('label'), x.get('value')])
    if charts.get('tasks_by_priority'):
        w.writerow([])
        w.writerow(['tasks_by_priority'])
        w.writerow(['label', 'value'])
        for x in charts.get('tasks_by_priority') or []:
            w.writerow([x.get('label'), x.get('value')])
    for key in ['created_daily', 'completed_daily', 'overdue_daily', 'messages_daily']:
        if charts.get(key):
            w.writerow([])
            w.writerow([key])
            w.writerow(['day', 'count'])
            for p in charts.get(key) or []:
                w.writerow([p.get('day'), p.get('count')])


# Summary: Служебная функция `_tasks_to_csv` выполняет внутренний шаг обработки данных.
def _tasks_to_csv(payload: ExportPayload) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(['Tusk Manager report'])
    w.writerow([f"Generated: {timezone.now().isoformat()}"])
    w.writerow([])
    for k, v in payload.summary.items():
        w.writerow([k, v])
    w.writerow([])
    w.writerow(['id', 'project', 'title', 'status', 'priority', 'assignee', 'due_at', 'created_at', 'completed_at'])
    for t in payload.tasks:
        w.writerow([
            t.get('id'),
            t.get('project_key') or '',
            t.get('title') or '',
            t.get('status') or '',
            t.get('priority'),
            t.get('assignee') or '',
            t.get('due_at') or '',
            t.get('created_at') or '',
            t.get('completed_at') or '',
        ])
    _append_charts_csv(w, payload.charts)
    return buf.getvalue().encode('utf-8')


# Summary: Служебная функция `_write_charts_sheet` выполняет внутренний шаг обработки данных.
def _write_charts_sheet(wb, payload: ExportPayload) -> None:
    charts = payload.charts or {}
    if not charts:
        return
    ws = wb.create_sheet('Charts')
    ws['A1'] = 'Charts data'
    ws['A1'].font = Font(bold=True, size=14)

    r = 3
    tables: dict[str, dict] = {}

    # Summary: Функция `write_table` реализует сценарий: write table.
    def write_table(table_key: str, title: str, headers: list[str], rows: list[list]):
        nonlocal r
        title_row = r
        ws.cell(row=r, column=1, value=title).font = Font(bold=True)
        r += 1

        header_row = r
        for ci, h in enumerate(headers, start=1):
            cell = ws.cell(row=r, column=ci, value=h)
            cell.font = Font(bold=True)
            cell.alignment = Alignment(horizontal='center')
        r += 1

        data_start_row = r
        for row in rows:
            for ci, v in enumerate(row, start=1):
                ws.cell(row=r, column=ci, value=v)
            r += 1
        data_end_row = r - 1
        r += 2

        if data_end_row >= data_start_row:
            tables[table_key] = {
                'title_row': title_row,
                'header_row': header_row,
                'data_start_row': data_start_row,
                'data_end_row': data_end_row,
            }

    by_status = charts.get('tasks_by_status') or []
    if by_status:
        write_table(
            'tasks_by_status',
            'tasks_by_status',
            ['label', 'value'],
            [[x.get('label'), x.get('value')] for x in by_status],
        )

    by_priority = charts.get('tasks_by_priority') or []
    if by_priority:
        write_table(
            'tasks_by_priority',
            'tasks_by_priority',
            ['label', 'value'],
            [[x.get('label'), x.get('value')] for x in by_priority],
        )

    for key in ['created_daily', 'completed_daily', 'overdue_daily', 'messages_daily']:
        rows = charts.get(key) or []
        if rows:
            write_table(
                key,
                key,
                ['day', 'count'],
                [[p.get('day'), p.get('count')] for p in rows],
            )

    if BarChart is not None and LineChart is not None and Reference is not None:
        chart_row = 3

        # Summary: Функция `add_bar_chart` реализует сценарий: add bar chart.
        def add_bar_chart(table_key: str, title: str):
            nonlocal chart_row
            meta = tables.get(table_key)
            if not meta:
                return
            chart = BarChart()
            chart.title = title
            chart.style = 10
            chart.width = 12
            chart.height = 5
            chart.y_axis.title = 'Количество'
            chart.x_axis.title = 'Категория'
            data = Reference(
                ws,
                min_col=2,
                min_row=meta['header_row'],
                max_row=meta['data_end_row'],
            )
            cats = Reference(
                ws,
                min_col=1,
                min_row=meta['data_start_row'],
                max_row=meta['data_end_row'],
            )
            chart.add_data(data, titles_from_data=True)
            chart.set_categories(cats)
            ws.add_chart(chart, f'E{chart_row}')
            chart_row += 16

        # Summary: Функция `add_line_chart` реализует сценарий: add line chart.
        def add_line_chart(table_key: str, title: str):
            nonlocal chart_row
            meta = tables.get(table_key)
            if not meta:
                return
            chart = LineChart()
            chart.title = title
            chart.style = 13
            chart.width = 12
            chart.height = 5
            chart.y_axis.title = 'Количество'
            chart.x_axis.title = 'Дата'
            data = Reference(
                ws,
                min_col=2,
                min_row=meta['header_row'],
                max_row=meta['data_end_row'],
            )
            cats = Reference(
                ws,
                min_col=1,
                min_row=meta['data_start_row'],
                max_row=meta['data_end_row'],
            )
            chart.add_data(data, titles_from_data=True)
            chart.set_categories(cats)
            ws.add_chart(chart, f'E{chart_row}')
            chart_row += 16

        add_bar_chart('tasks_by_status', 'Задачи по статусам')
        add_bar_chart('tasks_by_priority', 'Задачи по приоритетам')
        add_line_chart('created_daily', 'Создано по дням')
        add_line_chart('completed_daily', 'Завершено по дням')
        add_line_chart('overdue_daily', 'Просрочено по дням')
        add_line_chart('messages_daily', 'Сообщения по дням')

    # autosize columns
    for col in ws.columns:
        max_len = 0
        col_letter = col[0].column_letter
        for cell in col:
            try:
                max_len = max(max_len, len(str(cell.value or '')))
            except Exception:
                pass
        ws.column_dimensions[col_letter].width = min(60, max(10, max_len + 2))

# Summary: Служебная функция `_tasks_to_xlsx` выполняет внутренний шаг обработки данных.
def _tasks_to_xlsx(payload: ExportPayload) -> bytes:
    if openpyxl is None:
        raise RuntimeError('openpyxl not installed')

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Summary'

    ws['A1'] = 'Tusk Manager — Report'
    ws['A1'].font = Font(bold=True, size=14)
    ws['A2'] = f"Generated: {timezone.now().strftime('%Y-%m-%d %H:%M')}"

    r = 4
    ws['A' + str(r)] = 'Metric'
    ws['B' + str(r)] = 'Value'
    ws['A' + str(r)].font = Font(bold=True)
    ws['B' + str(r)].font = Font(bold=True)
    r += 1
    for k, v in payload.summary.items():
        ws['A' + str(r)] = k
        ws['B' + str(r)] = v
        r += 1

    wt = wb.create_sheet('Tasks')
    cols = ['id', 'project', 'title', 'status', 'priority', 'assignee', 'due_at', 'created_at', 'completed_at']
    for ci, c in enumerate(cols, start=1):
        cell = wt.cell(row=1, column=ci, value=c)
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center')

    for ri, t in enumerate(payload.tasks, start=2):
        row = [
            t.get('id'),
            t.get('project_key') or '',
            t.get('title') or '',
            t.get('status') or '',
            t.get('priority'),
            t.get('assignee') or '',
            t.get('due_at') or '',
            t.get('created_at') or '',
            t.get('completed_at') or '',
        ]
        for ci, v in enumerate(row, start=1):
            wt.cell(row=ri, column=ci, value=v)

    # charts sheet (optional)
    _write_charts_sheet(wb, payload)

    # autosize
    for wsx in [ws, wt] + ([wb['Charts']] if 'Charts' in wb.sheetnames else []):
        for col in wsx.columns:
            max_len = 0
            col_letter = col[0].column_letter
            for cell in col:
                try:
                    max_len = max(max_len, len(str(cell.value or '')))
                except Exception:
                    pass
            wsx.column_dimensions[col_letter].width = min(60, max(10, max_len + 2))

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


# Summary: Служебная функция `_tasks_to_docx` выполняет внутренний шаг обработки данных.
def _tasks_to_docx(payload: ExportPayload) -> bytes:
    if Document is None:
        raise RuntimeError('python-docx not installed')

    doc = Document()

    # base style
    style = doc.styles['Normal']
    style.font.name = 'Times New Roman'
    style.font.size = Pt(14)

    title = doc.add_paragraph('ОТЧЁТ')
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.runs[0].bold = True

    subtitle = doc.add_paragraph('по аналитике задач в системе Tusk Manager')
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER

    doc.add_paragraph('')

    doc.add_paragraph(f"Дата формирования: {timezone.now().strftime('%d.%m.%Y %H:%M')}")
    doc.add_paragraph('')

    doc.add_heading('1. Сводные показатели', level=1)
    for k, v in payload.summary.items():
        doc.add_paragraph(f"{k}: {v}")

    doc.add_paragraph('')
    doc.add_heading('2. Перечень задач', level=1)

    # optional charts data
    if payload.charts:
        doc.add_paragraph('')
        doc.add_heading('3. Графики и данные', level=1)
        chart_images = _build_chart_images(payload.charts)
        if chart_images:
            for title_text, image_bytes in chart_images:
                p_img = doc.add_paragraph(title_text)
                if p_img.runs:
                    p_img.runs[0].bold = True
                doc.add_picture(io.BytesIO(image_bytes), width=Inches(6.2))
                doc.add_paragraph('')

        doc.add_heading('4. Табличные данные графиков', level=2)
        charts = payload.charts or {}
        for key in ['tasks_by_status', 'tasks_by_priority', 'created_daily', 'completed_daily', 'overdue_daily', 'messages_daily']:
            if not charts.get(key):
                continue
            p = doc.add_paragraph(f"{key}:")
            if p.runs:
                p.runs[0].bold = True
            if key.startswith('tasks_by_'):
                for x in charts.get(key) or []:
                    doc.add_paragraph(f"- {x.get('label')}: {x.get('value')}")
            else:
                for pt in (charts.get(key) or [])[:31]:
                    doc.add_paragraph(f"- {pt.get('day')}: {pt.get('count')}")

    table = doc.add_table(rows=1, cols=6)
    hdr = table.rows[0].cells
    hdr[0].text = 'ID'
    hdr[1].text = 'Проект'
    hdr[2].text = 'Задача'
    hdr[3].text = 'Статус'
    hdr[4].text = 'Приоритет'
    hdr[5].text = 'Дедлайн'

    for t in payload.tasks[:500]:
        row = table.add_row().cells
        row[0].text = str(t.get('id', ''))
        row[1].text = str(t.get('project_key') or '')
        row[2].text = str(t.get('title') or '')
        row[3].text = str(t.get('status') or '')
        row[4].text = str(t.get('priority') or '')
        row[5].text = str(t.get('due_at') or '')

    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


# Summary: Функция `normalize_export_format` реализует сценарий: normalize export format.
def normalize_export_format(fmt: str) -> str:
    """Normalize format aliases.

    Supports:
      - dock/doc/word/msword -> docx
      - excel/xls -> xlsx
    """
    x = (fmt or 'docx').lower().strip().lstrip('.')
    aliases = {
        'dock': 'docx',
        'doc': 'docx',
        'word': 'docx',
        'msword': 'docx',
        'excel': 'xlsx',
        'xls': 'xlsx',
    }
    return aliases.get(x, x)


# Summary: Функция `export_report` реализует сценарий: export report.
def export_report(payload: ExportPayload, fmt: str) -> Tuple[bytes, str, str]:
    fmt = normalize_export_format(fmt)
    if fmt == 'csv':
        content = _tasks_to_csv(payload)
        return content, 'text/csv; charset=utf-8', 'report.csv'
    if fmt == 'xlsx':
        try:
            content = _tasks_to_xlsx(payload)
            return content, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'report.xlsx'
        except Exception:
            # Graceful degradation: keep export available even without openpyxl.
            content = _tasks_to_csv(payload)
            return content, 'text/csv; charset=utf-8', 'report_fallback.csv'
    # default docx
    try:
        content = _tasks_to_docx(payload)
        return content, 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', 'report.docx'
    except Exception:
        # Graceful degradation: keep export available even without python-docx.
        content = _tasks_to_csv(payload)
        return content, 'text/csv; charset=utf-8', 'report_fallback.csv'
