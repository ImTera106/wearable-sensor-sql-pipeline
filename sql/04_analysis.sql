/*
1. How does recorded activity duration and wearable sensor 
measurements vary across participants and activities?
*/

SELECT * FROM PAMAP2.activity_duration;

/*
2. What is the total recorded duration of each 
physical activity for each participant?
*/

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
3. How do mean heart rate and acceleration magnitude 
at different sensor locations vary across physical activities?
*/

SELECT * FROM activity_sensor_means;

/*
4. Which participants exceed their estimated maximum heart rate, 
and during which physical activities?
*/

SELECT
    activity_name,
    COUNT(mean_hr) AS n_subjects_hr,
    ROUND(AVG(mean_hr), 2) AS avg_hr,
    ROUND(STDDEV_SAMP(mean_hr), 2) AS hr_stddev
FROM activity_sensor_means
GROUP BY activity_name
HAVING COUNT(mean_hr) >= 2
ORDER BY hr_stddev DESC;


/*
5. Is heart rate associated with acceleration magnitude 
across participants performing the same physical activity?
*/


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