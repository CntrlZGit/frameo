# FRAMEO — Enzonic production deployment

Validated on 2026-12-08. Developed by CntrlZ.

## Environment

- Public URL: https://frameo.enzonic.dev
- Deployment branch: `deployment/enzonic`. Do not merge into main without explicit authorization.
- Hosting: Enzonic free plan (512 MiB RAM, 100% CPU quota, 1 GiB disk); Python 3.14.10 at initial deployment.
- Reported hosting cost: EUR 0. Free provider limits and weekly hosting renewal remain operational constraints.
- Production entry point: `main.py`; installs dependencies from requirements.txt and runs one Uvicorn worker using SERVER_PORT (25852 at initial deployment).
- API prefix: /api/v1.
- SQLite catalog and separate user/integration cache databases under data/processed by default. Keep these files persistent; do not overwrite user or cache databases during code updates.

## Configuration and deployment

Use the isolated deployment worktree and scripts/build_deployment.py to build an allowlisted archive. Include the required catalog database separately. Never include secret values or private user databases in a distribution archive. Upload and extract the archive in the server root for the initial installation. For subsequent updates, replace only the required tracked files, preserving data and environment configuration.

Configure FRAMEO_API_ACCESS_TOKEN, GEMINI_API_KEY and TMDB_READ_ACCESS_TOKEN through server secrets, never in source control or client JavaScript. Enable FRAMEO_TMDB_ENABLED and FRAMEO_GEMINI_ENABLED explicitly. The production entry point defaults debug and API docs to disabled. Public TMDB reads and authenticated Gemini browser requests use the deployment-specific browser access policy; standalone API shared-token requirements are preserved.

Restart after Python changes or JavaScript releases so main.py recomputes the module graph revision. Verify the X-Frameo-Frontend-Revision response header, the HTML module entry path /release/<revision>/js/app.js, and hashes of updated assets. If an old browser document persists, use a fresh private window or cache-busting entry URL, then confirm the actual module path before testing Gemini. Do not equate server-side file hashes with the browser's loaded module version.

## Validation evidence

- User-reported local pytest run on deployed code checkpoint 52fe22f: 5,430 passed, including six deployment security tests.
- Five isolated JavaScript logic checks passed with simulated services: identifier deduplication, initial result rendering, restoration without additional catalog calls, clear-history invalidation, logout invalidation. Not a complete browser test suite.
- User confirmed live HTTPS UI, TMDB artwork/metadata and Gemini recommendations.
- User confirmed AI recommendation cards remain after navigating away and returning using versioned module graph 64e651ed1074893c. Earlier attempts failed because the browser loaded the old unversioned module path.
- User confirmed favorites, watchlist, ratings and valid preferences survive a server restart and subsequent login.
- User ran five sequential HTTP requests per endpoint from their connection: 35/35 HTTP 200 on correct paths, no errors. An earlier run omitted /api/v1 and is excluded from successful-path metrics.

| Endpoint | Mean ms | Min ms | Max ms |
| --- | ---: | ---: | ---: |
| / | 159 | 122 | 241 |
| /api/v1/health | 98 | 91 | 114 |
| /api/v1/health/live | 94 | 88 | 104 |
| /api/v1/health/ready | 88 | 83 | 90 |
| /api/v1/movies/stats | 133 | 119 | 159 |
| /api/v1/movies/genres | 117 | 109 | 129 |
| /api/v1/movies | 796 | 723 | 895 |

These are basic sequential end-to-end HTTP measurements, not concurrent load tests, browser rendering benchmarks, long-term uptime measurements or Gemini latency measurements.

## Pending release work

Commit 1e5e16b adds an explicit client-side validation warning for overlapping preferred/excluded genres and other local preference validation errors. The user confirmed that saving non-overlapping selections succeeds. The warning improvement was deployed and its profile.js hash was verified against the local deployment copy on 2026-12-08. The new frontend revision is 977b7889e812b9c7. The warning itself has not yet been explicitly exercised in a real browser. The prior 5,430-test result applies to checkpoint 52fe22f; it is not a new test run on the subsequent profile.js change. Documentation-only commits do not require a server update.

Before wider portfolio publication, verify dataset redistribution/use conditions, review the public-facing documentation and free-tier provider limits, and obtain explicit authorization for any merge or publication action outside the deployment branch.

## Operations

Keep the server running for public availability; the local development PC can be off. Check the hosting panel and renew uptime as required by the free plan. Monitor resource usage and provider quotas. Back up persistent user data securely before any destructive deployment operation; never publish backups or secrets. If rollback is needed, restore the last validated application files and restart without replacing persistent databases.

Phase 34 core deployment and basic validation are complete as of this record. The deployed validation-message improvement is hash-verified; its browser behavior and broader release checks remain tracked for the next phase.
