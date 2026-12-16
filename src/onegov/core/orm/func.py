from sqlalchemy.sql.functions import ReturnTypeFromArgs


class unaccent[T](ReturnTypeFromArgs[T]):  # ruff:ignore[non-camel-case-class-name]
    """ Produce an UNACCENT expression. """

    inherit_cache = True
