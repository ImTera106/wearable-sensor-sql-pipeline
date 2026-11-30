-- import csv data into defined table

-- Load subject data
LOAD DATA LOCAL INFILE 'data/processed/subjects.csv'
INTO TABLE subjects
FIELDS TERMINATED BY ','
OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES;

-- Load activity data
LOAD DATA LOCAL INFILE 'data/processed/activities.csv'
INTO TABLE activities
FIELDS TERMINATED BY ','
OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(activity_id, activity_name, @met, @duration)
SET
    estimated_duration_min = NULLIF(TRIM(@duration), ''),
    met_min = NULLIF(SUBSTRING_INDEX(@met, '-', 1), ''),
    met_max = NULLIF(SUBSTRING_INDEX(@met, '-', -1), '');

-- Load activity segment data
INSERT INTO activity_segments (
    segment_id,
    subject_id,
    activity_id,
    recording_id,
    segment_start_sec,
    segment_end_sec
)
SELECT
    segment_id,
    subject_id,
    activity_id,
    recording_id,
    MIN(first_timestamp_sec),
    MAX(last_timestamp_sec)
FROM sensor_windows_1s
GROUP BY segment_id, subject_id, activity_id, recording_id;
-- Load sensor window data
LOAD DATA LOCAL INFILE 'data/processed_all_activities/sensor_windows_1s.csv'
INTO TABLE staging_windows
FIELDS TERMINATED BY ','
OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    subject_id,
    recording_id,
    activity_id,
    segment_id,
    window_start_sec,
    window_end_sec,
    first_timestamp_sec,
    last_timestamp_sec,
    raw_samples,
    hr_samples,
    @hr_mean,
    hand_accel_samples,
    @hand_mean,
    @hand_sd,
    chest_accel_samples,
    @chest_mean,
    @chest_sd,
    ankle_accel_samples,
    @ankle_mean,
    @ankle_sd
)
SET
    mean_hr_bpm = NULLIF(@hr_mean, ''),
    hand_accel_magnitude_mean = NULLIF(@hand_mean, ''),
    hand_accel_magnitude_sd = NULLIF(@hand_sd, ''),
    chest_accel_magnitude_mean = NULLIF(@chest_mean, ''),
    chest_accel_magnitude_sd = NULLIF(@chest_sd, ''),
    ankle_accel_magnitude_mean = NULLIF(@ankle_mean, ''),
    ankle_accel_magnitude_sd = NULLIF(@ankle_sd, '');