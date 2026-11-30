-- set primary key and foreign key constraints for each table
-- create brideg table
-- define the relationships between tables

CREATE TABLE subjects (
    subject_id INT PRIMARY KEY,
    sex VARCHAR(10),
    age INT,
    height_cm INT,
    weight_kg INT,
    resting_hr INT,
    max_hr INT,
    dominant_hand VARCHAR(10));

CREATE TABLE activities (
    activity_id INT PRIMARY KEY,
    activity_name VARCHAR(50),
    estimated_duration_min INT,
    met_min DECIMAL(4,1),
    met_max DECIMAL(4,1));

CREATE TABLE activity_segments (
    segment_id INT PRIMARY KEY,
    subject_id INT NOT NULL,
    activity_id INT NOT NULL,
    recording_id VARCHAR(30) NOT NULL,
    segment_start_sec DECIMAL(10,2),
    segment_end_sec DECIMAL(10,2),

    FOREIGN KEY (subject_id) 
    REFERENCES subjects(subject_id),
    FOREIGN KEY (activity_id) 
    REFERENCES activities(activity_id)
);

CREATE TABLE sensor_windows_1s (
    segment_id INT NOT NULL,
    window_start_sec INT NOT NULL,
    window_end_sec INT NOT NULL,
    first_timestamp_sec DECIMAL(10,2) NOT NULL,
    last_timestamp_sec DECIMAL(10,2) NOT NULL,
    raw_samples INT NOT NULL,
    hr_samples INT NOT NULL,
    mean_hr_bpm DECIMAL(10,3),
    hand_accel_samples INT NOT NULL,
    hand_accel_magnitude_mean DECIMAL(10,3),
    hand_accel_magnitude_sd DECIMAL(10,3),
    chest_accel_samples INT NOT NULL,
    chest_accel_magnitude_mean DECIMAL(10,3),
    chest_accel_magnitude_sd DECIMAL(10,3),
    ankle_accel_samples INT NOT NULL,
    ankle_accel_magnitude_mean DECIMAL(10,3),
    ankle_accel_magnitude_sd DECIMAL(10,3),

    PRIMARY KEY (segment_id, window_start_sec),
    CONSTRAINT fk_window_segment FOREIGN KEY (segment_id)
        REFERENCES activity_segments(segment_id)
) ENGINE=InnoDB;
ALTER TABLE sensor_windows_1s
DROP COLUMN subject_id,
DROP COLUMN recording_id,
DROP COLUMN activity_id;