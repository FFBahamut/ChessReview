# Security Policy

## Local-First Security Model

ChessReview is designed strictly as a **local desktop tool**:
- The HTTP server binds to **`127.0.0.1`** by default and should **not** be exposed directly to the public internet.
- It makes **no external network requests** at runtime (no CDNs, remote fonts, APIs, or telemetry).
- The configured UCI engine runs as a local subprocess with stdin/stdout pipes only.

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities.

Instead, report vulnerabilities privately via **GitHub Security Advisories** (Repository → **Security** → **Report a vulnerability**) or contact the repository owner (`FFBahamut`) directly through GitHub.

Include:
- Affected file(s) or endpoint(s)
- Steps to reproduce or a proof of concept
- Potential impact

You can expect an acknowledgment within a few days and a fix once validated.
