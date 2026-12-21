# RFC-BG-006: Break-Glass Emergency Access

**Document type:** rfc  
**Version:** 0.9  
**Effective:** 2024-06-01

## Purpose

Emergency access may temporarily elevate privileges but MUST NOT permanently
lower clearance requirements on restricted resources.

## Roles

- Role `role:oncall` clearance_level 3, member of org:platform.
- Role `role:incident_commander` clearance_level 5, member of org:security.

## Rules

1. `rule:oncall_read_prod` — Permit role:oncall to read res:prod_k8s with
   required_clearance 3. Obligation: control:audit_log.
2. `rule:ic_admin_breakglass` — Permit role:incident_commander to admin
   res:prod_k8s with required_clearance 5. Condition: "incident_ticket != null".
   Obligations: control:mfa, control:audit_log.

## Exception grants

ExceptionGrant `exc:bg_2024q2` applies to rule:ic_admin_breakglass,
expires_on 2024-12-31, approved_by actor:sam_ops.
