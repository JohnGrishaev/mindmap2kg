"""
Воспроизводимая оценка классификатора на реальных картах FreeMind.

Что делает:
  1. Берёт золотую разметку из data/real/to_label.xlsx (лист pairs).
  2. Прогоняет каждую карту из data/real/maps через тот же путь, что и
     scripts/labeling.py export: parser -> pairing -> features -> classifier
     (конфиг и модель берутся из --config, по умолчанию exp_maps).
  3. Выкидывает связи с gold из exclude_from_primary (associated_with) и
     пустой gold — так же, как это делают train_classifier.py и
     evaluate_repeated.py.
  4. Считает accuracy и macro-F1, правила-ориентиры, метрики по классам,
     разбивку по картам, матрицу ошибок, таблицу ошибок, доверительные
     интервалы (bootstrap).
  5. Сверяет результат с независимыми источниками: колонкой predicted в xlsx
     (предсказания, сделанные при экспорте) и gold в real_maps_gold.csv.

Запуск (из корня проекта):

    python scripts/eval_real_maps.py
    python scripts/eval_real_maps.py --config configs/experiments/exp_tfidf.yaml \\
        --out-prefix reports/real_maps_exp_tfidf

Результаты: {out-prefix}.md, {out-prefix}_errors.csv, {out-prefix}_confusion.csv
(CSV в utf-8-sig, чтобы Excel не ломал кириллицу).

Определение macro-F1 — то же, что в проекте: среднее F1 по классам, которые
реально встречаются в gold (labels = классы из y_true). Класс precedes в
реальных картах не встречается, поэтому в среднее не входит; вариант «по всем
классам модели» (precedes даёт F1 = 0) печатается отдельной строкой.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import mindmap2kg  # noqa: F401  — регистрирует плагины
from mindmap2kg.core.config import load_config, load_taxonomy
from mindmap2kg.core.registry import get

RELATIONS = ["has_part", "has_example", "has_property", "has_function",
             "causes", "precedes", "associated_with"]


# --------------------------------------------------------------------------
# Данные
# --------------------------------------------------------------------------

def load_gold(path: Path) -> pd.DataFrame:
    df = pd.read_excel(path, sheet_name="pairs", dtype=str).fillna("")
    # имена карт не трогаем: у одного файла пробел перед расширением
    for c in ("gold", "u_id", "v_id"):
        df[c] = df[c].str.strip()
    bad = df[(df["gold"] != "") & ~df["gold"].isin(RELATIONS)]
    if len(bad):
        raise ValueError("Недопустимые значения gold:\n"
                         + bad[["map", "parent", "child", "gold"]].to_string())
    return df


def predict_all(maps_dir: Path, cfg, taxonomy) -> pd.DataFrame:
    """parser -> pairing -> features -> classifier для всех .mm в папке.
    Возвращает по строке на связь, с предсказанием и признаками."""
    files = sorted(maps_dir.glob("*.mm"))
    if not files:
        raise FileNotFoundError(f"Нет .mm-файлов в {maps_dir}")
    parts = []
    for f in files:
        mm = get("parser", cfg.parser.name)(**cfg.parser.options).parse(f)
        pairs = get("pairing", cfg.pairing.name)(**cfg.pairing.options).extract(mm)
        df = pd.DataFrame([p.__dict__ for p in pairs])
        if df.empty:
            continue
        for fs in cfg.features:
            df = get("feature", fs.name)(**fs.options).transform(df, mm)
        clf = get("classifier", cfg.classifier.name)(taxonomy=taxonomy, **cfg.classifier.options)
        preds = {p.pair_id: p for p in clf.predict(df)}
        df["map"] = f.name
        df["predicted"] = [preds[i].relation for i in df["pair_id"]]
        df["confidence"] = [preds[i].confidence for i in df["pair_id"]]
        parts.append(df)
    return pd.concat(parts, ignore_index=True)


# --------------------------------------------------------------------------
# Метрики
# --------------------------------------------------------------------------

def macro_f1(y_true, y_pred, labels=None) -> float:
    from sklearn.metrics import f1_score
    y_true = np.asarray(y_true)
    if labels is None:
        labels = sorted(set(y_true))
    return float(f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0))


def per_class_table(y_true, y_pred, labels) -> pd.DataFrame:
    from sklearn.metrics import precision_recall_fscore_support
    p, r, f, s = precision_recall_fscore_support(y_true, y_pred, labels=labels, zero_division=0)
    yp = pd.Series(y_pred)
    return pd.DataFrame({"class": labels, "precision": p, "recall": r, "f1": f,
                         "support": s, "n_predicted": [int((yp == c).sum()) for c in labels]})


def bootstrap_ci(y, yp, groups, n_boot: int, seed: int):
    """95 % интервалы для macro-F1 и accuracy.
    Два варианта: по парам (оптимистичный: пары в одной карте не независимы)
    и по картам (кластерный: перевыбираем карты целиком; карт всего 9)."""
    rng = np.random.default_rng(seed)
    n = len(y)
    maps = np.unique(groups)
    idx_by_map = {m: np.where(groups == m)[0] for m in maps}
    out = {}
    for name in ("pairs", "maps"):
        f1s, accs = [], []
        for _ in range(n_boot):
            if name == "pairs":
                idx = rng.integers(0, n, n)
            else:
                idx = np.concatenate([idx_by_map[m] for m in rng.choice(maps, len(maps))])
            f1s.append(macro_f1(y[idx], yp[idx]))
            accs.append(float((y[idx] == yp[idx]).mean()))
        out[name] = {"f1": np.percentile(f1s, [2.5, 97.5]), "acc": np.percentile(accs, [2.5, 97.5])}
    return out


def baselines(ev: pd.DataFrame, classes: list[str]) -> pd.DataFrame:
    y = ev["gold"].values
    rows = []
    for c in classes:
        yp = np.full(len(y), c)
        rows.append((f"всегда {c}", float((y == yp).mean()), macro_f1(y, yp)))
    if "topo_v_is_leaf" in ev.columns:
        leaf = ev["topo_v_is_leaf"].astype(float).values > 0.5
        yp = np.where(leaf, "has_example", "has_part")
        rows.append(("лист → has_example, иначе has_part", float((y == yp).mean()), macro_f1(y, yp)))
    # ожидание при случайном выборе класса по частотам gold
    prior = pd.Series(y).value_counts(normalize=True)
    rows.append(("случайно по частотам gold (аналитически)", float((prior ** 2).sum()), np.nan))
    return pd.DataFrame(rows, columns=["правило", "accuracy", "macro_f1"])


# --------------------------------------------------------------------------
# Отчёт
# --------------------------------------------------------------------------

def md_table(df: pd.DataFrame, floatfmt: str = "{:.3f}") -> str:
    def fmt(v):
        if isinstance(v, (float, np.floating)):
            return "—" if np.isnan(v) else floatfmt.format(v)
        return str(v)
    head = "| " + " | ".join(df.columns) + " |"
    sep = "|" + "|".join("---" for _ in df.columns) + "|"
    body = ["| " + " | ".join(fmt(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join([head, sep, *body])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/experiments/exp_maps.yaml")
    ap.add_argument("--maps-dir", default="data/real/maps")
    ap.add_argument("--gold", default="data/real/to_label.xlsx",
                    help="xlsx с колонками map,u_id,v_id,gold (лист pairs)")
    ap.add_argument("--gold-csv", default="data/real/real_maps_gold.csv",
                    help="csv для перекрёстной проверки gold ('' — пропустить)")
    ap.add_argument("--train-csv", default="data/labeled/maps_llm.csv",
                    help="обучающая разметка exp_maps, для сравнения доли листьев по классам ('' — пропустить)")
    ap.add_argument("--out-prefix", default="reports/real_maps_eval")
    ap.add_argument("--bootstrap", type=int, default=2000, help="число повторов, 0 — без интервалов")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    cfg = load_config(args.config)
    taxonomy = load_taxonomy(cfg.taxonomy)
    excluded = taxonomy.get("evaluation", {}).get("exclude_from_primary", [])

    gold = load_gold(Path(args.gold))
    pred = predict_all(Path(args.maps_dir), cfg, taxonomy)

    # --- объединение ------------------------------------------------------
    m = pred.merge(gold[["map", "u_id", "v_id", "gold", "comment", "predicted"]],
                   on=["map", "u_id", "v_id"], how="outer", suffixes=("", "_xlsx"), indicator=True)
    only = m[m["_merge"] != "both"]
    if len(only):
        print("ОШИБКА: связи не совпали между картами и таблицей gold:\n"
              + only[["map", "u_id", "v_id", "_merge"]].to_string(), file=sys.stderr)
        return 1
    m = m.drop(columns="_merge")

    checks = []
    checks.append(f"связей в картах = связей в таблице gold: {len(m)}")
    same_pred = (m["predicted"] == m["predicted_xlsx"]).sum()
    checks.append(f"предсказания совпадают с колонкой predicted в xlsx: {same_pred} из {len(m)}")

    if args.gold_csv and Path(args.gold_csv).exists():
        gc = pd.read_csv(args.gold_csv, encoding="utf-8-sig")
        j = m.assign(pair_id=m["u_id"] + "__" + m["v_id"], seed=m["map"].str.replace(r"\.mm$", "", regex=True))
        j = j.merge(gc[["seed", "pair_id", "relation"]], on=["seed", "pair_id"], how="outer", indicator=True)
        both = j[j["_merge"] == "both"]
        checks.append(f"gold в xlsx и в {Path(args.gold_csv).name}: связей {len(gc)} в csv, "
                      f"найдено в картах {len(both)}, расхождений меток {int((both['gold'] != both['relation']).sum())}")

    # --- выборка для оценки -----------------------------------------------
    n_all = len(m)
    n_empty = int((m["gold"] == "").sum())
    ev = m[(m["gold"] != "") & ~m["gold"].isin(excluded)].reset_index(drop=True)
    gold_dist = ev["gold"].value_counts()
    classes = [c for c in RELATIONS if c in set(ev["gold"])]          # классы с поддержкой в gold
    model_classes = sorted(set(ev["predicted"]) | set(classes))
    y, yp = ev["gold"].values, ev["predicted"].values

    acc = float((y == yp).mean())
    f1_gold = macro_f1(y, yp, classes)
    f1_all = macro_f1(y, yp, model_classes)

    ci = bootstrap_ci(y, yp, ev["map"].values, args.bootstrap, args.seed) if args.bootstrap else None
    pc = per_class_table(y, yp, model_classes)
    bl = baselines(ev, classes)

    # --- по картам ----------------------------------------------------------
    rows = []
    for name, g in ev.groupby("map"):
        keep = ev["map"] != name
        rows.append({"карта": name, "связей": len(g), "верно": int((g["gold"] == g["predicted"]).sum()),
                     "accuracy": float((g["gold"] == g["predicted"]).mean()),
                     "macro-F1 без этой карты": macro_f1(y[keep], yp[keep])})
    by_map = pd.DataFrame(rows).sort_values("accuracy", ascending=False)

    # --- матрица ошибок -------------------------------------------------------
    cm = pd.crosstab(pd.Categorical(ev["gold"], categories=classes),
                     pd.Categorical(ev["predicted"], categories=model_classes), dropna=False)
    cm.index.name, cm.columns.name = "gold \\ predicted", None

    # --- таблица ошибок -------------------------------------------------------
    keep_cols = [c for c in ["map", "u_text", "v_text", "gold", "predicted", "confidence",
                             "topo_depth_v", "topo_v_is_leaf", "comment"] if c in ev.columns]
    errors = ev.assign(correct=(y == yp))[keep_cols + ["correct"]]
    errors = errors.sort_values(["correct", "confidence"], ascending=[True, False])
    errors["confidence"] = errors["confidence"].round(2)

    # --- диагностика ошибок ---------------------------------------------------
    ev["is_leaf"] = ev["topo_v_is_leaf"].astype(float) > 0.5
    ev["ok"] = ev["gold"] == ev["predicted"]
    leaf_tab = (ev.groupby(["gold", "is_leaf"]).ok.agg(["sum", "count"]).reset_index()
                .rename(columns={"gold": "gold", "is_leaf": "потомок — лист", "sum": "верно", "count": "связей"}))
    leaf_tab["accuracy"] = leaf_tab["верно"] / leaf_tab["связей"]
    nl = ev[(~ev["is_leaf"]) & ev["gold"].isin(["has_property", "has_function", "causes"])]
    bins = [0, 0.5, 0.6, 0.7, 1.0001]
    ev["conf_bin"] = pd.cut(ev["confidence"], bins, right=False)
    conf_tab = ev.groupby("conf_bin", observed=True).ok.agg(["sum", "count"]).reset_index()
    conf_tab["conf_bin"] = conf_tab["conf_bin"].astype(str)
    conf_tab = conf_tab.rename(columns={"conf_bin": "уверенность", "sum": "верно", "count": "связей"})
    conf_tab["accuracy"] = conf_tab["верно"] / conf_tab["связей"]
    hi = ev["confidence"] >= 0.7
    train_cmp = None
    if args.train_csv and Path(args.train_csv).exists():
        tr = pd.read_csv(args.train_csv, encoding="utf-8-sig")
        a = tr.groupby("relation").topo_v_is_leaf.apply(lambda s: s.astype(float).mean())
        b = ev.groupby("gold").is_leaf.mean()
        train_cmp = pd.DataFrame({"class": classes,
                                  "доля листьев, обучение": [a.get(c, np.nan) for c in classes],
                                  "доля листьев, реальные карты": [b.get(c, np.nan) for c in classes],
                                  "связей в обучении": [int((tr["relation"] == c).sum()) for c in classes]})

    # --- вывод ------------------------------------------------------------------
    L = []
    P = L.append
    P(f"# Оценка на реальных картах: {cfg.run_id}\n")
    P(f"Конфиг: `{args.config}`, модель: `{cfg.classifier.options.get('model_path')}`, "
      f"карт: {ev['map'].nunique()}.\n")
    P("## Выборка\n")
    P(f"- Связей в таблице: {n_all}; пустой gold: {n_empty}; исключено как {excluded}: "
      f"{int(m['gold'].isin(excluded).sum())}; **в оценке: {len(ev)}**.")
    P("- Распределение gold: " + ", ".join(f"{k} {v}" for k, v in gold_dist.items()) + ".")
    P(f"- Классы в оценке: {', '.join(model_classes)} "
      f"(в gold нет: {', '.join(c for c in model_classes if c not in classes) or '—'}).\n")
    P("## Основные метрики\n")
    P(f"- accuracy: **{acc:.3f}** ({int((y == yp).sum())} из {len(y)})")
    P(f"- macro-F1 по классам gold ({len(classes)}): **{f1_gold:.3f}**  ← основная цифра, как в проекте")
    P(f"- macro-F1 по всем классам модели ({len(model_classes)}, precedes = 0): {f1_all:.3f}")
    if ci:
        P(f"\n95 % bootstrap-интервалы ({args.bootstrap} повторов, seed {args.seed}):\n")
        P(f"- по парам: macro-F1 [{ci['pairs']['f1'][0]:.3f}; {ci['pairs']['f1'][1]:.3f}], "
          f"accuracy [{ci['pairs']['acc'][0]:.3f}; {ci['pairs']['acc'][1]:.3f}]")
        P(f"- по картам (перевыбор карт целиком, карт {ev['map'].nunique()}): macro-F1 "
          f"[{ci['maps']['f1'][0]:.3f}; {ci['maps']['f1'][1]:.3f}], "
          f"accuracy [{ci['maps']['acc'][0]:.3f}; {ci['maps']['acc'][1]:.3f}]")
        P("\nИнтервал по парам занижен: связи внутри одной карты не независимы. "
          "Интервал по картам честнее, но при 9 картах и сам грубый.")
    P("\n## Правила-ориентиры\n")
    P(md_table(bl))
    P("\n## Метрики по классам\n")
    P(md_table(pc))
    P("\n## Матрица ошибок (строки — gold, столбцы — предсказание)\n")
    P(md_table(cm.reset_index(), "{}"))
    P("\n## По картам\n")
    P(md_table(by_map))
    P("\n«macro-F1 без этой карты» — macro-F1 на остальных картах: чем он выше базовой цифры, "
      "тем сильнее карта тянет результат вниз.\n")
    P("## Ошибки и листовость потомка\n")
    P(md_table(leaf_tab))
    P(f"\nНе-листовых связей has_property/has_function/causes: {len(nl)}, верно предсказано: "
      f"{int(nl['ok'].sum())}. Предсказания для них: "
      + ", ".join(f"{k} {v}" for k, v in nl['predicted'].value_counts().items()) + ".\n")
    if train_cmp is not None:
        P("Доля связей, у которых потомок — лист (признак topo_v_is_leaf), в обучающих и реальных картах:\n")
        P(md_table(train_cmp, "{:.2f}"))
        P("")
    P("## Уверенность модели и точность\n")
    P(md_table(conf_tab))
    P(f"\nПри уверенности ≥ 0.7: {int(hi.sum())} связей ({hi.mean():.0%}), accuracy {ev.loc[hi, 'ok'].mean():.3f}; "
      f"при меньшей: {int((~hi).sum())} связей, accuracy {ev.loc[~hi, 'ok'].mean():.3f}. "
      "Порог 0.7 выбран по виду таблицы, не подбирался — это описание, не настройка.\n")
    P("## Контроль воспроизводимости\n")
    for c in checks:
        P(f"- {c}")
    P(f"\nОшибок: {int((~errors['correct']).sum())}; полный список в `{args.out_prefix}_errors.csv`.")
    text = "\n".join(L) + "\n"

    out = Path(args.out_prefix)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".md").write_text(text, encoding="utf-8")
    errors.to_csv(f"{args.out_prefix}_errors.csv", index=False, encoding="utf-8-sig")
    cm.to_csv(f"{args.out_prefix}_confusion.csv", encoding="utf-8-sig")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
