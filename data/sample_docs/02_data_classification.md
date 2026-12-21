# POL-DC-010: Data Classification Standard

**Document type:** policy  
**Version:** 2.1  
**Effective:** 2024-02-15

## Purpose

All Acme data assets MUST be labeled with exactly one of: public, internal,
confidential, or restricted.

## Classification rules

- Resource `res:hr_records` is **restricted**, owned by `org:hr`, retention 2555 days.
- Resource `res:product_roadmap` is **internal**, owned by `org:product`, retention 730 days.
- Resource `res:marketing_site` is **public**, owned by `org:marketing`, retention 30 days.

## Roles

- Role `role:hr_admin` clearance_level 4, member of org:hr.
- Role `role:marketer` clearance_level 1, member of org:marketing.

## Rules

1. `rule:hr_admin_read_hr` — Permit role:hr_admin to read res:hr_records
   (required_clearance 4). Obligation: control:encryption_at_rest.
2. `rule:prohibit_public_restricted` — Prohibition: banned_action=share for
   banned_classification=restricted.

## Controls

- `control:encryption_at_rest` type=encryption severity=critical.
