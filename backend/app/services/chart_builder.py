import math
import re
from typing import List


NUMBER_PATTERN = re.compile(
    r"(?<![\w.])[-+]?(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+)"
    r"(?:[eE][-+]?\d+)?%?"
)
QUERY_STOP_WORDS = {
    "about", "chart", "create", "draw", "figure", "generate", "graph",
    "image", "make", "paper", "please", "show", "visual", "plot",
}


def _query_terms(query: str) -> set[str]:
    terms = set()
    for term in re.findall(r"[a-z0-9]+", query.lower()):
        if len(term) <= 2 or term in QUERY_STOP_WORDS:
            continue
        if term.endswith("ies") and len(term) > 4:
            term = term[:-3] + "y"
        elif term.endswith("s") and len(term) > 3:
            term = term[:-1]
        terms.add(term)
    return terms


def _number(cell: object) -> float | None:
    match = NUMBER_PATTERN.search(str(cell).replace(",", ""))
    if not match:
        return None
    try:
        value = float(match.group().rstrip("%"))
        return value if math.isfinite(value) else None
    except ValueError:
        return None


def build_chart(tables: List[dict], query: str = "") -> dict | None:
    if re.search(
        r"\b(?:histogram|scatter(?:\s|-)?plot|box(?:\s|-)?plot|pie chart|"
        r"heat(?:\s|-)?map|forest plot|volcano plot|roc curve|confusion matrix)\b",
        query,
        re.I,
    ):
        return None
    query_terms = _query_terms(query)
    chart_type = (
        "line"
        if re.search(r"\bline\s+(?:graph|chart|plot)\b", query, re.I)
        else "bar"
    )
    candidates = []
    for table_index, table in enumerate(tables):
        if not isinstance(table, dict):
            continue
        if not isinstance(table.get("page"), int) or table["page"] < 1:
            continue
        rows = table.get("rows", [])
        if not isinstance(rows, (list, tuple)):
            continue
        if (
            len(rows) < 3
            or not isinstance(rows[0], (list, tuple))
            or not rows[0]
        ):
            continue

        column_candidates = []
        valid_rows = [
            row for row in rows if isinstance(row, (list, tuple))
        ]
        if len(valid_rows) < 3:
            continue
        column_count = max(len(row) for row in valid_rows)
        for column_index in range(1, column_count):
            labels = []
            values = []
            for row in valid_rows[1:]:
                if len(row) <= column_index:
                    continue
                label = str(row[0]).strip() if row else ""
                value = _number(row[column_index])
                if label and value is not None:
                    labels.append(label)
                    values.append(value)
            if len(values) < 2:
                continue

            header = str(valid_rows[0][column_index]).strip() if len(valid_rows[0]) > column_index else ""
            header_terms = _query_terms(header)
            table_terms = _query_terms(" ".join(
                str(cell)
                for row in valid_rows[:min(len(valid_rows), 8)]
                for cell in row
            ))
            column_relevance = len(query_terms.intersection(header_terms))
            column_candidates.append((
                column_relevance,
                len(values),
                labels[:12],
                values[:12],
                header,
            ))

        if not column_candidates:
            continue
        column_candidates.sort(key=lambda item: (-item[0], -item[1]))
        column_relevance, value_count, labels, values, header = column_candidates[0]
        table_terms = _query_terms(" ".join(
            str(cell)
            for row in valid_rows[:min(len(valid_rows), 8)]
            for cell in row
        ))
        relevance = len(query_terms.intersection(table_terms))
        candidates.append((
            relevance,
            column_relevance,
            value_count,
            -table_index,
            table,
            labels,
            values,
            header,
        ))

    if not candidates:
        return None
    candidates.sort(key=lambda item: (-item[0], -item[1], -item[2], -item[3]))
    best = candidates[0]
    if len(candidates) > 1 and (
        best[0] == 0
        or (
            candidates[1][0] == best[0]
            and candidates[1][1] == best[1]
        )
    ):
        return None
    _relevance, _column_relevance, _count, _index, table, labels, values, header = best
    title = table.get("title", "Paper results")
    if header:
        title = f"{title} · {header}"
    return {
        "title": f"{title} · Page {table.get('page', '?')}",
        "labels": labels,
        "values": values,
        "type": chart_type,
        "paper_id": table.get("paper_id"),
        "page": table.get("page"),
    }
