-- SQL*Loader control file: delay-cause dimension
OPTIONS (SKIP=1, DIRECT=TRUE, ERRORS=50)
LOAD DATA
INFILE '../../data/clean/dim_delay_cause.csv'
APPEND INTO TABLE dim_delay_cause
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  cause_code,
  cause_name,
  cause_group
)
