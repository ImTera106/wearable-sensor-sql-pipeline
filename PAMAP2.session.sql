



/*
The elaspsed time between each activity between each subject is 
calculated by subtracting the first timestamp from the 
last timestamp for each segment. The total duration is then rounded to three decimal places for better readability.
*/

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

SELECT activity_name,
    subject_101, subject_102, subject_103,
    subject_104, subject_105, subject_106,
    subject_107, subject_108, subject_109
FROM activities a
JOIN subject_compare s ON a.activity_id = s.activity_id
ORDER BY a.activity_id;

-- table for bridge table 

-- CREATE TABLE activity_segments (
--     segment_id INT PRIMARY KEY,
--     subject_id INT NOT NULL,
--     activity_id INT NOT NULL,
--     recording_id VARCHAR(30) NOT NULL,
--     segment_start_sec DECIMAL(10,2),
--     segment_end_sec DECIMAL(10,2),

--     FOREIGN KEY (subject_id) REFERENCES subjects(subject_id),
--     FOREIGN KEY (activity_id) REFERENCES activities(activity_id)
-- );
-- INSERT INTO activity_segments (
--     segment_id,
--     subject_id,
--     activity_id,
--     recording_id,
--     segment_start_sec,
--     segment_end_sec
-- )
-- SELECT
--     segment_id,
--     subject_id,
--     activity_id,
--     recording_id,
--     MIN(first_timestamp_sec),
--     MAX(last_timestamp_sec)
-- FROM sensor_windows_1s
-- GROUP BY segment_id, subject_id, activity_id, recording_id;



