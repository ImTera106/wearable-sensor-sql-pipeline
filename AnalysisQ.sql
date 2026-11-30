-- 1. How does recorded activity duration and werable sensor measurements vary across participants and activities?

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
JOIN subject_compare s ON a.activity_id = s.activity_id
ORDER BY a.activity_id;

-- What is the total recorded duration of each physical activity for each participant?
SELECT SUM(subject_101) AS 101_total_time,
       SUM(subject_102) AS 102_total_time,
       SUM(subject_103) AS 103_total_time,
       SUM(subject_104) AS 104_total_time,
       SUM(subject_105) AS 105_total_time,
       SUM(subject_106) AS 106_total_time,
       SUM(subject_107) AS 107_total_time,
       SUM(subject_108) AS 108_total_time,
       SUM(subject_109) AS 109_total_time
FROM activity_duration;
/*
Since recording durations vary across subjects, we use the shortest nonzero recording duration 
for each activity as a cutoff to calculate mean sensor measurements over a comparable observation period.
*/

-- 2. How do mean heart rate and acceleration magnitude at different sensor 
--    locations vary across physical activities?

SELECT
    s.subject_id,
    d.activity_name,
    ROUND(SUM(w.hr_samples*w.mean_hr_bpm)/ 
    NULLIF(SUM(w.hr_samples), 0), 2) AS mean_hr,
    ROUND(SUM(w.hand_accel_samples*w.hand_accel_magnitude_mean)/ 
    NULLIF(SUM(w.hand_accel_samples), 0), 2) AS mean_hand_accel_magnitude,
    ROUND(SUM(w.chest_accel_samples*w.chest_accel_magnitude_mean)/ 
    NULLIF(SUM(w.chest_accel_samples), 0), 2) AS mean_chest_accel_magnitude,
    ROUND(SUM(w.ankle_accel_samples*w.ankle_accel_magnitude_mean)/ 
    NULLIF(SUM(w.ankle_accel_samples), 0), 2) AS mean_ankle_accel_magnitude
FROM sensor_windows_1s w
JOIN activity_segments s
    ON w.segment_id = s.segment_id
JOIN activity_duration d
    ON s.activity_id = d.activity_id
WHERE w.window_start_sec >= s.segment_start_sec
  AND w.window_end_sec - s.segment_start_sec
      <= d.min_duration_min * 60
GROUP BY s.subject_id, d.activity_name;

-- 3. Which physical activities exhibit the greatest and 
-- least variability in heart rate across participants? 

WITH hr_variability AS (
    SELECT
    s.subject_id,
    s.activity_id,
    d.activity_name,
    ROUND(SUM(w.hr_samples*w.mean_hr_bpm)/ 
    NULLIF(SUM(w.hr_samples), 0), 2) AS mean_hr,
    ROUND(SUM(w.hand_accel_samples*w.hand_accel_magnitude_mean)/ 
    NULLIF(SUM(w.hand_accel_samples), 0), 2) AS mean_hand_accel_magnitude,
    ROUND(SUM(w.chest_accel_samples*w.chest_accel_magnitude_mean)/ 
    NULLIF(SUM(w.chest_accel_samples), 0), 2) AS mean_chest_accel_magnitude,
    ROUND(SUM(w.ankle_accel_samples*w.ankle_accel_magnitude_mean)/ 
    NULLIF(SUM(w.ankle_accel_samples), 0), 2) AS mean_ankle_accel_magnitude
    FROM sensor_windows_1s w
    JOIN activity_segments s
        ON w.segment_id = s.segment_id
    JOIN activity_duration d
        ON s.activity_id = d.activity_id
    WHERE w.window_start_sec >= s.segment_start_sec
    AND w.window_end_sec - s.segment_start_sec
        <= d.min_duration_min * 60
    GROUP BY s.subject_id, d.activity_name, s.activity_id
)
SELECT
    activity_name,
    COUNT(mean_hr) AS n_subjects_hr,
    ROUND(AVG(mean_hr), 2) AS avg_hr,
    ROUND(STDDEV_SAMP(mean_hr), 2) AS hr_stddev
FROM hr_variability
GROUP BY activity_name
HAVING COUNT(mean_hr) >= 2
ORDER BY hr_stddev DESC;

-- 4. Which participants exceed their estimated maximum heart rate, 
-- and during which physical activities?

SELECT
    s.subject_id,
    a.activity_name,
    p.max_hr,
    ROUND(MAX(w.mean_hr_bpm), 2) AS peak_window_hr,
    ROUND(MAX(w.mean_hr_bpm) - p.max_hr, 2) AS HR_excess,
    COUNT(*) AS N_windows
FROM sensor_windows_1s w
JOIN activity_segments s
    ON w.segment_id = s.segment_id
JOIN subjects p
    ON s.subject_id = p.subject_id
JOIN activities a
    ON s.activity_id = a.activity_id
WHERE w.mean_hr_bpm > p.max_hr
GROUP BY s.subject_id, a.activity_name, p.max_hr
ORDER BY HR_excess DESC;

SELECT COUNT(*)
FROM sensor_windows_1s;