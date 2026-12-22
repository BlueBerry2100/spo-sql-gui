"""Лексический и синтаксический анализ SQL."""

import re
from decimal import Decimal, InvalidOperation


TOKEN = re.compile(
    r"""(?P<space>\s+)|(?P<string>'(?:[^']|'')*')|(?P<quoted>"(?:[^"]|"")*")"""
    r"|(?P<number>[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)"
    r"|(?P<name>[^\W\d]\w*)|(?P<op>>=|<=|<>|!=|[=<>])|(?P<mark>[(),*;])"
)
KEYWORDS = {"SELECT", "FROM", "WHERE", "ORDER", "BY", "ASC", "DESC", "AND", "OR"}


class QuerySyntaxError(ValueError):
    def __init__(self, position, message):
        super().__init__(f"Позиция {position}: {message}")
        self.position = position


def quote_identifier(name):
    return '"' + name.replace('"', '""') + '"'


def tokens(source):
    position = 0
    while position < len(source):
        match = TOKEN.match(source, position)
        if not match:
            raise QuerySyntaxError(position + 1, "неожиданный символ")
        kind, value = match.lastgroup, match[0]
        if kind == "name" and value.upper() in KEYWORDS:
            kind, value = "keyword", value.upper()
        if kind != "space":
            yield kind, value, position + 1
        position = match.end()
    yield "eof", "", position + 1


class Parser:
    def __init__(self, source):
        self.tokens = iter(tokens(source))
        self.current = next(self.tokens)

    def take(self, kind, value=None):
        actual_kind, actual_value, _ = self.current
        if actual_kind == kind and (value is None or actual_value == value):
            self.current = next(self.tokens)
            return actual_value
        return None

    def need(self, kind, value=None, label=None):
        result = self.take(kind, value)
        if result is None:
            self.fail(label or value or kind)
        return result

    def fail(self, expected):
        raise QuerySyntaxError(self.current[2], f"ожидалось: {expected}")

    def name(self):
        quoted = self.take("quoted")
        if quoted is not None:
            return quoted[1:-1].replace('""', '"')
        return self.need("name", label="имя таблицы или столбца")

    def parse(self):
        self.need("keyword", "SELECT")
        columns = None
        if self.take("mark", "*") is None:
            columns = [self.name()]
            while self.take("mark", ","):
                columns.append(self.name())
        self.need("keyword", "FROM")
        table = self.name()
        condition = self.expression() if self.take("keyword", "WHERE") else None
        ordering = []
        if self.take("keyword", "ORDER"):
            self.need("keyword", "BY")
            while True:
                column = self.name()
                descending = bool(self.take("keyword", "DESC"))
                if not descending:
                    self.take("keyword", "ASC")
                ordering.append((column, descending))
                if not self.take("mark", ","):
                    break
        self.take("mark", ";")
        if self.current[0] != "eof":
            self.fail("конец запроса")
        return columns, table, condition, ordering

    def expression(self):
        terms = [self.conjunction()]
        while self.take("keyword", "OR"):
            terms.append(self.conjunction())
        return ("OR", terms)

    def conjunction(self):
        terms = [self.atom()]
        while self.take("keyword", "AND"):
            terms.append(self.atom())
        return ("AND", terms)

    def atom(self):
        if self.take("mark", "("):
            result = self.expression()
            self.need("mark", ")")
            return result
        return ("compare", self.operand(), self.need("op", label="оператор сравнения"), self.operand())

    def operand(self):
        string = self.take("string")
        if string is not None:
            return ("literal", string[1:-1].replace("''", "'"))
        number = self.take("number")
        if number is not None:
            try:
                return ("literal", Decimal(number))
            except InvalidOperation as error:
                raise ValueError(f"Число вне допустимого диапазона: {number}") from error
        if self.current[0] not in {"name", "quoted"}:
            self.fail("число, текст в одинарных кавычках или имя столбца")
        return ("column", self.name())
