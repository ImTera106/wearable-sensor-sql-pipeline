/*
Create a view to summarize activity duration and establish activity-specific time cutoffs.
*/

CREATE OR REPLACE VIEW activity_duration AS
WITH segment_duration AS (
    SELECT subject_id,
           activity_id,
           segment_id,
           segment_end_sec - segment_start_sec AS duration_sec
    FROM activity_segments
),
subject_compare AS (
    SELECT activity_id,
        CAST(SUM(CASE WHEN subject_id = 101 THEN duration_sec ELSE 0 END) / 60.0 AS DECIMAL(10,2)) AS subject_101,
        CAST(SUM(CASE WHEN subject_id = 102 THEN duration_sec ELSE 0 END) / 60.0 AS DECIMAL(10,2)) AS subject_102,
        CAST(SUM(CASE WHEN subject_id = 103 THEN duration_sec ELSE 0 END) / 60.0 AS DECIMAL(10,2)) AS subject_103,
        CAST(SUM(CASE WHEN subject_id = 104 THEN duration_sec ELSE 0 END) / 60.0 AS DECIMAL(10,2)) AS subject_104,
        CAST(SUM(CASE WHEN subject_id = 105 THEN duration_sec ELSE 0 END) / 60.0 AS DECIMAL(10,2)) AS subject_105,
        CAST(SUM(CASE WHEN subject_id = 106 THEN duration_sec ELSE 0 END) / 60.0 AS DECIMAL(10,2)) AS subject_106,
        CAST(SUM(CASE WHEN subject_id = 107 THEN duration_sec ELSE 0 END) / 60.0 AS DECIMAL(10,2)) AS subject_107,
        CAST(SUM(CASE WHEN subject_id = 108 THEN duration_sec ELSE 0 END) / 60.0 AS DECIMAL(10,2)) AS subject_108,
        CAST(SUM(CASE WHEN subject_id = 109 THEN duration_sec ELSE 0 END) / 60.0 AS DECIMAL(10,2)) AS subject_109
    FROM segment_duration
    GROUP BY activity_id
)
SELECT 
    a.activity_id,
    a.activity_name,
    subject_101, subject_102, subject_103,
    subject_104, subject_105, subject_106,
    subject_107, subject_108, subject_109,
    NULLIF(LEAST(
        COALESCE(NULLIF(subject_101, 0), 999999),
        COALESCE(NULLIF(subject_102, 0), 999999),
        COALESCE(NULLIF(subject_103, 0), 999999),
        COALESCE(NULLIF(subject_104, 0), 999999),
        COALESCE(NULLIF(subject_105, 0), 999999),
        COALESCE(NULLIF(subject_106, 0), 999999),
        COALESCE(NULLIF(subject_107, 0), 999999),
        COALESCE(NULLIF(subject_108, 0), 999999),
        COALESCE(NULLIF(subject_109, 0), 999999)
    ), 999999) AS min_duration_min
FROM activities a
JOIN subject_compare s ON a.activity_id = s.activity_id;


/*

*/

CREATE OR REPLACE VIEW activity_sensor_means AS
SELECT
    s.subject_id,
    d.activity_name,
    ROUND(SUM(w.hr_samples*w.mean_hr_bpm)/ 
    NULLIF(SUM(w.hr_samples), 0), 2) AS mean_hr,
    ROUND(SUM(w.hand_accel_samples*w.hand_accel_magnitude_mean)/ 
    NULLIF(SUM(w.hand_accel_samples), 0), 2) AS hand_accel_magnitude_mean,
    ROUND(SUM(w.chest_accel_samples*w.chest_accel_magnitude_mean)/ 
    NULLIF(SUM(w.chest_accel_samples), 0), 2) AS chest_accel_magnitude_mean,
    ROUND(SUM(w.ankle_accel_samples*w.ankle_accel_magnitude_mean)/ 
    NULLIF(SUM(w.ankle_accel_samples), 0), 2) AS ankle_accel_magnitude_mean
FROM sensor_windows_1s w
JOIN activity_segments s
    ON w.segment_id = s.segment_id
JOIN activity_duration d
    ON s.activity_id = d.activity_id
WHERE w.window_start_sec >= s.segment_start_sec
  AND w.window_end_sec - s.segment_start_sec
      <= d.min_duration_min * 60
GROUP BY s.subject_id, d.activity_name
ORDER BY d.activity_name, s.subject_id;




