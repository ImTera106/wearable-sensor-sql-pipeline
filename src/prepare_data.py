"""Prepare PAMAP2 Protocol CSVs from the raw recordings and documentation."""

import csv
import re
from collections.abc import Iterable
from itertools import islice
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import BinaryIO

import yaml
from pypdf import PdfReader

PROJECT_ROOT = Path(__file__).resolve().parents[1]

IMU_LOCATIONS = ("hand", "chest", "ankle")
IMU_FIELDS = [
    "temperature",
    *(
        f"{measurement}_{axis}"
        for measurement in ("accel_16g", "accel_6g", "gyroscope", "magnetometer")
        for axis in "xyz"
    ),
    *(f"orientation_{index}" for index in range(1, 5)),
]
SOURCE_COLUMNS = [
    "timestamp",
    "activity_id",
    "heart_rate",
    *(f"{location}_{field}" for location in IMU_LOCATIONS for field in IMU_FIELDS),
]
SENSOR_COLUMNS = [*SOURCE_COLUMNS, "subject_id", "recording_id", "sample_index"]
SUBJECT_COLUMNS = [
    "subject_id", "sex", "age", "height_cm", "weight_kg",
    "resting_hr", "max_hr", "dominant_hand",
]
ACTIVITY_COLUMNS = [
    "activity_id",
    "activity_name",
    "MET",
    "estimated_duration_min",
]
# Activity metadata manually transcribed from DataCollectionProtocol.pdf
# activity_id: (MET, total planned duration in minutes)
ACTIVITY_METADATA = {
    1: ("1.0", 3),        # Lying
    2: ("1.8", 3),        # Sitting
    3: ("1.8", 3),        # Standing
    4: ("3.3-3.8", 3),    # Walking
    5: ("7.0-8.0", 3),    # Running
    6: ("4.0", 3),        # Cycling
    7: ("5.0-6.0", 3),    # Nordic walking
    12: ("8.0", 2),       # Ascending stairs
    13: ("3.0", 2),       # Descending stairs
    16: ("3.5", 3),       # Vacuum cleaning
    17: ("2.3", 3),       # Ironing
    24: ("8.0-10.0", 2), # Rope jumping
}
ACCEL_INDICES = [
    [SOURCE_COLUMNS.index(f"{location}_accel_16g_{axis}") for axis in "xyz"]
    for location in IMU_LOCATIONS
]
NUMBER = rb"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?"
NUMERIC_ROW = re.compile(
    rb"\s*" + NUMBER + rb"\s+[0-9]+(?:\s+(?:" + NUMBER + rb"|NaN))+\s*"
)
MYSQL_NULL = rb"\N"


def extract_pdf_text(path: Path) -> str:
    """Read layout-preserving text so table records stay on one line."""
    try:
        return "\n".join(
            page.extract_text(extraction_mode="layout")
            for page in PdfReader(path).pages
        )
    except Exception as exc:
        raise ValueError(f"Could not extract text from {path}: {exc}") from exc


def read_subjects(path: Path, expected_ids: list[int]) -> list[tuple[str, ...]]:
    """Extract the participant table and check its IDs against the config."""
    rows = re.findall(
        r"^[ \t]*(\d+)[ \t]+(Male|Female)[ \t]+"
        r"(\d+)[ \t]+(\d+)[ \t]+(\d+)[ \t]+(\d+)[ \t]+(\d+)[ \t]+"
        r"(left|right)[ \t]*$",
        extract_pdf_text(path),
        re.MULTILINE,
    )
    rows.sort(key=lambda row: int(row[0]))
    ids = [int(row[0]) for row in rows]
    if ids != expected_ids:
        raise ValueError(
            f"{path}: expected one complete metadata row for each subject "
            f"{expected_ids}, extracted IDs {ids}"
        )
    return rows


def read_activities(path: Path) -> dict[int, str]:
    """Extract the activity list from section II.2 of the dataset README."""
    section = re.search(
        r"^II\.2\.[ \t]+Activity IDs:[ \t]*\n(.*?)^Note:",
        extract_pdf_text(path),
        re.MULTILINE | re.DOTALL,
    )
    if section is None:
        raise ValueError(f"{path}: could not extract section II.2 (Activity IDs)")
    rows = re.findall(
        r"^[ \t]*[–—-][ \t]+(\d+)[ \t]+([^\n]+)$",
        section[1],
        re.MULTILINE,
    )
    activities = {int(activity_id): name.strip() for activity_id, name in rows}
    if (
        len(rows) != 19 or len(activities) != 19
        or activities.get(0) != "other (transient activities)"
        or any(not name for name in activities.values())
    ):
        raise ValueError(f"{path}: expected 18 unique named activities plus ID 0")
    activities[0] = "other/transient"
    return dict(sorted(activities.items()))


def discover_recordings(
    directory: Path,
    pattern: str,
    expected_ids: list[int],
    allow_missing: bool = False
) -> list[tuple[int, Path]]:

    recordings = []

    for path in directory.glob(pattern):
        match = re.fullmatch(r"subject(\d+)\.dat", path.name)

        if not path.is_file() or match is None:
            raise ValueError(f"Invalid recording: {path}")

        recordings.append((int(match[1]), path))

    recordings.sort()
    ids = [subject_id for subject_id, _ in recordings]

    if allow_missing:
        if not ids or len(ids) != len(set(ids)) or not set(ids).issubset(expected_ids):
            raise ValueError(f"Invalid optional subject IDs: {ids}")

    elif ids != expected_ids:
        raise ValueError(f"Expected subjects {expected_ids}, found {ids}")

    return recordings


def write_recording(
    path: Path,
    subject_id: int,
    output: BinaryIO,
    expected_columns: int,
    chunk_size: int,
    activity_ids: set[int],
    session: str,
) -> tuple[int, int, list[int], set[int]]:
    """Validate and copy one recording in bounded chunks without rounding values."""
    prefix = f",{subject_id},{session}_{subject_id},".encode("ascii")
    rows_read = 0
    missing_hr = 0
    missing_accel = [0] * len(IMU_LOCATIONS)
    observed_ids: set[int] = set()

    with path.open("rb") as source:
        while chunk := list(islice(source, chunk_size)):
            output_rows = []
            for fields_line in chunk:
                rows_read += 1
                fields = fields_line.split()
                if len(fields) != expected_columns:
                    raise ValueError(
                        f"{path}:{rows_read}: expected {expected_columns} columns, "
                        f"found {len(fields)}"
                    )
                if NUMERIC_ROW.fullmatch(fields_line) is None:
                    raise ValueError(f"{path}:{rows_read}: invalid numeric field or activity ID")
                activity_id = int(fields[1])
                if activity_id not in activity_ids:
                    raise ValueError(f"{path}:{rows_read}: unknown activity ID {activity_id}")
                observed_ids.add(activity_id)

                if b"NaN" in fields:
                    missing_hr += fields[2] == b"NaN"
                    for imu_index, indices in enumerate(ACCEL_INDICES):
                        missing_accel[imu_index] += sum(fields[i] == b"NaN" for i in indices)
                    fields = [MYSQL_NULL if field == b"NaN" else field for field in fields]

                # Numeric tokens need no CSV quoting. Write the MySQL NULL marker verbatim.
                output_rows.append(
                    b",".join(fields) + prefix + str(rows_read).encode("ascii") + b"\n"
                )
            output.writelines(output_rows)

    if not rows_read:
        raise ValueError(f"{path}: recording is empty")
    return rows_read, missing_hr, missing_accel, observed_ids


def write_lookup(
    path: Path, columns: list[str], rows: Iterable[tuple[int | str, ...]]
) -> None:
    """Write a small metadata CSV with the same line endings as the sensor CSV."""
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def main() -> None:
    """Build and validate all three CSVs before publishing them."""
    config = yaml.safe_load((PROJECT_ROOT / "config.yaml").read_text(encoding="utf-8"))
    settings = config["preparation"]
    expected_ids = sorted(settings["expected_subject_ids"])
    expected_columns = settings["expected_columns"]
    chunk_size = settings["chunk_size"]
    if expected_columns != len(SOURCE_COLUMNS):
        raise ValueError(f"Expected column count must match the {len(SOURCE_COLUMNS)}-field schema")
    if not isinstance(chunk_size, int) or chunk_size < 1:
        raise ValueError("preparation.chunk_size must be a positive integer")

    protocol = discover_recordings(
        PROJECT_ROOT / settings["protocol_dir"],
        settings["file_pattern"],
        expected_ids
    )

    optional = discover_recordings(
        PROJECT_ROOT / settings["optional_dir"],
        settings["file_pattern"],
        expected_ids,
        allow_missing=True
    )

    recordings = [
        (subject_id, path, "protocol")
        for subject_id, path in protocol
    ] + [
        (subject_id, path, "optional")
        for subject_id, path in optional
    ]
    subjects = read_subjects(PROJECT_ROOT / settings["subjects_pdf"], expected_ids)
    activities = read_activities(PROJECT_ROOT / settings["readme_pdf"])
    output_dir = PROJECT_ROOT / "data/processed"
    output_dir.mkdir(parents=True, exist_ok=True)
    source_total = 0
    observed_ids: set[int] = set()
    activity_ids = set(activities)
    print(f"Processing {len(recordings)} Protocol files", flush=False)

    # Keep incomplete files outside the output directory and on the same filesystem.
    with TemporaryDirectory(dir=output_dir.parent) as staging:
        stage = Path(staging)
        sensor_path = stage / "sensor_readings.csv"
        with sensor_path.open("wb") as output:
            output.write((",".join(SENSOR_COLUMNS) + "\n").encode("ascii"))
            for subject_id, path, session in recordings:
                count, missing_hr, missing_accel, seen = write_recording(
                    path, subject_id, output, expected_columns, chunk_size, activity_ids, session
                )
                source_total += count
                observed_ids.update(seen)
                print(
                    f"  {path.name} | {count:,} rows | missing HR {missing_hr:,} | "
                    f"missing ±16g values (hand/chest/ankle) "
                    + " / ".join(f"{value:,}" for value in missing_accel),
                    flush=True,
                )

        with sensor_path.open("rb") as output:
            next(output)
            combined_rows = sum(1 for _ in output)
        if combined_rows != source_total:
            raise ValueError(f"Combined rows {combined_rows:,} differ from source rows {source_total:,}")
        print(f"Combined rows match the source sum ({combined_rows:,})")
        print(f"Validated {expected_columns} source columns per row and {len(SENSOR_COLUMNS)} output columns")
        print(f"Participant IDs {expected_ids}")
        print(f"Activity lookup IDs {list(activities)}")
        print(f"Observed activity IDs {sorted(observed_ids)} (all present in the lookup)")

        write_lookup(stage / "subjects.csv", SUBJECT_COLUMNS, subjects)
        activity_rows = [
            (
            activity_id,
            activity_name,
            *ACTIVITY_METADATA.get(activity_id, ("", "")),
            )
            for activity_id, activity_name in activities.items()
            ]

        write_lookup(stage / "activities.csv", ACTIVITY_COLUMNS, activity_rows)

        
        for name, count in (
            (sensor_path.name, combined_rows),
            ("subjects.csv", len(subjects)),
            ("activities.csv", len(activities)),
        ):
            destination = output_dir / name
            (stage / name).replace(destination)
            print(f"  {destination} | {count:,} rows")


if __name__ == "__main__":
    main()
