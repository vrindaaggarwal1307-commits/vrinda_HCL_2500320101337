-- SQL*Loader control file: date dimension
OPTIONS (SKIP=1, DIRECT=TRUE, ERRORS=50)
LOAD DATA
INFILE '../../data/clean/dim_date.csv'
APPEND INTO TABLE dim_date
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  date_key,
  full_date "TO_DATE(:full_date, 'YYYY-MM-DD')",
  year,
  quarter,
  month_number,
  month_name,
  month_short,
  year_month,
  day_of_month,
  weekday_name,
  is_weekend
)
