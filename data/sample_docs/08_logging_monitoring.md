# POL-LOG-008: Security Logging and Monitoring

**Document type:** policy  
**Version:** 1.4  
**Effective:** 2024-08-01

## Resources

- Resource `res:siem_store` classification=restricted, owner org:security,
  retention_days=2555.

## Roles

- Role `role:soc_analyst` clearance_level 4, member of org:security.

## Rules

1. `rule:soc_read_siem` — Permit role:soc_analyst to read res:siem_store with
   required_clearance 4. Obligations: control:audit_log, control:encryption_at_rest.
2. `rule:deny_export_siem` — Deny export of res:siem_store for all roles below
   clearance 5 (condition_text: "clearance_level < 5").

## Obligations

- Obligation `obl:siem_encrypt` obligated_control control:encryption_at_rest
  applies_to_rule rule:soc_read_siem.
