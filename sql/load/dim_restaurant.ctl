-- SQL*Loader control file: restaurants
-- sqlldr user/pass@db control=sql/load/dim_restaurant.ctl
OPTIONS (SKIP=1, DIRECT=TRUE, ERRORS=50)
LOAD DATA
INFILE '../../data/clean/dim_restaurant.csv'
APPEND INTO TABLE dim_restaurant
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
  restaurant_id,
  restaurant_name,
  city,
  cuisine,
  price_band,
  quality_score_reference,
  price_band_rank
)
