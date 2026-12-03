/*
Q1. How does recorded activity duration differ 
among participants and activities?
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
FROM PAMAP2.activity_duration;

/*
Q2. For each participant, 
how much time is spent in each activity?
*/

SELECT 
    activity_id,
    activity_name,
    subject_101,
    subject_102,
    subject_103,
    subject_104,
    subject_105,
    subject_106,
    subject_107,
    subject_108,
    subject_109
FROM PAMAP2.activity_duration;

/*
Q3. Across activities, how do mean heart rate and acceleration 
magnitude compare across sensor locations?
*/

SELECT * FROM activity_sensor_means;

/*
Q4. Which physical activities exhibit the greatest and
least variability in heart rate across participants?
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
Q5. Do any participants exceed their estimated 
maximum heart rate, and if so, during which activities??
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