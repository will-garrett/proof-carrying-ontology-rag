# POL-RW-009: Remote Work Data Handling

**Document type:** policy  
**Version:** 1.0  
**Effective:** 2024-09-01

## Roles

- Role `role:remote_employee` clearance_level 1, member of org:product.

## Resources

- Resource `res:laptop_cache` classification=internal, owner org:product,
  retention_days=90.

## Rules

1. `rule:remote_read_cache` — Permit role:remote_employee to read
   res:laptop_cache with required_clearance 1. Obligation: control:disk_encryption.
2. `rule:prohibit_share_confidential` — Prohibition banned_action=share for
   banned_classification=confidential.

## Controls

- `control:disk_encryption` type=endpoint_security severity=high.
