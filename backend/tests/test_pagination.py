from app.core.pagination import paginate_query

class FakeQuery:
    def __init__(self, items: list, total: int | None = None) -> None:
        self._items = items
        self._total = total if total is not None else len(items)
        self._offset = 0
        self._limit = None

    def count(self) -> int:
        return self._total

    def offset(self, n: int) -> "FakeQuery":
        clone = FakeQuery(self._items, self._total)
        clone._offset = n
        clone._limit = self._limit
        return clone

    def limit(self, n: int) -> "FakeQuery":
        clone = FakeQuery(self._items, self._total)
        clone._offset = self._offset
        clone._limit = n
        return clone

    def all(self) -> list:
        start = self._offset
        end = start + self._limit if self._limit else len(self._items)
        return self._items[start:end]

def test_paginate_first_page() -> None:
    items = list(range(25))
    query = FakeQuery(items, total=25)
    result, pagination = paginate_query(None, query, page=1, per_page=10)
    assert len(result) == 10
    assert result == list(range(10))
    assert pagination["page"] == 1
    assert pagination["per_page"] == 10
    assert pagination["total"] == 25
    assert pagination["pages"] == 3

def test_paginate_last_page() -> None:
    items = list(range(25))
    query = FakeQuery(items, total=25)
    result, pagination = paginate_query(None, query, page=3, per_page=10)
    assert len(result) == 5
    assert result == list(range(20, 25))
    assert pagination["page"] == 3
    assert pagination["pages"] == 3

def test_paginate_empty() -> None:
    query = FakeQuery([], total=0)
    result, pagination = paginate_query(None, query, page=1, per_page=20)
    assert result == []
    assert pagination["total"] == 0
    assert pagination["pages"] == 0

def test_paginate_single_page() -> None:
    items = list(range(5))
    query = FakeQuery(items, total=5)
    result, pagination = paginate_query(None, query, page=1, per_page=20)
    assert len(result) == 5
    assert pagination["pages"] == 1

def test_paginate_exact_fit() -> None:
    items = list(range(20))
    query = FakeQuery(items, total=20)
    result, pagination = paginate_query(None, query, page=1, per_page=20)
    assert len(result) == 20
    assert pagination["pages"] == 1
