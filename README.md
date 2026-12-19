# mindmap2kg

**Преобразование ментальных карт в графы знаний.** Проект читает FreeMind-карту (`.mm`), извлекает связи «родитель → потомок» и размечает каждую одним из шести типов: `has_part`, `has_example`, `has_property`, `has_function`, `causes`, `precedes`.

Исследовательский прототип для ВКР. Стек: Python 3.10+, scikit-learn, NetworkX, pandas, lxml.

> ВКР 2026, кафедра «Прикладная информатика», Московский Политех.

Подробное описание архитектуры, данных и обучения — в [mindmap2kg_docs.md](mindmap2kg_docs.md).

![Схема пайплайна](docs/pipeline.png)

## Быстрый старт

```bash
git clone <repo>
cd mindmap2kg
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -e ".[ml]"
```

Для дополнительных возможностей (SBERT, Streamlit, тесты): `pip install -e ".[all]"`.

Запуск на примере:

```bash
python scripts/run_pipeline.py data/raw/synthetic_клетка.mm \
  --config configs/experiments/exp_maps.yaml
```

Результат появится в `data/interim/exp_maps/`:

```
01_graph.json       # дерево после парсинга
02_pairs.csv        # рёбра-кандидаты
03_features.csv     # таблица с признаками
04_predictions.csv  # предсказанные типы связей
kg.graphml          # граф для Gephi
kg.jsonld           # граф для веб-приложений
```

> Без `--config` будет использован `configs/default.yaml` с `dummy`-классификатором: типы связей окажутся случайными. Для демонстрации модели указывай `exp_maps.yaml`.

## Как это работает

1. **Парсинг.** `FreeMindParser` читает XML `.mm`, строит дерево `MindMap` и сохраняет `01_graph.json`. На этом этапе у рёбер ещё нет типа связи.
2. **Пары.** Каждое ребро `родитель → потомок` превращается в `CandidatePair` с ключом `pair_id = u_id__v_id`.
3. **Признаки.** Для каждой пары считаются 6 лексических и 10 топологических признаков; итог — 16 чисел в `03_features.csv`.
4. **Классификация.** `SklearnClassifier` загружает `models/exp_maps.joblib`. Модель использует TF-IDF по символьным n-граммам меток и 16 признаков, выдаёт тип связи и уверенность.
5. **Экспорт.** Предсказания возвращаются на рёбра по `pair_id`; итоговый `KnowledgeGraph` сохраняется в GraphML и JSON-LD.

Модель **не обучается при запуске** — она загружается из `models/`. Обучение выполняется отдельно.

## Данные и модель

- `data/generated/maps/` — 86 размеченных карт с атрибутом `GOLD_RELATION`; `scripts/outline_to_mm.py` собирает их из текстовых схем.
- `scripts/extract_labeled_pairs.py` превращает карты в `data/labeled/maps_llm.csv` — 1868 пар.
- `models/exp_maps.joblib` — рабочая модель, обученная на этих 86 картах.

Переобучить модель:

```bash
python scripts/train_classifier.py \
  --annotations data/labeled/maps_llm.csv \
  --backend tfidf_logreg --no-sbert \
  --per-seed-cap 0 --per-class-cap 0 \
  --run-id exp_maps --group-split --refit-full
```

`--group-split` разбивает данные по картам, поэтому пары одной карты не попадают одновременно в train и test. `GOLD_RELATION` используется только при сборке обучающей таблицы; при запуске пайплайна модель правильный ответ не видит.

## Результаты

| Проверка | Macro-F1 |
|---|---:|
| 20 групповых разбиений сгенерированных карт (86 карт) | **0.641 ± 0.038** |
| 9 реальных карт (187 связей) | 0.361 |

Первая строка — оценка на сгенерированных и размеченных языковой моделью картах, вторая — на реальных. На реальных картах качество ниже; это честное ограничение текущего прототипа. Подробные отчёты: [reports/repeated_eval_maps.md](reports/repeated_eval_maps.md), [reports/real_maps_eval.md](reports/real_maps_eval.md).

## Структура проекта

```
src/mindmap2kg/
├── core/        # схемы, реестр плагинов, конфиг, оркестратор
├── parsers/     # FreeMind .mm
├── pairing/     # пары «родитель → потомок»
├── features/    # лексические, топологические и SBERT-признаки
├── classifiers/ # dummy и sklearn-обёртка
├── exporters/   # GraphML, JSON-LD
├── annotation/  # подготовка обучающих данных
└── viz/         # Streamlit-дашборд

scripts/         # запуск, обучение, разметка, оценка
configs/         # конфиги экспериментов и taxonomy.yaml
data/            # raw, generated, real, labeled, interim, cache
models/          # обученные модели (.joblib)
reports/         # метрики и отчёты
docs/            # схема пайплайна
tests/           # тесты
```

## Ограничения

- Поддерживается только формат FreeMind (`.mm`).
- Модель предсказывает 6 типов связей; `associated_with` — fallback и в обучение не входит.
- Модель обучена на биологических картах; для другой предметной области нужно переобучение.
- Реальных размеченных карт пока 9, поэтому оценка на них имеет высокую дисперсию.
- Streamlit-дашборд пока минимальный: доступна только загрузка карты и просмотр результата.
