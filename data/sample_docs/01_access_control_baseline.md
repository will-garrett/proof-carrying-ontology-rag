# RFC-AC-001: Access Control Baseline

**Document type:** rfc  
**Version:** 1.0  
**Effective:** 2024-01-01

## Summary

This RFC establishes the baseline access-control model for Acme Corp data
systems. Every resource MUST carry a data classification, and every role MUST
carry a numeric clearance level from 0 (guest) through 5 (security officer).

## Organizations and roles

- Organization `org:security` (Security Office) owns restricted systems.
- Role `role:analyst` has clearance level 2 and is a member of Security Office.
- Role `role:security_officer` has clearance level 5.

## Resources

- Resource `res:customer_db` is classified **confidential**, owned by Security
  Office, retention 365 days.
- Resource `res:public_docs` is classified **public**, retention 90 days.

## Rules

1. Rule `rule:analyst_read_customer` — **Permit** role:analyst to **read**
   res:customer_db when required_clearance is 2. Obligation: control:audit_log.
2. Rule `rule:deny_guest_export` — **Deny** any guest-equivalent role from
   **export** of confidential resources.

## Controls

- ComplianceControl `control:audit_log` type=audit severity=high.
- ComplianceControl `control:mfa` type=authentication severity=critical.
