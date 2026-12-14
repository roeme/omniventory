"""Domain logic. Plain functions over a SQLAlchemy Session; no Flask imports,
so this layer can be reused unchanged from a CLI, tests, or an async port.

Services flush but never commit: the caller owns the transaction.
"""
