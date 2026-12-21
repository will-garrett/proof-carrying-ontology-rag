# POL-TPS-005: Third-Party Data Sharing

**Document type:** policy  
**Version:** 1.1  
**Effective:** 2024-05-10

## Organizations

- Organization `org:vendor_ops` type=vendor_management.

## Roles

- Role `role:vendor_manager` clearance_level 3, member of org:vendor_ops.

## Resources

- Resource `res:partner_feed` classification=internal, owner org:vendor_ops,
  retention_days=180.

## Rules

1. `rule:vendor_export_partner` — Permit role:vendor_manager to **export**
   res:partner_feed with required_clearance 3. Obligation: control:dpa_signed.
2. `rule:prohibit_export_restricted` — Prohibition banned_action=export for
   banned_classification=restricted.

## Controls

- `control:dpa_signed` type=contractual severity=high.
