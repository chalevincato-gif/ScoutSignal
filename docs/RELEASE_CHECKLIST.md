# Public release checklist

Complete this checklist against the intended release commit. Label the reduced v0.3.5 comparison as complete and frozen, the original five-arm matrix as incomplete, and independent human ratings as pending. Verify the review gate before claiming human validation or adopting a new research default. [Human review guide](HUMAN_REVIEW_GUIDE.md)

## Final sprint status

| Status | Evidence and remaining gate |
| --- | --- |
| Passed | Frontend release-candidate checks and six browser captures. The README and portfolio link the genuine local demo screens. [Demo verification](DEMO_RELEASE_CHECK.md) · [Portfolio review](PORTFOLIO_FINAL_REVIEW.md) |
| Passed within local scope | Dependency advisory checks, Python dependency integrity, working-tree artifact scan and Compose configuration validation. [Security audit](FINAL_SECURITY_AUDIT.md) · [Deployment verification](DEPLOYMENT_VERIFICATION.md) |
| Blocked locally | Initial commit awaits authorized repository metadata writes. Docker and PostgreSQL runtime rehearsal and image advisory review await a host with Docker Engine. [Git readiness](GIT_RELEASE_READINESS.md) · [Deployment verification](DEPLOYMENT_VERIFICATION.md) |
| Pending owner action | License and notice approval, final staged-tree and history review, security sign-off, two independent reviews with separate owner verification, and explicit publication authorization. [Release operations](FINAL_RELEASE_OPERATIONS.md) |

- [ ] **Security.** Review authentication, tenant isolation, CSRF, monitoring egress, deployment defaults and failure redaction. Resolve deployment blockers before exposing any instance. [Security review](SECURITY_REVIEW.md)
- [ ] **Secrets and private artifacts.** Scan the staged tree and all history intended for publication. Confirm the environment template contains placeholders, runtime paths remain ignored, and backups, databases, raw exports, blind review packets, model files and real account information are absent. Review candidate images and Git author metadata for unintended personal information.
- [ ] **Documentation.** Check relative links from a clean checkout. Verify README setup, architecture and demo steps. Match historical benchmark metrics to the v0.3.3 diagnosis and label planned capabilities. [Release notes](RELEASE_NOTES.md)
- [ ] **Licensing.** Have the owner choose a project license, confirm contributor rights and third-party obligations, and add the approved license and applicable notices. [License options](LICENSE_OPTIONS.md)
- [ ] **Dependencies.** Review Python constraints, the npm lockfile and container base images. Run dependency and image advisory checks before release, and record version and licensing decisions.
- [ ] **Docker.** Verify Compose configuration on a host with Docker Engine, then smoke-test build, startup, persistence, health and shutdown with disposable data. Review production overrides separately. [Deployment review](DEPLOYMENT_REVIEW.md)
- [ ] **Migrations.** Verify a blank SQLite database and a dedicated PostgreSQL database reach Alembic head. Exercise supported upgrades with disposable fixtures and verify restore procedures away from experimental data.
- [x] **Screenshots.** Captured all six redesigned views with synthetic data and reviewed them for private information and unsupported claims. [Demo verification](DEMO_RELEASE_CHECK.md)
- [ ] **Tests.** Run backend, frontend, lint, type, build and migration checks against the release candidate. Keep benchmark and Ollama runs outside routine CI. [CI plan](CICD_PLAN.md)
- [ ] **Git and GitHub.** Restore authorized Git metadata writes, review and commit the release tree, then check author metadata, commit history and branch settings. Create the remote, upload code and publish the release only after explicit approval.
