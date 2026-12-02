CREATE TABLE IF NOT EXISTS analytics.dim_date (
    full_date    date     PRIMARY KEY,
    year         smallint NOT NULL,
    quarter      smallint NOT NULL,
    month        smallint NOT NULL,
    month_name   text     NOT NULL,
    day          smallint NOT NULL,
    day_of_week  smallint NOT NULL CHECK (day_of_week BETWEEN 1 AND 7),
    day_name     text     NOT NULL,
    week_of_year smallint NOT NULL
);

INSERT INTO analytics.dim_date (full_date, year, quarter, month, month_name, day, day_of_week, day_name, week_of_year)
SELECT d::date,
       EXTRACT(YEAR FROM d)::smallint,
       EXTRACT(QUARTER FROM d)::smallint,
       EXTRACT(MONTH FROM d)::smallint,
       to_char(d, 'FMMonth'),
       EXTRACT(DAY FROM d)::smallint,
       EXTRACT(ISODOW FROM d)::smallint,
       to_char(d, 'FMDay'),
       EXTRACT(WEEK FROM d)::smallint
FROM generate_series('2000-01-01'::timestamp, '2040-12-31'::timestamp, interval '1 day') AS d
ON CONFLICT (full_date) DO NOTHING;