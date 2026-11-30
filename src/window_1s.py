"""Summarize PAMAP2 Protocol sensor readings in non-overlapping 1-second windows.

Run from your project root:
    python src/window_1s.py

Reads input_csv and writes output_csv from the windowing section of config.yaml.
Paths are relative to config.yaml. Set overwrite to allow atomic replacement.

A 'window' is [whole second, next whole second) within a continuous
recording/activity segment. Break activity segments on activity changes,
recording changes, backward timestamps, or timestamp gaps > MAX_GAP_SECONDS.

The output features are descriptive. Acceleration magnitude includes gravity.
This script does not interpolate missing heart-rate or acceleration readings.
"""

import csv
import math
import os
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_FLOOR
from pathlib import Path
from tempfile import NamedTemporaryFile

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MAX_GAP_SECONDS = Decimal("0.5")  # Treat a long break as a new continuous activity segment.
LOCATIONS = ("hand", "chest", "ankle")


@dataclass
class RunningStats:
    """Numerically stable online mean and sample SD; constant memory."""
    count: int = 0
    mean: float = 0.0
    m2: float = 0.0

    def add(self, x: float) -> None:
        self.count += 1
        delta = x - self.mean 
        self.mean += delta / self.count
        self.m2 += delta * (x - self.mean)

    def mean_or_blank(self):
        return f"{self.mean:.6f}" if self.count else ""

    def sd_or_blank(self):
        return f"{math.sqrt(max(0.0, self.m2 / (self.count - 1))):.6f}" if self.count >= 2 else ""


def parse_number(value: str):
    """Treat missing/null markers as missing without creating fake zeros."""
    if value is None or value.strip().lower() in ("", r"\n", "nan", "null"):
        return None
    result = float(value)
    return result if math.isfinite(result) else None


FIELDS = [
    "subject_id", "recording_id", "activity_id", "segment_id",
    "window_start_sec", "window_end_sec", "first_timestamp_sec", "last_timestamp_sec",
    "raw_samples", "hr_samples", "mean_hr_bpm",
]
for location in LOCATIONS:
    FIELDS += [
        f"{location}_accel_samples",
        f"{location}_accel_magnitude_mean",
        f"{location}_accel_magnitude_sd",
    ]


def make_window(subject_id, recording_id, activity_id, segment_id, second):
    return {
        "subject_id": subject_id, "recording_id": recording_id,
        "activity_id": activity_id, "segment_id": segment_id,
        "second": second, "first_timestamp_sec": None,
        "last_timestamp_sec": None, "raw_samples": 0,
        "hr": RunningStats(),
        "accel": {location: RunningStats() for location in LOCATIONS},
    }


def add_sample(window, row, timestamp):
    window["raw_samples"] += 1
    if window["first_timestamp_sec"] is None:
        window["first_timestamp_sec"] = timestamp
    window["last_timestamp_sec"] = timestamp

    hr = parse_number(row["heart_rate"])
    if hr is not None:
        window["hr"].add(hr)

    for location in LOCATIONS:
        values = [
            parse_number(row[f"{location}_accel_16g_{axis}"])
            for axis in "xyz"
        ]
        # Do not throw away the entire row when one sensor is incomplete.
        if all(value is not None for value in values):
            window["accel"][location].add(math.hypot(*values))


def write_window(writer, window):
    hr = window["hr"]
    second = window["second"]
    values = [
        window["subject_id"], window["recording_id"], window["activity_id"],
        window["segment_id"], second, second + 1,
        window["first_timestamp_sec"], window["last_timestamp_sec"],
        window["raw_samples"], hr.count, hr.mean_or_blank(),
    ]
    for location in LOCATIONS:
        stats = window["accel"][location]
        values.extend((stats.count, stats.mean_or_blank(), stats.sd_or_blank()))
    writer.writerow(values)


def summarize(source, destination):
    reader = csv.DictReader(source, strict=True)
    required = {"subject_id", "recording_id", "activity_id", "timestamp", "heart_rate"}
    required.update(f"{location}_accel_16g_{axis}" for location in LOCATIONS for axis in "xyz")
    missing = required.difference(reader.fieldnames or ())
    if missing:
        raise ValueError(f"Missing input columns: {', '.join(sorted(missing))}")

    writer = csv.writer(destination)
    writer.writerow(FIELDS)
    previous_key = previous_timestamp = window = None
    segment_id = 0
    for row in reader:
        try:
            if None in row or None in row.values():
                raise ValueError("CSV row width differs from the header")
            subject = row["subject_id"].strip()
            recording = row["recording_id"].strip()
            activity = int(row["activity_id"])
            timestamp = Decimal(row["timestamp"])
            if not subject or not recording or not timestamp.is_finite():
                raise ValueError("Missing subject, recording, or finite timestamp")
            key = (subject, recording, activity)
            new_segment = (
                key != previous_key or timestamp < previous_timestamp
                or timestamp - previous_timestamp > MAX_GAP_SECONDS
            )
            previous_key, previous_timestamp = key, timestamp
            second = int(timestamp.to_integral_value(rounding=ROUND_FLOOR))
            if window is not None and (new_segment or second != window["second"]):
                write_window(writer, window)
                window = None
            if activity == 0:
                continue
            if new_segment:
                segment_id += 1
            if window is None:
                window = make_window(*key, segment_id, second)
            add_sample(window, row, timestamp)
        except (ValueError, InvalidOperation) as exc:
            raise ValueError(f"Input CSV line {reader.line_num}: {exc}") from exc

    if window is not None:
        write_window(writer, window)


def run(input_csv=None, output_csv=None, *, overwrite=None):
    with (PROJECT_ROOT / "config.yaml").open(encoding="utf-8") as stream:
        settings = yaml.safe_load(stream)["windowing"]
    input_csv = Path(input_csv if input_csv is not None else settings["input_csv"])
    output_csv = Path(output_csv if output_csv is not None else settings["output_csv"])
    if not input_csv.is_absolute():
        input_csv = PROJECT_ROOT / input_csv
    if not output_csv.is_absolute():
        output_csv = PROJECT_ROOT / output_csv
    if overwrite is None:
        overwrite = settings.get("overwrite", False)
    if not isinstance(overwrite, bool):
        raise ValueError("windowing.overwrite must be a YAML boolean.")
    if input_csv.resolve() == output_csv.resolve():
        raise ValueError("Input and output CSV paths must be different.")
    if output_csv.exists() and os.path.samefile(input_csv, output_csv):
        raise ValueError("Input and output refer to the same file.")
    if not overwrite and os.path.lexists(output_csv):
        raise FileExistsError(
            f"Output already exists: {output_csv}. "
            "Set windowing.overwrite: true in config.yaml to replace it."
        )
    output_csv.parent.mkdir(parents=True, exist_ok=True)

    temp_path = None
    try:
        with input_csv.open(encoding="utf-8-sig", newline="") as source:
            with NamedTemporaryFile(
                mode="w", encoding="utf-8", newline="", dir=output_csv.parent,
                prefix=f".{output_csv.name}.", suffix=".tmp", delete=False,
            ) as destination:
                temp_path = Path(destination.name)
                summarize(source, destination)
                destination.flush()
                os.fsync(destination.fileno())
        if overwrite:
            os.replace(temp_path, output_csv)
        else:
            os.link(temp_path, output_csv)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()
    return output_csv


if __name__ == "__main__":
    output_csv = run()
    print(f"Wrote {output_csv}")
