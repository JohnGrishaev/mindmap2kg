"""mindmap2kg - преобразование mind-map в граф знаний с разметкой типов связей."""

__version__ = "0.1.0"

# импорт пакетов плагинов триггерит регистрацию через @register декораторы.
# порядок важен только в том смысле, что один плагин не должен зависеть от другого.
from . import parsers      # noqa
from . import pairing      # noqa
from . import features     # noqa
from . import classifiers  # noqa
from . import exporters    # noqa
