-- SQL*Loader control file: customers
OPTIONS (SKIP=1, DIRECT=TRUE, ERRORS=50)
LOAD DATA
INFILE '../../data/clean/dim_customer.csv'
APPEND INTO TABLE dim_customer
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  customer_id,
  city,
  segment,
  signup_date "TO_DATE(:signup_date, 'YYYY-MM-DD')"
)
