"""Текстовые признаки (лексика, эмбеддинги)."""

from . import lexical_simple  # noqa

# sbert - опциональная зависимость (sentence-transformers).
# импортируем только если установлена, чтобы не падать без extras [text].
try:
    from . import sbert  # noqa
except ImportError:
    pass
