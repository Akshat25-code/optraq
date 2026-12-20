# Security Policy

## Supported Versions

| Version | Supported |
|---|---|
| `1.0.x` | ✅ Supported |
| `< 1.0.0` (pre-release) | ❌ Unsupported — upgrade to `v1.0.0`+ |

## Reporting a Vulnerability

**Do NOT open a public GitHub issue for security vulnerabilities.**

Because OPTRAQ executes untrusted user/LLM-generated code inside hardened Docker sandboxes and handles encrypted BYOK API keys, please report any suspected vulnerability privately through one of the following channels:

1. **GitHub Security Advisories (Preferred):**
   Submit a private report at [https://github.com/Akshat25-code/optraq/security/advisories/new](https://github.com/Akshat25-code/optraq/security/advisories/new).
2. **Email:**
   Send details (encrypted or plain text, without live production credentials) to **support@aicodeoptimizerpromax.com** with the subject `[SECURITY] OPTRAQ Vulnerability Report`.

### What to Include
- Affected component (e.g., `server/services/execution/docker_runner.py`, `server/core/security.py`, `server/api/oauth_routes.py`).
- Reproduction steps or a minimal proof-of-concept payload.
- Impact assessment (e.g., sandbox escape, SSRF, auth/CSRF bypass, secret exposure).

### Response Process
- **Acknowledgment:** Within **48 hours** of report receipt.
- **Triage & Assessment:** Within **5 business days**, with severity classification and reproduction confirmation.
- **Remediation & Disclosure:** Patches are developed in a private security advisory fork, verified with regression tests (e.g., `server/tests/test_sandbox_escape.py`), and released with a CVE/advisory credit upon user opt-in.

## Security Design Invariants

OPTRAQ enforces the following defensive boundaries (see [`ARCHITECTURE.md`](ARCHITECTURE.md)):
- **Production Sandbox Fail-Closed:** `APP_ENV=production` refuses startup without `USE_DOCKER_SANDBOX=1` (`--network none`, `--read-only`, `--cap-drop=ALL`, `--pids-limit=64`, 128 MB RAM cap).
- **Secrets & Keys at Rest:** BYOK API keys and OAuth tokens are encrypted using Fernet (`AES-128-CBC + HMAC-SHA256`) derived from `JWT_SECRET_KEY`; code stored in sessions/projects passes through `secret_scanner.redact_for_storage`.
- **Auth & Transport:** HTTPOnly + `SameSite` cookies, CSRF header enforcement on cookie-authenticated mutations, and HSTS + HTTP->HTTPS redirects in production.
