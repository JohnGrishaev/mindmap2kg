# Техническая документация mindmap2kg

Краткое описание и быстрый старт — в [README.md](README.md).
Схема пайплайна — [docs/pipeline.png](docs/pipeline.png).

Документ описывает текущее состояние кода: контракты данных, этапы пайплайна, признаки, классификатор, подготовку данных и оценку. Он не заменяет README, а объясняет, как всё устроено внутри.

## 1. Назначение и границы

`mindmap2kg` принимает ментальную карту FreeMind (`.mm`), извлекает из неё дерево понятий и размечает каждую связь «родитель → потомок» одним из типов смысловой связи. Результат — граф знаний, в котором у рёбер есть тип и уверенность модели.

Связь именуется с точки зрения родителя `u` к потомку `v`. Например, «Клетка → Митохондрия» получает `has_part`.

Важно понимать границы задачи:

- система **не извлекает новые сущности** из свободного текста и **не добавляет новые рёбра**;
- система **не объединяет одинаковые понятия** из разных частей карты: узлы различаются по `id`;
- размечаются только существующие рёбра дерева, а не все возможные пары узлов;
- предметная область текущей модели — биология, язык — русский.

То есть «граф знаний» здесь — это размеченное дерево ментальной карты, готовое к экспорту и дальнейшему анализу.

## 2. Поток данных

### 2.1 Применение готовой модели

```text
.mm
 └─ FreeMindParser ─→ MindMap
      └─ ParentChildPairing ─→ list[CandidatePair]
           └─ lexical_simple + topology ─→ DataFrame с признаками
                └─ SklearnClassifier ─→ list[Prediction]
                     └─ Pipeline ─→ KnowledgeGraph
                          ├─ GraphMLExporter ─→ kg.graphml
                          └─ JsonLdExporter   ─→ kg.jsonld
```

Модель в этом режиме **не обучается**: она загружается из `models/exp_maps.joblib`. Обучение выполняется отдельно.

### 2.2 Офлайн-обучение

```text
data/generated/outlines/*.txt
 └─ scripts/outline_to_mm.py ─→ data/generated/maps/*.mm с GOLD_RELATION
      └─ scripts/extract_labeled_pairs.py ─→ data/labeled/maps_llm.csv
           └─ scripts/train_classifier.py ─→ models/exp_maps.joblib
                                             reports/exp_maps.md
```

Применение и обучение используют одни и те же экстракторы признаков. Это важно: модель обучается на тех же лексических и топологических признаках, которые вычисляются при разборе новой карты.

## 3. Контракты данных

Контракты описаны в `src/mindmap2kg/core/schemas.py` и задают формат передачи данных между этапами.

| Класс | Основные поля | Когда создаётся |
|---|---|---|
| `Node` | `id`, `text`, `depth`, `text_normalized`, `metadata` | при парсинге `.mm` |
| `Edge` | `source`, `target`, `relation`, `confidence` | при парсинге; `relation=None` |
| `MindMap` | `nodes`, `edges`, `root_id`, `source_file`, `source_format`, `metadata` | после парсинга |
| `CandidatePair` | `pair_id`, `u_id`, `u_text`, `v_id`, `v_text` | после pairing |
| `Prediction` | `pair_id`, `relation`, `confidence`, `all_scores` | после классификатора |
| `KnowledgeGraph` | `nodes`, `edges`, `taxonomy_version`, `run_id` | после сборки |

`MindMap` умеет сохраняться в JSON и загружаться обратно. Поле `text_normalized` зарезервировано, но текущий пайплайн его не заполняет.

`Edge.relation` после парсинга равен `None`: парсер только читает структуру. Тип связи появляется позже, после классификации.

`KnowledgeGraph` содержит те же узлы, что и `MindMap`, но рёбра уже размечены. Если для ребра почему-то не нашлось предсказания, `relation` и `confidence` остаются `None`.

## 4. Пайплайн

### 4.1 Запуск и настройка

Точка входа — `scripts/run_pipeline.py`:

1. проверяет, что входной файл существует;
2. загружает YAML-конфиг (`load_config`);
3. загружает таксономию (`load_taxonomy`);
4. создаёт `ArtifactStore` в `data/interim/<run_id>`;
5. запускает `Pipeline.run(input_file)`.

Импорт `mindmap2kg` загружает пакеты с плагинами и регистрирует классы через `@register`. Имя компонента из конфига ищется в реестре: например, `parser: freemind` находит `FreeMindParser`.

`run_id` из конфига определяет папку результатов. Для рабочей конфигурации это `exp_maps`, поэтому артефакты лежат в `data/interim/exp_maps/`.

### 4.2 Пять этапов

| Этап | Компонент | Что получает | Что отдаёт | Артефакт |
|---|---|---|---|---|
| 1. Разбор | `parsers/freemind.py` | `.mm` XML | `MindMap` | `01_graph.json` |
| 2. Пары | `pairing/parent_child.py` | `MindMap` | список `CandidatePair` | `02_pairs.csv` |
| 3. Признаки | `features/text/lexical_simple.py`, `features/graph/topology.py` | пары + карта | таблицу с 16 признаками | `03_features.csv` |
| 4. Классификация | `classifiers/sklearn_wrapper.py` + `.joblib` | таблица + тексты меток | список `Prediction` | `04_predictions.csv` |
| 5. Сборка и экспорт | `core/pipeline.py`, `exporters/` | `MindMap` + предсказания | `KnowledgeGraph` | `kg.graphml`, `kg.jsonld` |

Парсер обходит XML рекурсивно. Он берёт `ID` и `TEXT` узла, вычисляет глубину и складывает остальные атрибуты в `metadata`. Если `ID` нет, он генерирует `n<номер>`. Для каждого родителя и дочернего элемента создаётся направленное ребро.

Pairing проходит **только по рёбрам** карты. В дереве из 10 узлов 9 рёбер, поэтому получится 9 пар, а не 90 возможных сочетаний.

Ключ пары формируется одинаково при pairing и при сборке графа:

```python
pair_id = f"{u.id}__{v.id}"
```

Именно по этому ключу предсказание возвращается на ребро:

```python
pred_by_pair = {p.pair_id: p for p in predictions}

for e in mm.edges:
    pid = f"{e.source}__{e.target}"
    pred = pred_by_pair.get(pid)
```

### 4.3 Артефакты одного прогона

- `01_graph.json` — сериализованный `MindMap`: узлы, рёбра, `root_id`, источник. У рёбер здесь ещё нет типа.
- `02_pairs.csv` — `pair_id`, `u_id`, `u_text`, `v_id`, `v_text`.
- `03_features.csv` — те же колонки плюс 16 числовых признаков.
- `04_predictions.csv` — `pair_id`, `relation`, `confidence` и сериализованный словарь `all_scores` со всеми вероятностями классов.
- `kg.graphml` — граф для Gephi: у узлов `label` и `depth`, у рёбер `relation` и `confidence`.
- `kg.jsonld` — JSON-LD-представление для веб-приложений: узлы как `Concept`, рёбра как `SemanticRelation`.

Артефакты сохраняются после каждого этапа. Сейчас `Pipeline.run` каждый раз считает всё заново: методы загрузки в `ArtifactStore` есть, но автоматического продолжения с середины нет.

Если запустить пайплайн без `--config`, используется `configs/default.yaml` с `dummy`-классификатором. Он выдаёт случайные типы связей и нужен только для проверки работоспособности скелета.

## 5. Плагины и конфигурация

Все основные компоненты — плагины. Реестр находится в `src/mindmap2kg/core/registry.py` и поддерживает пять типов:

- `parser`;
- `pairing`;
- `feature`;
- `classifier`;
- `exporter`.

Компонент регистрируется декоратором:

```python
@register("parser", "freemind")
class FreeMindParser(BaseParser):
    ...
```

В YAML указывается зарегистрированное имя и опции конструктора:

```yaml
run_id: exp_maps
taxonomy: configs/taxonomy.yaml

parser:
  name: freemind
  options: {}

pairing:
  name: parent_child
  options: {}

features:
  - name: lexical_simple
    options: {}
  - name: topology
    options: {}

classifier:
  name: sklearn
  options:
    backend: tfidf_logreg
    model_path: models/exp_maps.joblib

exporters:
  - name: graphml
    options: {}
  - name: jsonld
    options:
      base_iri: "https://mindmap2kg.org/v1/"
```

Чтобы добавить компонент, нужно унаследоваться от соответствующего класса в `core/base.py`, зарегистрировать класс через `@register` и указать его имя в конфиге. Ядро при этом менять не требуется.

Опциональные компоненты (`sklearn`-классификатор и SBERT-признаки) импортируются только при наличии зависимостей. Если библиотека не установлена, плагин может не зарегистрироваться, и `get()` выдаст ошибку со списком доступных компонентов.

Конфигурации в проекте:

| Файл | Назначение |
|---|---|
| `configs/default.yaml` | демонстрационный прогон с `dummy`-классификатором |
| `configs/experiments/exp_maps.yaml` | рабочая модель `exp_maps`: лексика + топология |
| `configs/experiments/exp_tfidf.yaml` | более ранняя модель на данных Wikidata |
| `configs/experiments/exp_tfidf_sbert.yaml` | более ранняя модель с SBERT-векторами |
| `configs/taxonomy.yaml` | список типов связей и версия таксономии |
| `configs/biology_sequences.yaml` | курируемые цепочки этапов для класса `precedes` |

## 6. Признаки

Для каждой пары вычисляются 6 лексических и 10 топологических признаков. Итого — 16 чисел.

| Группа | Колонки |
|---|---|
| Лексические (6) | `lex_len_u`, `lex_len_v`, `lex_words_u`, `lex_words_v`, `lex_jaccard_words`, `lex_jaccard_chars` |
| Топологические (10) | `topo_depth_u`, `topo_depth_v`, `topo_depth_diff`, `topo_outdeg_u`, `topo_outdeg_v`, `topo_indeg_u`, `topo_indeg_v`, `topo_v_is_leaf`, `topo_u_branching`, `topo_v_siblings` |

**Лексические признаки** считаются по сырым строкам `u_text` и `v_text`: длины, число слов, Jaccard по множествам слов и по множествам символов.

**Топологические признаки** считаются по всему дереву. Для этого строится ориентированный граф NetworkX. `topo_v_siblings` — число других детей того же родителя (`outdeg_u - 1`), а `topo_v_is_leaf` — признак того, что у дочернего узла нет своих детей.

Тексты меток (`u_text`, `v_text`) не входят в 16 числовых признаков. Классификатор с backend `tfidf_logreg` получает их отдельно и извлекает символьные n-граммы.

При обучении на таблице `maps_llm.csv` топологические признаки уже содержатся в CSV: они были посчитаны при извлечении пар тем же экстрактором. `train_classifier.py` добавляет к таблице лексические признаки и, при необходимости, SBERT. Поэтому модель и инференс видят одинаковый набор из 16 признаков.

Какие колонки считать признаками, решает `select_feature_columns`: только числовые или булевы колонки с префиксами `lex_`, `sbert_`, `topo_`. Идентификаторы, тексты, `relation` и служебные поля вроде `curated_version` в признаки не попадают. Это защищает от утечки разметки и от случайного использования технических колонок.

Список конкретных `feature_columns` сохраняется вместе с моделью в `.joblib`. Если в конфиге не хватает признака, который ожидает модель, классификатор выдаст ошибку с перечнем недостающих колонок.

### SBERT

`features/text/sbert.py` — необязательный экстрактор. По умолчанию он использует модель `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` и добавляет:

- `sbert_cos` — косинусную близость;
- `sbert_dot` — скалярное произведение;
- `sbert_l2` — евклидово расстояние.

При `include_vectors: true` добавляются также полные векторы `u`, `v`, `u - v`, `u * v` (1536 колонок). Эмбеддинги кэшируются в `data/cache/sbert/`. В рабочей конфигурации `exp_maps` SBERT не используется: там только лексика и топология.

## 7. Классификатор

Обёртка — `src/mindmap2kg/classifiers/sklearn_wrapper.py`. Поддерживаются backend'ы:

- `gbm` — `GradientBoostingClassifier`;
- `hgbm` — `HistGradientBoostingClassifier`;
- `rf` — `RandomForestClassifier`;
- `logreg` — `LogisticRegression` со `StandardScaler`;
- `tfidf_logreg` — TF-IDF по текстам меток + логистическая регрессия.

Рабочая модель `exp_maps` использует `tfidf_logreg`. Её pipeline устроен так:

1. отдельный `TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), lowercase=True, sublinear_tf=True, min_df=2)` для `u_text`;
2. такой же векторизатор для `v_text`;
3. `StandardScaler` для 16 числовых признаков;
4. `LogisticRegression` с `class_weight="balanced"` и `max_iter=5000`.

Для `tfidf_logreg` входная таблица дополняется сырыми текстами меток. Для остальных backend'ов используется только матрица числовых признаков.

Модель обучена на шести классах: `has_part`, `has_example`, `has_property`, `has_function`, `causes`, `precedes`. Седьмой класс таксономии, `associated_with`, является fallback и по умолчанию исключён из обучения. Поэтому в предсказаниях его нет.

Сохранённый `.joblib` содержит:

- `estimator` — sklearn-пайплайн;
- `feature_columns` — список 16 признаков;
- `backend` — строку `tfidf_logreg`;
- `classes` — классы обученного estimator'а.

`predict()` проверяет наличие нужных колонок, считает `predict_proba`, выбирает класс с максимальной вероятностью и возвращает `relation`, `confidence` и `all_scores`. `confidence` — это максимальная вероятность модели, а не калиброванная оценка.

## 8. Данные и обучение

### 8.1 Источники данных

| Путь | Что содержит |
|---|---|
| `data/generated/maps/` | 86 сгенерированных карт `.mm` с атрибутом `GOLD_RELATION` |
| `data/labeled/maps_llm.csv` | 1868 пар из этих карт: текст, топология, `relation`, `seed` |
| `data/labeled/annotations_v1.csv` | 2018 пар из Wikidata для более ранних экспериментов |
| `data/real/maps/` | 9 настоящих карт |
| `data/real/to_label.xlsx` | таблица ручной разметки реальных карт |
| `data/real/labeled_maps/` | копии реальных карт с `GOLD_RELATION` |
| `data/cache/sbert/` | кэш эмбеддингов SBERT |
| `data/interim/` | артефакты прогонов по `run_id` |

Сгенерированные карты построены по текстовым схемам из `data/generated/outlines/` и размечены языковой моделью. Это не независимая экспертная разметка, поэтому метрики на них нельзя считать оценкой на реальных студенческих картах.

### 8.2 Как получается обучающая таблица

`scripts/outline_to_mm.py` превращает текстовые схемы в `.mm`, записывая тип связи в атрибут `GOLD_RELATION` дочернего узла. `scripts/extract_labeled_pairs.py` затем:

1. парсит карту;
2. извлекает пары и считает топологию;
3. берёт `relation` из `GOLD_RELATION` дочернего узла;
4. пишет `seed` (имя карты) и `source`;
5. удаляет рёбра без разметки.

`GOLD_RELATION` описывает входящее ребро: иными словами, связь от родителя к этому дочернему узлу. У корня такого ребра нет.

Для реальных карт используется ручной цикл: `labeling.py export` выгружает пары в Excel, после заполнения колонки `gold` команда `labeling.py apply` возвращает атрибуты в `.mm`. Эти карты затем можно использовать для оценки.

### 8.3 Обучение

`scripts/train_classifier.py` выполняет:

1. чтение CSV и очистку пустых строк;
2. исключение `associated_with` (по умолчанию);
3. балансировку: удаление конфликтов, ограничения `per-seed` и `per-class`;
4. добавление лексических признаков; SBERT — по флагу;
5. выбор `feature_columns`;
6. train/test split;
7. обучение, расчёт метрик и сохранение отчёта;
8. при `--refit-full` — повторное обучение на всех данных и сохранение финальной модели.

Для обучения на картах используется групповое разбиение по `seed` (имени карты). Пары одной карты целиком попадают либо в train, либо в test, поэтому модель проверяется на незнакомых картах, а не на других рёбрах той же карты.

Рабочая команда:

```bash
python scripts/train_classifier.py --annotations data/labeled/maps_llm.csv --backend tfidf_logreg --no-sbert --per-seed-cap 0 --per-class-cap 0 --run-id exp_maps --group-split --refit-full
```

После оценки модель переобучается на всех доступных парах (`--refit-full`) и сохраняется в `models/exp_maps.joblib`; метрики в отчёте относятся к отложенной части до переобучения.

Атрибуты `GOLD_RELATION` используются только при подготовке обучающих данных. При инференсе модель видит текст и признаки, но не правильный ответ.

## 9. Оценка и результаты

Основная метрика — macro-F1: среднее F1 по классам, где каждый класс имеет одинаковый вес. `associated_with` в основную оценку не входит.

| Модель / протокол | Данные | Macro-F1 |
|---|---|---:|
| `exp_maps`, 20 групповых разбиений | 86 сгенерированных карт | **0.641 ± 0.038** |
| `exp_maps`, одно разбиение из отчёта | 86 сгенерированных карт | 0.6817 |
| `exp_maps` | 9 реальных карт | 0.361 |

Числа 0.641 и 0.6817 не противоречат друг другу: первое — среднее по 20 разбиениям (`scripts/evaluate_repeated.py`), второе — результат одного конкретного разбиения в `reports/exp_maps.md`. Для текста ВКР устойчивее среднее по 20 разбиениям.

На реальных картах в оценку попали 187 связей из 9 карт (11 связей класса `associated_with` исключены). Accuracy там равна 0.465, macro-F1 — 0.361. Это заметно ниже результата на сгенерированных картах: сказываются малое число реальных карт и различие между LLM-разметкой и ручной разметкой преподавателя/автора.

В `scripts/evaluate_repeated.py` режим `lex` означает «без SBERT». Для `maps_llm.csv` топологические колонки уже есть в таблице, поэтому в этом режиме фактически участвуют все 16 признаков `exp_maps`. Ранние эксперименты на Wikidata (`exp_tfidf`, `exp_tfidf_sbert`, `repeated_eval_lex`, `repeated_eval_sbert`) получены на другом наборе данных и с другими протоколами; напрямую сравнивать их с `exp_maps` нельзя.

Подробные отчёты:

- [reports/repeated_eval_maps.md](reports/repeated_eval_maps.md);
- [reports/exp_maps.md](reports/exp_maps.md);
- [reports/real_maps_eval.md](reports/real_maps_eval.md);
- [reports/real_maps_eval_errors.csv](reports/real_maps_eval_errors.csv).

## 10. Команды

Инференс:

```bash
python scripts/run_pipeline.py data/raw/synthetic_клетка.mm --config configs/experiments/exp_maps.yaml
```

Пересобрать таблицу для обучения:

```bash
python scripts/extract_labeled_pairs.py data/generated/maps --output data/labeled/maps_llm.csv
```

Переобучить модель:

```bash
python scripts/train_classifier.py --annotations data/labeled/maps_llm.csv --backend tfidf_logreg --no-sbert --per-seed-cap 0 --per-class-cap 0 --run-id exp_maps --group-split --refit-full
```

Ручная разметка реальных карт через Excel:

```bash
python scripts/labeling.py export data/real/maps --config configs/experiments/exp_maps.yaml --output data/real/to_label.xlsx
python scripts/labeling.py apply data/real/to_label.xlsx --maps-dir data/real/maps --out-dir data/real/labeled_maps
```

Повторная оценка на 20 групповых разбиениях:

```bash
python scripts/evaluate_repeated.py --annotations data/labeled/maps_llm.csv --features lex --backends tfidf_logreg
```

Оценка на реальных картах:

```bash
python scripts/eval_real_maps.py --config configs/experiments/exp_maps.yaml
```

Streamlit-дашборд и тесты:

```bash
streamlit run src/mindmap2kg/viz/dashboard.py
pytest -q
```

## 11. Организация кода

```text
.
├── README.md                 # краткое описание и быстрый старт
├── mindmap2kg_docs.md        # этот документ
├── pyproject.toml            # зависимости и метаданные пакета
├── configs/
│   ├── taxonomy.yaml
│   ├── biology_sequences.yaml
│   └── experiments/
├── src/mindmap2kg/
│   ├── core/                 # схемы, реестр, пайплайн, конфиг, артефакты
│   ├── parsers/              # FreeMind .mm
│   ├── pairing/              # родитель → потомок
│   ├── features/
│   │   ├── text/             # lexical_simple, sbert
│   │   └── graph/            # topology
│   ├── classifiers/          # dummy, sklearn-обёртка
│   ├── exporters/            # GraphML, JSON-LD
│   ├── annotation/           # подготовка обучающих данных
│   └── viz/                  # Streamlit-дашборд
├── scripts/                  # запуск, обучение, разметка, оценка
├── data/
│   ├── raw/                  # исходные .mm
│   ├── generated/            # схемы и сгенерированные карты
│   ├── real/                 # реальные карты и таблицы разметки
│   ├── labeled/              # обучающие CSV
│   ├── interim/              # артефакты прогонов
│   └── cache/                # кэш эмбеддингов
├── models/                   # обученные модели .joblib
├── reports/                  # метрики и отчёты
├── docs/                     # схема пайплайна
└── tests/                    # pytest-тесты
```

## 12. Просмотр графа в Gephi

1. Открыть Gephi → **File → Open** → выбрать `kg.graphml` из `data/interim/exp_maps/`.
2. На вкладке **Edges** посмотреть колонку `relation` — там типы связей.
3. Включить **View → Show Edge Labels**, чтобы увидеть подписи на стрелках.
4. В **Appearance → Edges → Unique color → relation** раскрасить рёбра по типу связи.

## 13. Ограничения и особенности реализации

- Поддерживается только FreeMind (`.mm`); rich-text-содержимое узлов не парсится.
- Размечаются только рёбра «родитель → потомок». Кросс-связи, сущностная нормализация и слияние одинаковых понятий не выполняются.
- Модель предсказывает 6 типов связей; `associated_with` — fallback и в обучение не входит.
- Основная обучающая выборка — сгенерированные и LLM-размеченные карты. Реальных карт для оценки только 9.
- `confidence` — максимальная вероятность классификатора, она не откалибрована как абсолютная вероятность правильного ответа.
- Артефакты сохраняются, но `Pipeline.run` не поддерживает автоматическое продолжение с середины.
- Streamlit-дашборд минимальный: вкладка Upload & Run показывает распределение классов и таблицу рёбер; остальные вкладки — заглушки.

## 14. Тесты и разработка

Для тестов установить dev-зависимости (`pip install -e ".[dev]"` или `.[all]`) и запустить:

```bash
pytest -q
```

Тесты покрывают регистрацию плагинов, балансировку, sklearn-классификатор, извлечение пар из размеченных карт, Wikidata-экстрактор и LLM-аннотатор. При изменении формата данных или контрактов сначала обновляйте `core/schemas.py`, затем тесты и этот документ.
