# STD-API-007: API Key and Service Account Standard

**Document type:** standard  
**Version:** 3.0  
**Effective:** 2024-07-01

## Actors

- Actor `actor:billing_svc` email=billing-svc@acme.example has_role role:service_billing.

## Roles

- Role `role:service_billing` clearance_level 2, member of org:finance.

## Resources

- Resource `res:billing_api` classification=confidential, owner org:finance,
  retention_days=365.

## Rules

1. `rule:svc_read_billing` — Permit role:service_billing to read res:billing_api
   with required_clearance 2. Obligation: control:api_key_rotation.
2. `rule:deny_svc_delete` — Deny role:service_billing from delete on
   res:billing_api.

## Controls

- `control:api_key_rotation` type=credential_hygiene severity=high.
- Organization `org:finance` type=business_unit.
