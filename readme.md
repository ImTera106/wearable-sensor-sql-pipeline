# Wearable Sensor Analysis for Personalized Physiological Monitoring

## Public Health Motivation

Wearable devices allow physiological and movement measurements to be collected outside clinical settings. As these data are increasingly used to provide personalized health and fitness recommendations, it is important to understand how individuals respond differently to the same physical activity and how sensor placement affects the measurements collected.

This project investigates individual differences in heart rate and acceleration magnitude across physical activities and examines whether recorded heart rates exceed commonly used age-based estimates of maximum heart rate.

## Results

Recording durations ranged from 27.15 to 78.21 minutes across participants, with incomplete data coverage even for prescribed activities. Mean heart rate differed among participants performing the same activity, while acceleration magnitude differed across sensor locations.

Vacuum cleaning showed the greatest between-participant variation in mean heart rate (SD = 12.13 bpm), while cycling showed the least (SD = 3.95 bpm). Household activities such as folding laundry and house cleaning also showed greater variation than running and cycling. [Heart rate comparison results](reports/figures/Q4result.png).

One participant exceeded their estimated maximum heart rate during rope jumping, running, and playing soccer by up to 13.67, 8.00, and 3.00 bpm, respectively. [Maximum heart rate results](reports/figures/Q5result.png).

These findings motivate further investigation into individualized exercise intensity assessment and the use of personalized heart rate thresholds in wearable monitoring.

## Approach

The study used the [PAMAP2 Physical Activity Monitoring dataset](https://archive.ics.uci.edu/dataset/231/pamap2+physical+activity+monitoring), which contains recordings from nine participants across 18 prescribed and optional activities. Heart rate was recorded at approximately 9 Hz, and acceleration was measured at 100 Hz using sensors placed on the wrist, chest, and ankle.

Python was used to process approximately 3.85 million raw sensor records into 27,360 one-second summaries. The processed data were organized into four relational tables in MySQL.

![Entity Relationship Diagram](reports/figures/ERD.png)

The database separates participant characteristics, activity information, continuous activity segments, and sensor measurements to reduce data redundancy.

To improve comparability, the shortest non-zero recorded duration for each activity was used to limit the sensor windows included in the mean calculations. Heart rate and acceleration means were weighted by the number of valid samples in each window. Between-participant standard deviations were calculated to compare heart rate variation across activities.

The five research questions, SQL approaches, and detailed results are documented in the [final report](reports/final_report.pdf). See [SQL views](sql/03_create_view.sql) and [analytical queries](sql/04_analysis.sql) for implementation.

## Limitations

The small sample of nine predominantly young male participants limits generalizability. Unequal recording durations, missing measurements, and short comparison periods may affect the reliability of the results. Resting heart rate and fitness level were not accounted for, and mean measurements do not capture changes throughout an activity. Maximum heart rate was estimated rather than clinically measured. Future work should examine individual physiological characteristics and temporal patterns in a larger, more diverse population.

## Repository Layout

```
PAMAP2_Doc/       Original dataset documentation
data/             Raw and processed data directories
reports/          Final report, Quarto source, and figures
sql/              Database creation, loading, views, and analysis
src/              Python preprocessing and window aggregation
config.yaml       Path and processing configuration
requirements.txt  Python dependencies
```