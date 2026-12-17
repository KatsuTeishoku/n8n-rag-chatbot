# IT Security Incident Response Runbook
*Sample document — fictional company "Northwind Labs PH". Version 2.4. Owner: Security Engineering.*

## 1. Severity Levels and SLAs
- **P1 – Critical** (active breach, customer data exposure, full outage): acknowledge within **15 minutes**, mitigation update every 30 minutes, resolution target **4 hours**.
- **P2 – High** (partial outage, compromised single account): acknowledge within **1 hour**, resolution target **24 hours**.
- **P3 – Medium** (suspicious activity, phishing reported): acknowledge within **4 hours**, resolution target **3 business days**.
- **P4 – Low** (policy questions, hardening tasks): acknowledge within **1 business day**, resolution target **10 business days**.

## 2. Credential Rotation Steps
1. Revoke the exposed credential immediately in the secrets manager.
2. Issue a new credential and update dependent services through the CI/CD secret store, never by editing servers by hand.
3. Invalidate all active sessions and API tokens issued with the old credential.
4. Review access logs for the previous **72 hours** for misuse.
5. Record the rotation in the incident ticket with timestamps.

## 3. Escalation Contacts
- First responder: on-call Security Engineer via PagerDuty rotation "sec-oncall".
- P1 and P2 incidents escalate to the **Head of Security, Maria Santos**, and the CTO within 30 minutes.
- Incidents involving personal data must be reported to the **Data Protection Officer** within **24 hours**, and to the National Privacy Commission within **72 hours** if notifiable.

## 4. Password and MFA Rules
Passwords must be at least **14 characters** long and are checked against breached-password lists. Password rotation is only forced after a suspected compromise. **MFA is mandatory** for all employees; hardware security keys (FIDO2) are required for administrators and production access. SMS-based MFA is not allowed.
