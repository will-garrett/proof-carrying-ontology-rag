# RFC-ML-010: Model Training Data Governance

**Document type:** rfc  
**Version:** 0.3  
**Effective:** 2024-10-01

## Purpose

Training corpora MUST NOT include restricted data unless a security officer
explicitly permits and MFA is enforced.

## Organizations

- Organization `org:ml` type=research.

## Roles

- Role `role:ml_engineer` clearance_level 2, member of org:ml.
- Role `role:security_officer` clearance_level 5, member of org:security.

## Resources

- Resource `res:training_corpus` classification=internal, owner org:ml,
  retention_days=365.
- Resource `res:hr_records` classification=restricted MUST NOT be used for
  training without an explicit Permit by role:security_officer.

## Rules

1. `rule:ml_read_corpus` — Permit role:ml_engineer to read res:training_corpus
   with required_clearance 2. Obligation: control:audit_log.
2. `rule:deny_ml_restricted` — Deny role:ml_engineer from read on
   res:hr_records (required_clearance would be 4; role lacks it).
3. `rule:so_permit_restricted_train` — Permit role:security_officer to
   export res:hr_records for training only with required_clearance 5 and
   obligations control:mfa, control:encryption_at_rest.
