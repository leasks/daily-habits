ALTER TABLE commitments ADD COLUMN last_review date, ADD COLUMN review_interval integer CHECK(review_interval BETWEEN 1 AND 90);
