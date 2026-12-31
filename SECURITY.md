# Security Policy

## Scope
GridForge is an **offline simulation benchmark and static dashboard** — it must never be connected to live electrical equipment.

## Reporting a Vulnerability
If you discover a security issue in the Python code, dependencies, GitHub Actions workflows, or static dashboard (e.g., CSP bypass, XSS, supply-chain issue):
- Please **do not** open a public issue with exploit details.
- Report it privately via **GitHub Security Advisories** (`Security → Advisories → Report a vulnerability` on `Ashikur14r/GridForge`).
- We aim to acknowledge reports within 72 hours and ship a fix or mitigation promptly.

## Security Controls
- Strict `Content-Security-Policy`: `script-src 'self'`, `style-src 'self'`, `font-src 'self'` (zero `'unsafe-inline'`).
- Whitelisted Vercel `outputDirectory: "site"` (raw experiment outputs are not served).
- Automated `pip-audit` and `npm audit` checks run in CI.
