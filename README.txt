RARITY RUSH — RAILWAY / POSTGRESQL EDITION

DEPLOY TO RAILWAY
1. Extract this ZIP. Upload the files (including Dockerfile and railway.json) to the root of a PRIVATE GitHub repository. The repository contains the private answer bank; do not make it public.
2. In Railway, create a project and deploy from that GitHub repository.
3. Add a PostgreSQL database service in the same project.
4. Open the WEBSITE service's Variables tab. Add DATABASE_URL with the value ${{Postgres.DATABASE_URL}} (replace Postgres with the exact database service name if different). Use the private connection, not DATABASE_PUBLIC_URL.
5. Deploy/redeploy the website service. Dockerfile installs psycopg and builds the public HTML. railway.json sets the start command, one replica, and /health. The server binds to Railway's PORT and creates database tables automatically.
6. In the WEBSITE service, Settings > Networking > Generate Domain. Visit your HTTPS domain and sign up. Check /health for {"status":"ok"}.
No SQLite file or real credentials are included. Railway deployment fails if DATABASE_URL is missing instead of silently using disposable SQLite storage.

OPTIONAL ADMIN
Admin access is disabled by default. In the WEBSITE service's Variables tab set RR_ADMIN_EMAIL to the email you will use for your separate test account, and RR_ADMIN_PASSWORD to a private random password of at least 20 characters (maximum 128 for the UI). You can generate one locally with: python -c "import secrets; print(secrets.token_urlsafe(32))"
Redeploy, register or log in to the designated account, open Settings > Unlock admin panel, and enter that private password. The old admin123 password has been removed. Never share the secret or commit it to GitHub. Email ownership verification is not implemented; the separate strong password is also required. Unlocking permanently flags the account as a test account. Test accounts are excluded from the official leaderboard and match only other test accounts in ranked mode. Their games are unrated. The answer inspector only receives answers to the current test round from the server. Locking the panel does not clear the test-account flag. Use a separate ordinary account for genuine ranked competition.

LOCAL DEVELOPMENT
Run python server.py and open http://127.0.0.1:8000. If DATABASE_URL is not set, the application creates a local SQLite file. If using PostgreSQL locally, first install dependencies with python -m pip install -r requirements.txt and set DATABASE_URL. python build.py rebuilds index.html from template.html and public category metadata. Opening index.html directly no longer supports solo play: every round is validated server-side. Existing local SQLite files are not automatically imported into PostgreSQL. A previous SQLite file can still be used in local SQLite mode; its schema is updated automatically. Do not upload it to GitHub.

FEATURES AND LIMITATIONS
150 categories, English/Serbian UI, 1,695 Serbian answer equivalents, animated seascape, rank emblems, accounts, password changes, solo, private rooms, ranked 1v1, Elo and leaderboard. Accounts, email addresses, password hashes, ratings, wins, games and the admin test flag persist in PostgreSQL. Sessions, live rooms and matchmaking queues remain in memory; redeploying disconnects players and interrupts active matches. Use one replica and disable sleeping/serverless mode for uninterrupted matches. Personal bests and language preferences remain in browser storage. Match history, email verification and password recovery are not implemented. Moving the answer bank off the public HTML reduces casual cheating, but does not prevent automated guessing or collecting answers from repeated rounds. The HTTP server is a small single-process implementation, not a fully hardened high-traffic production service. Set up backups, review privacy/security and rate limits before a large public release.

VALIDATION
Python compilation and JavaScript syntax checks passed. Local SQLite-mode tests passed for registration, login, duplicate usernames, settings, solo scoring, repeated answers, private rooms, ranked Elo, admin isolation, and persistence. Live PostgreSQL and Railway deployment have not been tested in this environment. Browser navigation was blocked by the environment, so end-to-end browser behavior remains unverified.
