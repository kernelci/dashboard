def dict_fetchall(cursor) -> list[dict]:
    """Return all rows from a cursor as dicts. Column names are unique."""
    columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row, strict=False)) for row in cursor]
