"""
Проверка модели на четырёх синтетических картах (scripts/generate_synthetic_maps.py).

Карты строятся из микро-онтологии со известными типами связей (атрибут
GOLD_RELATION). Скрипт генерирует их во временную папку, прогоняет через
тот же путь, что и scripts/labeling.py (parser -> pairing -> features ->
classifier) и печатает: число верно определённых связей, правило-ориентир
«всегда has_part», macro-F1 и — отдельно — сколько пар карт дословно
(без учёта регистра) встречается в обучающей таблице, и как модель работает
на остальных.

Запуск (из корня проекта):
    python scripts/eval_synthetic_maps.py
    python scripts/eval_synthetic_maps.py --config configs/experiments/exp_tfidf.yaml \\
        --train-csv data/labeled/annotations_v1.csv

Для обучающей таблицы нужны колонки u_text, v_text, relation. Связи
associated_with исключаются из оценки (exclude_from_primary).
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd
from sklearn.metrics import f1_score

import mindmap2kg  # noqa: F401
from mindmap2kg.core.config import load_config, load_taxonomy

sys.path.insert(0, str(Path(__file__).parent))
import eval_real_maps as E            # noqa: E402
from extract_labeled_pairs import map_to_pairs   # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="configs/experiments/exp_maps.yaml")
    ap.add_argument("--train-csv", default="data/labeled/maps_llm.csv")
    args = ap.parse_args()

    cfg = load_config(args.config)
    tax = load_taxonomy(cfg.taxonomy)
    excluded = tax.get("evaluation", {}).get("exclude_from_primary", [])

    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, str(Path(__file__).parent / "generate_synthetic_maps.py"),
                        "--out-dir", tmp], check=True, capture_output=True)
        maps = sorted(Path(tmp).glob("*.mm"))
        pred = E.predict_all(Path(tmp), cfg, tax)
        parts = []
        for f in maps:
            g = map_to_pairs(f, "synthetic")[["u_id", "v_id", "relation"]]
            parts.append(pred[pred["map"] == f.name].merge(g, on=["u_id", "v_id"]))
    d = pd.concat(parts, ignore_index=True)
    n_all = len(d)
    d = d[~d["relation"].isin(excluded)].reset_index(drop=True)
    d["ok"] = d["relation"] == d["predicted"]
    labels = sorted(set(d["relation"]))

    print(f"Конфиг: {args.config}")
    print(f"Карт: {len(maps)}; рёбер: {n_all}; в активных классах: {len(d)}")
    print("Распределение gold: " + ", ".join(f"{k} {v}" for k, v in d['relation'].value_counts().items()))
    print(f"Верно: {int(d['ok'].sum())} из {len(d)} ({d['ok'].mean():.1%})")
    top = d["relation"].value_counts().index[0]
    print(f"Правило «всегда {top}»: {int((d['relation'] == top).sum())} из {len(d)} "
          f"({(d['relation'] == top).mean():.1%})")
    print(f"macro-F1 по классам gold ({len(labels)}): "
          f"{f1_score(d['relation'], d['predicted'], labels=labels, average='macro', zero_division=0):.3f}")
    print("По классам (верно/всего): "
          + ", ".join(f"{k} {int(g['ok'].sum())}/{len(g)}" for k, g in d.groupby('relation')))

    if args.train_csv and Path(args.train_csv).exists():
        tr = pd.read_csv(args.train_csv, encoding="utf-8-sig")
        norm = lambda s: s.astype(str).str.strip().str.lower()   # noqa: E731
        seen = set(zip(norm(tr["u_text"]), norm(tr["v_text"])))
        d["in_train"] = [(a, b) in seen for a, b in zip(norm(d["u_text"]), norm(d["v_text"]))]
        a, b = d[d["in_train"]], d[~d["in_train"]]
        print(f"\nПар, дословно встречающихся в {Path(args.train_csv).name}: {len(a)} из {len(d)}; "
              f"верно среди них {int(a['ok'].sum())}")
        print(f"Остальные пары: верно {int(b['ok'].sum())} из {len(b)} ({b['ok'].mean():.1%})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
