"""Measures accuracy: does the model's SQL give the same data as the correct SQL?

python evaluate.py --basic              baseline (no extra help in the prompt)
python evaluate.py                      improved prompt
python evaluate.py --split final        final check, only at the very end
python evaluate.py --model shop-sql     a different model (day 6)
"""
import argparse
import json
from collections import Counter
from itertools import permutations
from pathlib import Path

from ask import MODEL, ask, run_sql


def normal(value):
    return round(value, 2) if isinstance(value, float) else value


def same_answer(expected, got):
    """Ignores row order, column names, column order and extra columns."""
    if len(expected) != len(got):
        return False
    if not expected:
        return True
    target = Counter(tuple(map(normal, row)) for row in expected)
    for picked in permutations(range(len(got[0])), len(expected[0])):
        if Counter(tuple(normal(row[i]) for i in picked) for row in got) == target:
            return True
    return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--split", default="dev", choices=["dev", "final"])
    parser.add_argument("--basic", action="store_true")
    args = parser.parse_args()

    text = (Path(__file__).parent / "questions.json").read_text(encoding="utf-8")
    cases = [c for c in json.loads(text) if c["split"] == args.split]
    correct = 0
    for case in cases:
        _, expected = run_sql(case["sql"])
        result = ask(case["question"], model=args.model, improved=not args.basic)
        ok = not result["error"] and same_answer(expected, result["rows"])
        correct += ok
        print("PASS" if ok else "FAIL", case["question"])
        if not ok:
            print("     model SQL:", result["sql"])
            print("     error:", result["error"] or "wrong data")
    print(f"\nAccuracy: {correct}/{len(cases)} = {100 * correct / len(cases):.0f}%")


if __name__ == "__main__":
    main()