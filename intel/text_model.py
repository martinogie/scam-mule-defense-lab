"""The small text model for scam types, and the final scoring against Martins' labels.

How it works, in plain words:

1. Training data: the CFPB stories the keyword rules could label (not "unknown"), with each
   campaign template counted once and Martins' 200 labelled stories left out, so the test is
   never seen in training. At most CAP_PER_TYPE stories per type, so common types (fees,
   stolen cards) don't drown out rare ones (romance).
2. The model: TF-IDF (each word and word pair weighted by how distinctive it is) and logistic
   regression (one score per scam type; the highest wins). Three regularisation strengths are
   tried; Martins' 50 tuning labels pick one. The 150 test labels are used once, at the end.
3. Scoring, for the keyword rules and the model side by side:
   - overall accuracy from the 38 random test stories only (the only ones that look like the
     data as a whole), with a 95% range because 38 is a small sample;
   - accuracy for "sure" and "unsure" labels separately;
   - per-type precision and recall on all 150 test stories (the balanced ones cover every type);
   - a confusion table, and how well the rules spot mule recruitment.

Outputs: docs/classifier_results.md (numbers only, committed), and data/models/ and
data/reports/ (git-ignored). Training is heavy work: it respects the quiet windows.

Run it:  uv run python -m intel.text_model
"""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from intel import cfpb, labelling
from intel.download import DATA_DIR
from intel.labels import Label, read_labels
from intel.rules import UNKNOWN, classify
from scamsim.schedule_guard import run_heavy_job

CAP_PER_TYPE = 10_000
C_VALUES = (0.3, 1.0, 3.0)
SEED = 20261129
REPORT_FILE = Path(__file__).resolve().parents[1] / "docs" / "classifier_results.md"
_MASKS = re.compile(r"X{2,}|\{\$[\d.,]+\}")  # the CFPB's XXXX masks and {$1,234.00} amounts


def normalise(text: str) -> str:
    """Lower case, with the CFPB's masks replaced by placeholder words the model can use."""
    return _MASKS.sub(
        lambda m: " amount " if m.group(0).startswith("{") else " masked ", text
    ).lower()


def training_set(
    rows: Sequence[dict[str, str]],
    guesses: dict[str, str],
    exclude: set[str],
    cap: int = CAP_PER_TYPE,
    seed: int = SEED,
) -> tuple[list[str], list[str]]:
    """Distinct stories (templates once) the rules labelled, minus the hand-labelled ones."""
    by_type: dict[str, list[str]] = {}
    for r in labelling.distinct_stories(rows):
        guess = guesses.get(r["complaint_id"], UNKNOWN)
        if r["complaint_id"] in exclude or guess == UNKNOWN:
            continue
        by_type.setdefault(guess, []).append(r["narrative"])
    rng = random.Random(seed)  # noqa: S311 - sampling, not security
    texts, types = [], []
    for scam_type in sorted(by_type):
        stories = by_type[scam_type]
        chosen = rng.sample(stories, cap) if len(stories) > cap else stories
        texts += chosen
        types += [scam_type] * len(chosen)
    return texts, types


def build_model(c: float) -> Pipeline:
    return Pipeline(
        [
            (
                "tfidf",
                TfidfVectorizer(
                    preprocessor=normalise,
                    ngram_range=(1, 2),
                    min_df=3,
                    max_df=0.5,
                    max_features=100_000,
                    sublinear_tf=True,
                ),
            ),
            ("logreg", LogisticRegression(C=c, class_weight="balanced", max_iter=2000)),
        ]
    )


def wilson(correct: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% range for a share measured on n items (Wilson interval: honest for small samples)."""
    if n == 0:
        return (0.0, 0.0)
    p = correct / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centre - half), min(1.0, centre + half))


@dataclass(frozen=True)
class Scored:
    label: Label
    predicted: str


def _accuracy(items: Sequence[Scored]) -> dict[str, Any]:
    correct = sum(s.predicted == s.label.scam_type for s in items)
    low, high = wilson(correct, len(items))
    return {
        "n": len(items),
        "correct": correct,
        "accuracy": round(correct / len(items), 4) if items else None,
        "range_95": [round(low, 4), round(high, 4)],
    }


def evaluate(items: Sequence[Scored]) -> dict[str, Any]:
    """Every score for one system (rules or model) on the hand labels."""
    test = [s for s in items if s.label.split == "test"]
    random_test = [s for s in test if s.label.group == "random"]
    out: dict[str, Any] = {
        "overall_random_test": _accuracy(random_test),
        "random_test_by_confidence": {
            c: _accuracy([s for s in random_test if s.label.confidence == c])
            for c in ("sure", "unsure")
        },
        "all_test": _accuracy(test),
        "all_test_by_confidence": {
            c: _accuracy([s for s in test if s.label.confidence == c]) for c in ("sure", "unsure")
        },
        "coverage": round(sum(s.predicted != UNKNOWN for s in test) / len(test), 4)
        if test
        else None,
    }
    per_type = {}
    for t in sorted({s.label.scam_type for s in test} | {s.predicted for s in test} - {UNKNOWN}):
        tp = sum(s.predicted == t and s.label.scam_type == t for s in test)
        predicted = sum(s.predicted == t for s in test)
        actual = sum(s.label.scam_type == t for s in test)
        precision = tp / predicted if predicted else 0.0
        recall = tp / actual if actual else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_type[t] = {
            "support": actual,
            "precision": round(precision, 3),
            "recall": round(recall, 3),
            "f1": round(f1, 3),
        }
    out["per_type_all_test"] = per_type
    confusion: dict[str, dict[str, int]] = {}
    for s in test:
        confusion.setdefault(s.label.scam_type, Counter())[s.predicted] += 1
    out["confusion_all_test"] = {k: dict(v) for k, v in sorted(confusion.items())}
    return out


def mule_scores(labels: Sequence[Label], flagged: dict[str, bool]) -> dict[str, Any]:
    """How well the rules' mule_recruitment flag matches Martins' yes/no (test labels)."""
    test = [lab for lab in labels if lab.split == "test"]
    tp = sum(flagged[lab.complaint_id] and lab.mule_recruitment == "yes" for lab in test)
    fp = sum(flagged[lab.complaint_id] and lab.mule_recruitment == "no" for lab in test)
    fn = sum(not flagged[lab.complaint_id] and lab.mule_recruitment == "yes" for lab in test)
    return {
        "labelled_yes": tp + fn,
        "flagged": tp + fp,
        "true_positives": tp,
        "precision": round(tp / (tp + fp), 3) if tp + fp else None,
        "recall": round(tp / (tp + fn), 3) if tp + fn else None,
    }


ACCURACY_ROWS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("**Overall (38 random test stories)**", ("overall_random_test",)),
    ("Random test, sure labels", ("random_test_by_confidence", "sure")),
    ("Random test, unsure labels", ("random_test_by_confidence", "unsure")),
    ("All 150 test stories (balanced; not representative)", ("all_test",)),
    ("All test, sure labels", ("all_test_by_confidence", "sure")),
    ("All test, unsure labels", ("all_test_by_confidence", "unsure")),
)


def _pick(block: dict[str, Any], path: tuple[str, ...]) -> dict[str, Any]:
    for key in path:
        block = block[key]
    return block


def render_report(results: dict[str, Any]) -> str:
    """docs/classifier_results.md: numbers only (no story text)."""
    r, m = results["rules"], results["model"]
    lab, train = results["labels"], results["training"]

    def acc(block: dict[str, Any]) -> str:
        if block["accuracy"] is None:
            return "n/a (0 stories)"
        lo, hi = block["range_95"]
        count = f"{block['correct']}/{block['n']}"
        return f"{block['accuracy']:.0%} ({count}; 95% range {lo:.0%}-{hi:.0%})"

    lines = [
        "# Scam-type classifier: results on Martins' labels",
        "",
        f"Run {results['run_at']}. Labels: 200 hand-labelled CFPB stories"
        f" ({lab['sure']} sure, {lab['unsure']} unsure); 50 for tuning, 150 for this one final"
        " test. Overall accuracy comes only from the 38 random test stories, the only ones that"
        " look like the data as a whole; the 112 balanced ones cover every scam type for the"
        " per-type scores.",
        "",
        f"Model: TF-IDF + logistic regression, trained on {train['stories']:,} stories the keyword"
        " rules could label (templates counted once, the 200 labelled stories left out, at most"
        f" {train['cap_per_type']:,} per type). Regularisation C = {results['chosen_c']}"
        f" (picked on the tuning labels: {results['tuning_accuracy_by_c']}).",
        "",
        "## Accuracy",
        "",
        "| | Keyword rules | Text model |",
        "|---|---|---|",
    ]
    for title, path in ACCURACY_ROWS:
        lines.append(f"| {title} | {acc(_pick(r, path))} | {acc(_pick(m, path))} |")
    lines += [
        f'| Share of test stories given a type (not "unknown") | {r["coverage"]:.0%}'
        f" | {m['coverage']:.0%} |",
        "",
        "## Per scam type (all 150 test stories)",
        "",
        "| Scam type | Stories | Rules precision | Rules recall | Model precision | Model recall |",
        "|---|---|---|---|---|---|",
    ]
    for t in sorted(set(r["per_type_all_test"]) | set(m["per_type_all_test"])):
        a, b = r["per_type_all_test"].get(t, {}), m["per_type_all_test"].get(t, {})
        support = a.get("support", b.get("support", 0))
        lines.append(
            f"| `{t}` | {support} | {a.get('precision', 0):.2f} | {a.get('recall', 0):.2f} |"
            f" {b.get('precision', 0):.2f} | {b.get('recall', 0):.2f} |"
        )
    mule = results["mule_rules"]
    lines += [
        "",
        "## Mule recruitment flag (keyword rules, test stories)",
        "",
        f"Labelled yes: {mule['labelled_yes']}; flagged by the rules: {mule['flagged']};"
        f" correct flags: {mule['true_positives']}; precision {mule['precision']};"
        f" recall {mule['recall']}.",
        "",
        "## Model confusion table (all 150 test stories: rows = Martins' label, columns = model)",
        "",
    ]
    types = sorted(
        {t for row in m["confusion_all_test"].values() for t in row} | set(m["confusion_all_test"])
    )
    lines.append("| label \\ model | " + " | ".join(f"`{t}`" for t in types) + " |")
    lines.append("|---" * (len(types) + 1) + "|")
    for true in sorted(m["confusion_all_test"]):
        row = m["confusion_all_test"][true]
        lines.append(f"| `{true}` | " + " | ".join(str(row.get(t, "")) for t in types) + " |")
    lines += [
        "",
        "Limits: 150 test labels from one labeller; CFPB stories are complaints, not all"
        " scams (ADR 0005). The ranges above show how uncertain small counts are.",
        "",
    ]
    return "\n".join(lines)


def run(data_dir: Path = DATA_DIR, report: Path = REPORT_FILE) -> dict[str, Any]:
    labels = read_labels(data_dir)
    labelled = {lab.complaint_id for lab in labels}
    clean_file = data_dir / cfpb.CLEAN_DIR / cfpb.CLEAN_FILE
    rows = labelling.read_clean(clean_file)
    guesses = labelling.rule_guesses(clean_file, rows)
    texts, types = training_set(rows, guesses, labelled)

    story = {r["complaint_id"]: r["narrative"] for r in rows if r["complaint_id"] in labelled}
    tuning = [lab for lab in labels if lab.split == "tuning"]
    tuning_scores, models = {}, {}
    for c in C_VALUES:
        model = build_model(c).fit(texts, types)
        predicted = model.predict([story[lab.complaint_id] for lab in tuning])
        tuning_scores[str(c)] = round(
            sum(p == lab.scam_type for p, lab in zip(predicted, tuning, strict=True)) / len(tuning),
            4,
        )
        models[c] = model
    chosen = max(
        C_VALUES, key=lambda c: (tuning_scores[str(c)], -abs(math.log(c)))
    )  # ties: closest to C=1
    model = models[chosen]

    model_pred = dict(zip(labelled, model.predict([story[cid] for cid in labelled]), strict=True))
    rule_guess = {cid: classify(story[cid]) for cid in labelled}
    results: dict[str, Any] = {
        "run_at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "labels": {
            "total": len(labels),
            "sure": sum(lab.confidence == "sure" for lab in labels),
            "unsure": sum(lab.confidence == "unsure" for lab in labels),
        },
        "training": {
            "stories": len(texts),
            "by_type": dict(Counter(types)),
            "cap_per_type": CAP_PER_TYPE,
        },
        "tuning_accuracy_by_c": tuning_scores,
        "chosen_c": chosen,
        "rules": evaluate([Scored(lab, rule_guess[lab.complaint_id].scam_type) for lab in labels]),
        "model": evaluate([Scored(lab, str(model_pred[lab.complaint_id])) for lab in labels]),
        "mule_rules": mule_scores(
            labels, {cid: g.mule_recruitment for cid, g in rule_guess.items()}
        ),
    }
    (data_dir / "models").mkdir(parents=True, exist_ok=True)
    joblib.dump(model, data_dir / "models" / "scam_type_text_model.joblib")
    (data_dir / "reports").mkdir(parents=True, exist_ok=True)
    (data_dir / "reports" / "classifier_step7.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8"
    )
    report.write_text(render_report(results), encoding="utf-8", newline="\n")
    return results


def main(argv: Sequence[str] | None = None, now: datetime | None = None) -> int:
    parser = argparse.ArgumentParser(description="Train the scam-type text model and score it.")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    args = parser.parse_args(argv)

    def work() -> None:
        r = run(args.data_dir)
        print(
            f"Overall (random test): rules {r['rules']['overall_random_test']['accuracy']}, "
            f"model {r['model']['overall_random_test']['accuracy']}. Report: {REPORT_FILE}"
        )

    return run_heavy_job("Text model training", work, now)


if __name__ == "__main__":  # pragma: no cover - thin command-line wrapper
    sys.exit(main())
