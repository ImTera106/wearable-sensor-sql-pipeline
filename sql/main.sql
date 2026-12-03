-- Build the database
SOURCE sql/01_create_schema.sql;

-- Populate the database
SOURCE sql/02_load_data.sql;

-- Execute analysis and create views
SOURCE sql/03_create_views.sql
SOURCE sql/04_analysis.sql;

-- Execute the main script:
-- mysql --local-infile=1 -u root -p < sql/main.sql