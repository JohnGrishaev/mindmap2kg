"""Классификаторы типов связей."""
from . import dummy  # noqa

# sklearn - опциональная зависимость.
try:
    from . import sklearn_wrapper  # noqa
except ImportError:
    pass
