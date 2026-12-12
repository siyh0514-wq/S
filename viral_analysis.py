"""Offline Instagram and YouTube viral analysis. Python 3.9+, standard library.
Usage: python viral_analysis.py metrics.csv --output report.json
       python viral_analysis.py --self-test
No scraping or platform login. Scores describe supplied data, not predicted reach.
"""
import argparse
import csv
import json
import math
import statistics
import unittest
from datetime import datetime, timezone
from pathlib import Path

COUNTS = ("views", "reach", "likes", "comments", "shares", "saves",
          "followers_gained", "subscribers_gained")
FORMATS = {"instagram": {"carousel", "reel", "image"}, "youtube": {"short", "video"}}
OPTIONAL_TEXT = ("url", "hook", "cover", "cta", "topic")
REQUIRED = ("platform", "account", "post_id", "format", "published_at", "observed_at", "source")


def parse_date(value):
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("Timestamps require timezone offsets")
    return stamp.astimezone(timezone.utc)


def nonnegative(row, key, integer=True):
    value = str(row.get(key) or "").strip()
    if value == "":
        # Accept numeric zero from direct callers as well as CSV strings.
        if row.get(key) == 0:
            return 0
        return None
    number = int(value) if integer else float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(key + " must be finite and nonnegative")
    return number


def ratio(numerator, denominator):
    return round(numerator / denominator, 6) if numerator is not None and denominator else None


def age_bucket(hours):
    for threshold in (24, 72, 168, 336, 720):
        if hours <= threshold:
            return threshold
    return None


def parse_row(raw):
    row = {key: str(raw.get(key) or "").strip() for key in REQUIRED}
    if not all(row.values()):
        raise ValueError("Missing required field")
    row["platform"] = row["platform"].lower()
    row["format"] = row["format"].lower()
    if row["format"] not in FORMATS.get(row["platform"], set()):
        raise ValueError("Unsupported platform/format")
    published = parse_date(row["published_at"])
    observed = parse_date(row["observed_at"])
    hours = (observed - published).total_seconds() / 3600
    if hours <= 0:
        raise ValueError("Observation must follow publication")
    row["age_hours"] = round(hours, 4)
    row["age_bucket_hours"] = age_bucket(hours)
    for key in COUNTS:
        row[key] = nonnegative(raw, key)
    for key in OPTIONAL_TEXT:
        row[key] = str(raw.get(key) or "").strip()
    for key in ("avg_watch_seconds", "duration_seconds"):
        row[key] = nonnegative(raw, key, integer=False)
    row["published_at"] = published.isoformat()
    row["observed_at"] = observed.isoformat()
    return row


def analyze(raw_rows, min_peers=5):
    if min_peers < 3:
        raise ValueError("Minimum peer count must be at least 3")
    parsed, errors = [], []
    for index, raw in enumerate(raw_rows, start=2):
        try:
            parsed.append(parse_row(raw))
        except (ValueError, TypeError, OverflowError) as exc:
            errors.append({"line": index, "error": str(exc)})
    # Retain the latest supplied observation per post, not duplicate snapshots.
    latest = {}
    for row in parsed:
        key = (row["platform"], row["account"], row["post_id"])
        if key not in latest or row["observed_at"] > latest[key]["observed_at"]:
            latest[key] = row
    rows = list(latest.values())
    for row in rows:
        denom = row["reach"] if row["platform"] == "instagram" else row["views"]
        row["rate_denominator"] = "reach" if row["platform"] == "instagram" else "views"
        row["rates"] = {key: ratio(row[key], denom) for key in
                        ("likes", "comments", "shares", "saves", "followers_gained", "subscribers_gained")}
        row["average_watch_fraction"] = ratio(row["avg_watch_seconds"], row["duration_seconds"])
        row["views_per_hour"] = ratio(row["views"], row["age_hours"])
        # Use reach for Instagram carousels/images and views for video formats.
        metric = "reach" if row["format"] in ("carousel", "image") else "views"
        row["comparison_metric"] = metric
        peers = [p[metric] for p in rows
                 if p is not row and p["platform"] == row["platform"]
                 and p["account"] == row["account"] and p["format"] == row["format"]
                 and row["age_bucket_hours"] is not None
                 and p["age_bucket_hours"] == row["age_bucket_hours"]
                 and p["published_at"] < row["published_at"]
                 and p[metric] is not None]
        row["peer_count"] = len(peers)
        baseline = statistics.median(peers) if len(peers) >= min_peers else None
        row["baseline_median"] = baseline
        row["relative_multiple"] = ratio(row[metric], baseline)
        row["comparison_status"] = ("computed" if row["relative_multiple"] is not None else
                                    "insufficient_data_or_zero_baseline")
    return {"posts": rows, "errors": errors, "valid_observations": len(parsed),
            "distinct_posts": len(rows), "minimum_peers": min_peers,
            "method": "Within-account, same platform and format, previous posts in the same observation-age bucket (24/72/168/336/720 hours). Relative multiple = selected metric / peer median. Older posts outside buckets are not scored. Rates are fractions, not percentages. Missing values remain null. Observational comparisons do not establish causation."}


class Tests(unittest.TestCase):
    def row(self, day, views):
        return {"platform":"youtube", "account":"demo", "format":"short",
                "post_id":str(day), "published_at":f"2026-01-{day:02d}T00:00:00Z",
                "observed_at":f"2026-01-{day:02d}T12:00:00Z",
                "source":"synthetic_test_only", "views":str(views)}
    def test_baseline(self):
        rows = [self.row(i, 100) for i in range(1,6)] + [self.row(6, 300)]
        result = analyze(rows)["posts"][-1]
        self.assertEqual(result["relative_multiple"], 3.0)
        self.assertEqual(result["peer_count"], 5)
        self.assertIsNone(result["rates"]["saves"])
    def test_insufficient(self):
        self.assertIsNone(analyze([self.row(1, 0)])["posts"][0]["relative_multiple"])
    def test_invalid(self):
        self.assertEqual(len(analyze([{}])["errors"]), 1)
    def test_duplicate(self):
        self.assertEqual(analyze([self.row(1,10), self.row(1,20)])["distinct_posts"], 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", nargs="?")
    parser.add_argument("--output")
    parser.add_argument("--min-peers", type=int, default=5)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        outcome = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
        return 0 if outcome.wasSuccessful() else 1
    if not args.csv_file:
        parser.error("CSV input required")
    try:
        with open(args.csv_file, encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source)
            if not set(REQUIRED).issubset(reader.fieldnames or []):
                raise ValueError("CSV missing required headers: " + ", ".join(REQUIRED))
            report = analyze(reader, args.min_peers)
        output = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
        if args.output:
            # Never overwrite an existing report or source file.
            with Path(args.output).open("x", encoding="utf-8") as dest:
                dest.write(output + "\n")
        else:
            print(output)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Error: {exc}\n")
    return 0 if not report["errors"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
