# RFC-PAM-003: Privileged Access Management

**Document type:** rfc  
**Version:** 1.2  
**Effective:** 2024-03-01

## Scope

Privileged **admin** actions on production systems require clearance level 4+
and MFA.

## Actors and roles

- Actor `actor:sam_ops` email=sam.ops@acme.example has_role role:sre_lead.
- Role `role:sre_lead` clearance_level 4, member of org:platform.

## Resources

- Resource `res:prod_k8s` classification=confidential, owner org:platform,
  retention_days=180.

## Rules

1. `rule:sre_admin_prod` — Permit role:sre_lead to **admin** res:prod_k8s
   with required_clearance 4. Obligations: control:mfa, control:audit_log.
2. `rule:deny_write_without_mfa` — Deny write on res:prod_k8s unless MFA
   control is satisfied (condition_text: "mfa_verified == true").
