"""
Execution accuracy (part 🅳): does the predicted query return the same rows as the gold query?

We compare RESULTS, not SQL text: "SELECT COUNT(*) FROM students" and
"SELECT COUNT(student_id) FROM students" are different text but the same answer.
"""
import sqlglot
from sqlglot import exp


def is_syntax_valid(sql):
    """Returns True when sql parses cleanly as a single SQLite statement."""
    if not sql or not sql.strip():
        return False
    try:
        statements = [s for s in sqlglot.parse(sql.strip().rstrip(";"), read="sqlite") if s is not None]
    except sqlglot.errors.SqlglotError:
        return False
    return len(statements) == 1 and not isinstance(statements[0], exp.Command)


def clean_row(row):
    # 2.5800001 and 2.58 are the same answer; SQLite float sums often differ in the last digits
    return tuple(round(v, 2) if isinstance(v, float) else v for v in row)


def results_match(pred_rows, gold_rows, ordered=False):
    pred = [clean_row(r) for r in pred_rows]
    gold = [clean_row(r) for r in gold_rows]
    if ordered:
        return pred == gold
    # order does not matter, but duplicates do: we sort instead of using set(),
    # so [1, 1] and [1] stay different. key=repr lets us sort rows that mix None, numbers and text.
    return sorted(pred, key=repr) == sorted(gold, key=repr)


def has_order_by(sql):
    # only an ORDER BY on the outer query decides the order of the result;
    # one inside a sub-query (e.g. "IN (SELECT ... ORDER BY ... LIMIT 1)") does not
    try:
        tree = sqlglot.parse_one(sql, read="sqlite")
    except sqlglot.errors.SqlglotError:
        return False
    return tree.args.get("order") is not None
