"""Выполнение выборки, фильтрации и сортировки."""

from decimal import Decimal, InvalidOperation

from sql_parser import Parser


def number_value(value):
    try:
        converted = Decimal(value.strip())
        if converted.is_finite():
            return converted
    except InvalidOperation:
        pass
    return None


def order_key(value):
    number = number_value(value)
    return (0, number) if number is not None else (1, value)


def query(source, table, headers, rows, *, stages=None):
    columns, requested, condition, ordering = Parser(source).parse()
    if requested != table:
        raise ValueError(f"Таблица {requested!r} не загружена. Доступна {table!r}")
    columns = headers if columns is None else columns

    def check(column):
        if column not in headers:
            raise ValueError(f"Неизвестный столбец: {column}")

    def compile_condition(node):
        kind, *args = node
        if kind in {"AND", "OR"}:
            predicates = [compile_condition(child) for child in args[0]]
            aggregate = all if kind == "AND" else any
            return lambda row: aggregate(predicate(row) for predicate in predicates)
        left, op, right = args
        for operand_kind, value in (left, right):
            if operand_kind == "column":
                check(value)

        def compare(row):
            a, b = (row[value] if operand_kind == "column" else value
                    for operand_kind, value in (left, right))
            if isinstance(a, Decimal) or isinstance(b, Decimal):
                a = number_value(a) if isinstance(a, str) else a
                b = number_value(b) if isinstance(b, str) else b
                if a is None or b is None:
                    return op in {"!=", "<>"}
            elif left[0] == right[0] == "column":
                na, nb = number_value(a), number_value(b)
                if na is not None and nb is not None:
                    a, b = na, nb
            return {"=": a == b, "!=": a != b, "<>": a != b,
                    "<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}[op]

        return compare

    for column in columns:
        check(column)
    for column, _ in ordering:
        check(column)
    if condition is None:
        result = list(rows)
    else:
        predicate = compile_condition(condition)
        result = [row for row in rows if predicate(row)]
    for column, descending in reversed(ordering):
        result.sort(key=lambda row: order_key(row[column]), reverse=descending)
    if stages is not None:
        stages.append(f"FROM — загружено строк: {len(rows)}.")
        if condition is not None:
            stages.append(f"WHERE — после фильтрации осталось {len(result)} из {len(rows)} строк.")
        if ordering:
            fields = ", ".join(f"{column} {'DESC' if descending else 'ASC'}"
                               for column, descending in ordering)
            stages.append(f"ORDER BY — сортировка по {fields}.")
        stages.append(f"SELECT — выведены столбцы: {', '.join(columns)}.")
    return columns, [tuple(row[column] for column in columns) for row in result]
