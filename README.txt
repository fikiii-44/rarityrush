RARITY RUSH — RAILWAY / POSTGRESQL EDITION

DEPLOY TO RAILWAY
1. Extract this ZIP. Upload the files (including Dockerfile and railway.json) to the root of a PRIVATE GitHub repository. The repository contains the private answer bank; do not make it public.
2. In Railway, create a project and deploy from that GitHub repository.
3. Add a PostgreSQL database service in the same project.
4. Open the WEBSITE service's Variables tab. Add DATABASE_URL with the value ${{Postgres.DATABASE_URL}} (replace Postgres with the exact database service name if different). Use the private connection, not DATABASE_PUBLIC_URL.
5. Deploy/redeploy the website service. Dockerfile installs psycopg and builds the public HTML. railway.json sets the start command, one replica, and /health. The server binds to Railway's PORT and creates database tables automatically.
6. In the WEBSITE service, Settings > Networking > Generate Domain. Visit your HTTPS domain and sign up. Check /health for {"status":"ok"}.
No SQLite file or real credentials are included. Railway deployment fails if DATABASE_URL is missing instead of silently using disposable SQLite storage.

AUTOMATIC PUBLIC TEST ACCOUNTS
Register a separate account with password admin123, or sign in to an existing account using its actual admin123 password. The account is permanently flagged as a test account and the test admin panel opens automatically in Settings. No RR_ADMIN_EMAIL or RR_ADMIN_PASSWORD variables are required for this sandbox. The fixed password is public; do not use a personal email or reuse real passwords. It grants only own-account test Elo editing and current-round answer inspection, not access to anyone else's account, account data, or official leaderboard. Test accounts cannot join normal private rooms or match normal ranked accounts. All test ranked games are unrated. Locking the panel does not clear the test flag. Anyone can create a test account, so anyone can collect the answer bank by playing test rounds; this edition is intended for testing, not a cheat-resistant public competitive launch. Remove the fixed password feature before a competitive launch. Existing optional designated-admin credentials are still supported with the original strong-password and email checks.

LOCAL DEVELOPMENT
Run python server.py and open http://127.0.0.1:8000. If DATABASE_URL is not set, the application creates a local SQLite file. If using PostgreSQL locally, first install dependencies with python -m pip install -r requirements.txt and set DATABASE_URL. python build.py rebuilds index.html from template.html and public category metadata. Opening index.html directly no longer supports solo play: every round is validated server-side. Existing local SQLite files are not automatically imported into PostgreSQL. A previous SQLite file can still be used in local SQLite mode; its schema is updated automatically. Do not upload it to GitHub.

FEATURES AND LIMITATIONS
150 categories, English/Serbian UI, 1,695 Serbian answer equivalents, animated seascape, rank emblems, accounts, password changes, solo, private rooms, ranked 1v1, Elo and leaderboard. Accounts, email addresses, password hashes, ratings, wins, games and the admin test flag persist in PostgreSQL. Sessions, live rooms and matchmaking queues remain in memory; redeploying disconnects players and interrupts active matches. Use one replica and disable sleeping/serverless mode for uninterrupted matches. Personal bests and language preferences remain in browser storage. Match history, email verification and password recovery are not implemented. Moving the answer bank off the public HTML reduces casual cheating, but does not prevent automated guessing or collecting answers from repeated rounds. The HTTP server is a small single-process implementation, not a fully hardened high-traffic production service. Set up backups, review privacy/security and rate limits before a large public release.

VALIDATION
Python compilation and JavaScript syntax checks passed. Local SQLite-mode tests passed for registration, login, duplicate usernames, settings, solo scoring, repeated answers, private rooms, ranked Elo, admin isolation, and persistence. Live PostgreSQL and Railway deployment have not been tested in this environment. Browser navigation was blocked by the environment, so end-to-end browser behavior remains unverified.

BALKAN JOURNEY UPDATE
=====================
Upload these files over the previous Railway repository. Keep DATABASE_URL and
existing PostgreSQL service; the new daily_runs table is created automatically.
No local SQLite account database is included. Keep one replica: rooms and
matchmaking are still in server memory. New daily attempts persist in PostgreSQL.

Modes:
- Balkan Journey: 8 stops, 25 seconds per question, one accepted answer; 5/15/35/80/150 km based on curated rarity. Repeatable. Route and distances are game progression, not real driving directions.
- Daily 8: same categories for all players in the same language on each UTC day;
  signed-in players get one official attempt per language per UTC day. Test
  accounts are excluded from the daily board. An unfinished attempt after a
  server restart is not recoverable; no second attempt is awarded.
- Teams: 4, 6 or 8 players, randomly balanced teams, combined scores.
- World Cup: private 4/8/16/32-player single-elimination knockout; each pair
  competes on the same category, winner advances.
- Category Draft: 2–8 players take turns selecting categories; 15-second pick
  timer, automatic pick on timeout. Then play the selected rounds.
- Elimination: 2–16 players; lowest round score is eliminated each round.
Tie-break in knockout/elimination: earliest last accepted answer in that round
(or the seeded room order when tied with no accepted answer).
New multiplayer modes use invite codes, not public matchmaking or Elo.
The Serbian language uses a dedicated 250-category bank (101 standalone topics
and 149 letter/length variants). English retains the existing 150 categories.
Accepted answers support Latin and Cyrillic Serbian; curated banks are finite
and not exhaustive, and rarity is not yet calculated from live answer statistics.

Tests: python test_modes.py runs local backend tests against a temporary SQLite
file. Browser rendering and answer entry were tested with a local Python API
bridge (the environment blocks direct browser navigation to localhost).
Live Railway/PostgreSQL and full multi-client browser play remain unverified.
