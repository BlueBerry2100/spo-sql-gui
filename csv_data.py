"""Загрузка табличных данных из CSV."""

import csv
from pathlib import Path


def load_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        sample = stream.read(8192)
        stream.seek(0)
        try:
            delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
        except csv.Error:
            delimiter = ","
        reader = csv.reader(stream, delimiter=delimiter, strict=True)
        headers = next(reader, [])
        if not headers or any(not name.strip() for name in headers) or len(set(headers)) != len(headers):
            raise ValueError("У CSV должны быть непустые и уникальные заголовки")
        rows = []
        for values in reader:
            if not values:
                continue
            if len(values) != len(headers):
                raise ValueError(f"CSV, строка {reader.line_num}: неверное число полей")
            rows.append(dict(zip(headers, values)))
    return headers, rows
