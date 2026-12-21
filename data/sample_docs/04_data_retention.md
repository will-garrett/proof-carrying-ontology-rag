# POL-RET-004: Data Retention and Disposition

**Document type:** policy  
**Version:** 1.0  
**Effective:** 2024-04-01

## Retention rules

1. RetentionRule `ret:public_30` — classification public, max_retention_days 30,
   disposition=delete.
2. RetentionRule `ret:internal_365` — classification internal, max_retention_days 365,
   disposition=archive.
3. RetentionRule `ret:confidential_730` — classification confidential,
   max_retention_days 730, disposition=archive.
4. RetentionRule `ret:restricted_2555` — classification restricted,
   max_retention_days 2555, disposition=legal_hold_review.

## Linked resources

- res:customer_db must not exceed ret:confidential_730.
- res:hr_records must follow ret:restricted_2555.
