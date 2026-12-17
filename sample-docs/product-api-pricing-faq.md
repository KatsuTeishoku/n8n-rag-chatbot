# Product API — Pricing & Technical FAQ
*Sample document — fictional product "Northwind Data API". Last updated November 2026. Owner: Product Management.*

## Plans and Rate Limits
- **Free plan:** 60 requests per minute and 10,000 requests per month, community support only.
- **Pro plan (USD 49/month):** 600 requests per minute and 1,000,000 requests per month.
- **Enterprise plan:** custom limits starting at 3,000 requests per minute.
Requests above the limit return HTTP **429** with a `Retry-After` header.

## Webhook Retry Schedule
Failed webhook deliveries (non-2xx response or timeout after **10 seconds**) are retried **5 times** with exponential backoff: after 1 minute, 5 minutes, 30 minutes, 2 hours, and 12 hours. After the fifth failed retry the event is moved to the dead-letter queue and kept for **7 days**. Every webhook is signed with an HMAC-SHA256 signature in the `X-NW-Signature` header.

## SLA Tiers
- Free: no uptime SLA.
- Pro: **99.5%** monthly uptime, support response within 1 business day.
- Enterprise: **99.95%** monthly uptime with service credits of 10% of the monthly fee per 0.1% below target, and 1-hour support response for critical issues.

## Deprecation Policy
API versions are supported for at least **12 months** after a successor version is released. Customers receive a deprecation notice at least **6 months** before an endpoint is removed, and deprecated endpoints return a `Sunset` header with the removal date.
