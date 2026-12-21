# FIXTURE: Deliberately Invalid Clearance Grant

**Document type:** policy  
**Version:** 0.0-invalid  
**Effective:** 2099-01-01

## Intent

This fixture is intentionally SHACL-invalid. It asserts that a low-clearance
intern may **read** a **restricted** SIEM store — violating the clearance
gate (restricted requires clearance_level >= 4) and using an illegal
retention_days of 0.

## Invalid assertions

- Role `role:intern` clearance_level **1**, member of org:product.
- Resource `res:siem_store` classification **restricted**, retention_days **0**
  (illegal: must be >= 1).
- Permission `perm:intern_read_siem` — effect Permit, action read,
  granted_to role:intern, on_resource res:siem_store.
- Rule `rule:intern_read_siem` — Permit role:intern to read res:siem_store
  with required_clearance **1** (too low for restricted).
