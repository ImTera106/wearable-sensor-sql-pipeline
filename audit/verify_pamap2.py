"""Read-only audit. Run from the project root with .venv/bin/python -B."""
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/Protocol"
PROCESSED = ROOT / "data/processed"
LOCATIONS = ("hand", "chest", "ankle")
COLUMNS = ["timestamp", "activity_id", "heart_rate"]
for location in LOCATIONS:
    COLUMNS += [f"{location}_temperature"]
    COLUMNS += [
        f"{location}_{quantity}_{axis}"
        for quantity in ("accel_16g", "accel_6g", "gyroscope", "magnetometer")
        for axis in "xyz"
    ]
    COLUMNS += [f"{location}_orientation_{i}" for i in range(1, 5)]
METADATA = ["subject_id", "recording_id", "sample_index"]
AXES = {"hand": [4, 5, 6], "chest": [21, 22, 23], "ankle": [38, 39, 40]}
COUNT_COLUMNS = ["raw_samples", "hr_samples", *(f"{s}_accel_samples" for s in LOCATIONS)]
THRESHOLDS = [1, 2, 5, 10, 25, 50, 51, 100, 200]
ACTUAL = pd.read_csv(PROCESSED / "sensor_windows_1s.csv", float_precision="round_trip")


def verify_readings(path, stream, subject):
    """Verify all 57 tokens in source order after the documented NULL substitution."""
    mismatches = 0
    first_mismatch = None
    for index, row in enumerate(path.open("rb"), 1):
        tokens = row.split()
        assert len(tokens) == 54, (path, index)
        expected = b",".join(tokens).replace(b"NaN", rb"\N")
        expected += f",{subject},protocol_{subject},{index}".encode()
        if stream.readline().rstrip(b"\r\n") != expected:
            mismatches += 1
            if first_mismatch is None:
                first_mismatch = index
    return index, mismatches, first_mismatch


def reconstruct(path, subject, offset):
    columns = [0, 1, 2, *sum(AXES.values(), [])]
    raw = pd.read_csv(
        path, sep=r"\s+", header=None, usecols=columns, dtype={0: str},
        float_precision="round_trip",
    )
    # Assert the centisecond lattice before converting text to integers.
    parts = raw[0].str.extract(r"^(\d+)(?:\.(\d{1,2}))?$")
    assert not parts[0].isna().any(), path
    ticks = parts[0].astype(int) * 100 + parts[1].fillna("").str.ljust(2, "0").astype(int)
    delta = ticks.diff()
    activity = raw[1]
    new_label = activity.ne(activity.shift())
    labeled = activity.ne(0)
    continuous_label = ~new_label & labeled
    breaks = new_label | delta.lt(0) | delta.gt(50)
    data = pd.DataFrame({
        "segment_id": (breaks & labeled).cumsum() + offset,
        "window_start_sec": ticks // 100,
        "activity_id": activity,
        "timestamp": ticks / 100,
        "heart_rate": raw[2].where(np.isfinite(raw[2])),
        "tick": ticks,
    })
    patterns = {}
    for location, axes in AXES.items():
        xyz = raw[axes].to_numpy()
        finite_axes = np.isfinite(xyz).sum(axis=1)
        patterns[location] = dict(Counter(finite_axes[labeled].tolist()))
        data[location] = np.sqrt(np.square(np.where(np.isfinite(xyz), xyz, np.nan)).sum(axis=1))
    aggregation = {
        "activity_id": ("activity_id", "first"),
        "first_timestamp_sec": ("timestamp", "min"),
        "last_timestamp_sec": ("timestamp", "max"),
        "raw_samples": ("timestamp", "size"),
        "hr_samples": ("heart_rate", "count"),
        "mean_hr_bpm": ("heart_rate", "mean"),
        "first_tick": ("tick", "min"),
        "last_tick": ("tick", "max"),
    }
    for s in LOCATIONS:
        aggregation[f"{s}_accel_samples"] = (s, "count")
        aggregation[f"{s}_accel_magnitude_mean_m_s2"] = (s, "mean")
        aggregation[f"{s}_accel_magnitude_sd_m_s2"] = (s, "std")  # Pandas ddof=1
    groups = data[labeled].groupby(["segment_id", "window_start_sec"], sort=False)
    windows = groups.agg(**aggregation).reset_index()
    assert groups.activity_id.nunique().eq(1).all()
    first = windows.pop("first_tick")
    last = windows.pop("last_tick")
    window_start = windows.window_start_sec * 100
    boundary_trim = (first - window_start) + (window_start + 99 - last)
    internal_missing = last - first + 1 - windows.raw_samples
    assert (boundary_trim + internal_missing == 100 - windows.raw_samples).all()
    windows["subject_id"] = subject
    windows["recording_id"] = f"protocol_{subject}"
    windows["window_end_sec"] = windows.window_start_sec + 1
    windows = windows[[
        "subject_id", "recording_id", "activity_id", "segment_id",
        "window_start_sec", "window_end_sec", "first_timestamp_sec", "last_timestamp_sec",
        "raw_samples", "hr_samples", "mean_hr_bpm",
        *(f"{s}_accel_{suffix}" for s in LOCATIONS
          for suffix in ("samples", "magnitude_mean_m_s2", "magnitude_sd_m_s2")),
    ]]
    next_tick = ticks.shift(-1)
    gap_only = continuous_label & delta.gt(50)
    gap_ticks = set(ticks[gap_only]) | set(ticks.shift()[gap_only])
    assert not delta.le(0).any(), "Check duplicate or backward timestamps before interpreting coverage"
    edge_gap = (boundary_trim.gt(0) &
                (first.isin(gap_ticks) | last.isin(gap_ticks)))
    not_first = windows.segment_id.duplicated()
    not_last = windows.segment_id.duplicated(keep="last")
    edge_clip = (first - window_start).gt(0) & ~not_first | (
        window_start + 99 - last).gt(0) & ~not_last
    assert not (boundary_trim.gt(0) & ~edge_clip & ~edge_gap).any() or delta.gt(1).any()
    detail = pd.DataFrame({
        "boundary_ticks_missing": boundary_trim,
        "interior_ticks_missing": internal_missing,
        "segment_edge": edge_clip,
        "same_label_large_gap_edge": edge_gap,
    })
    checks = {
        "raw": len(raw), "activity_0": int((~labeled).sum()), "labeled": int(labeled.sum()),
        "windows": len(windows), "segments": int((breaks & labeled).sum()),
        "valid_axes_histograms_on_labeled_rows": patterns,
        "labeled_integer_timestamp_rows": int((labeled & ticks.mod(100).eq(0)).sum()),
        "timestamp_delta_ticks": dict(Counter(delta.dropna().astype(int).tolist())),
        "same_label_delta_ticks": dict(Counter(delta[continuous_label].astype(int).tolist())),
        "gap_splits_by_threshold_ticks": {t: int((continuous_label & delta.gt(t)).sum()) for t in THRESHOLDS},
        "labeled_samples_by_activity": dict(Counter(activity[labeled].tolist())),
        "next_tick_after_recording": str(next_tick.iloc[-1]),
    }
    return windows, detail, checks


def main():
    parts, details, subjects = [], [], {}
    offset = 0
    with (PROCESSED / "sensor_readings.csv").open("rb") as stream:
        assert stream.readline().decode().strip().split(",") == COLUMNS + METADATA
        assert sorted(RAW.glob("subject*.dat")) == [
            RAW / f"subject{i}.dat" for i in range(101, 110)
        ]
        for subject in range(101, 110):
            path = RAW / f"subject{subject}.dat"
            count, mismatches, first = verify_readings(path, stream, subject)
            windows, detail, checks = reconstruct(path, subject, offset)
            assert count == checks["raw"]
            offset = int(windows.segment_id.iloc[-1])
            parts.append(windows)
            details.append(detail)
            subjects[subject] = checks | {"readings_mismatches": mismatches, "first_mismatch_line": first}
        assert not stream.readline(), "Extra processed sample rows"
    expected = pd.concat(parts, ignore_index=True)
    detail = pd.concat(details, ignore_index=True)
    assert list(expected) == list(ACTUAL)
    assert len(expected) == len(ACTUAL)
    comparison = {}
    for column in expected:
        a, b = expected[column], ACTUAL[column]
        rounded = column == "mean_hr_bpm" or "_magnitude_" in column
        if rounded:
            difference = (a - b).abs()
            mismatch = (a.isna() != b.isna()) | difference.gt(0.50001e-6)
            comparison[column] = {
                "max_absolute_difference": float(difference.max()),
                "blank_both": int((a.isna() & b.isna()).sum()),
                "mismatches": int(mismatch.sum()),
            }
        else:
            comparison[column] = {"mismatches": int(a.ne(b).sum())}
    incomplete = expected.raw_samples.lt(100)
    ratios = {}
    for c in COUNT_COLUMNS[1:]:
        counts = expected[c]
        ratios[c] = {
            "valid_total": int(counts.sum()),
            "windows_below_raw": int(counts.lt(expected.raw_samples).sum()),
            "quantiles_min_p01_p25_median_p75_p99_max": counts.quantile(
                [0, .01, .25, .5, .75, .99, 1]).tolist(),
        }
    summaries = {
        "subjects": subjects,
        "total_windows": len(expected),
        "total_labeled_rows": int(expected.raw_samples.sum()),
        "incomplete": int(incomplete.sum()),
        "incomplete_percentage": 100 * float(incomplete.mean()),
        "incomplete_causes": detail[incomplete].assign(
            has_boundary_shortfall=lambda d: d.boundary_ticks_missing.gt(0),
            has_interior_shortfall=lambda d: d.interior_ticks_missing.gt(0),
        ).groupby(["segment_edge", "same_label_large_gap_edge",
                   "has_boundary_shortfall", "has_interior_shortfall"]).size()
        .rename("count").reset_index().to_dict("records"),
        "count_histograms": {c: dict(sorted(Counter(expected[c].tolist()).items()))
                             for c in COUNT_COLUMNS},
        "valid_count_summary": ratios,
        "same_recording_second_multiple_segments": int(expected.duplicated(
            ["recording_id", "window_start_sec"], keep=False).sum()),
        "duplicate_window_keys": int(expected.duplicated(
            ["recording_id", "segment_id", "window_start_sec"]).sum()),
        "examples": {
            n: pd.concat([expected, detail], axis=1).loc[expected.raw_samples.eq(n)].head(3)
            .to_dict("records") for n in (11, 98, 100)
        },
        "last_window": expected.iloc[-1].to_dict(),
        "interior_shortfall_examples": pd.concat([expected, detail], axis=1).loc[
            detail.interior_ticks_missing.gt(0)
        ].head(3).to_dict("records"),
        "comparison": comparison,
    }
    print(json.dumps(summaries, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
