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

AUTOCORRECT AND INSTANT ROUND END
- Exact answers, aliases, Serbian diacritics and Cyrillic are checked first. A unique small spelling error can be corrected server-side. Ambiguous matches and short-word typos are rejected.
- Balkan Journey and Daily 8 now allow one submission (correct or incorrect); the round ends immediately, with a 2.5-second result screen before the next question. Incorrect answers earn zero distance. Classic and multiplayer multi-answer timers are unchanged.
- Upload all files and redeploy. Existing DATABASE_URL and PostgreSQL tables remain unchanged.
- Run python test_autocorrect.py and python test_modes.py for local backend checks.

COMPETITIVE / BALKAN ROUTE UPDATE
Deploy by replacing the old project files (including Dockerfile and the new
competitive.py), committing and pushing to GitHub. Keep the existing Railway
DATABASE_URL and one server replica. The added rr_* tables are initialized
on startup; users, email addresses, existing Elo, lifetime wins and daily
records are preserved. No historical answer or streak data is invented.

Season 1 starts on first deployment of this update, lasts 60 days (UTC), and
rolls over on a server request after ongoing official ranked matches finish.
Ratings move halfway toward 1000 at rollover, lifetime wins and best streak
stay, and the previous season's results are archived. Top 250 qualification
requires five official matches that season. Current streak resets on a draw,
loss or season rollover. Clans are invite-only, up to 20 members, and earn
3 points per official ranked win or 1 per draw; points remain with the clan.
Clan owner can rotate invite codes; ownership transfers if the owner leaves.
Test accounts do not enter official leaderboards, clans or rarity statistics.

Spectator mode displays public ranked match names and completed-round scores
and themes only, not current themes or live answers. Active rooms still live
in memory and reset when the process restarts.

Real rarity uses accepted answer observations from completed rounds, at most
one observation per account/category/answer/UTC day. At 100 observations from
at least 10 distinct regular accounts, answer share becomes scoring: >=20%
1 pt, >=10% 2 pts, >=5% 3 pts, >=1% 4 pts, <1% 5 pts. Before that, curated
values apply. Ratings use a snapshot at match start; each daily challenge
uses the first persisted snapshot of that language/date. The statistics page
shows real category sample counts; accepted answers show their historical
share. This is not yet a comprehensive anti-Sybil/anti-cheat system.

Balkan route: 14 milestones in Serbia, North Macedonia and Albania; plains,
rivers, towns, mountains, lakes, coast, dusk/night and rain. Distances are
fictional game milestones, not real driving distances. Original pixel scenes.

Tests: test_modes.py, test_autocorrect.py and test_competitive.py passed with
SQLite. Chromium UI smoke tests passed using a local API bridge (external
navigation blocked). PostgreSQL/Railway deployment not tested live.

STAFF CONSOLE UPDATE
--------------------
Replace project files, including staff.py, staff.js and the Dockerfile. Keep DATABASE_URL and your existing PostgreSQL service. New tables initialize automatically.
In Railway > rarityrush > Variables, set RR_OWNER_EMAIL to the email of a dedicated regular owner account and RR_OWNER_SECRET to a unique random secret of at least 20 characters (not the account password). Deploy, sign in/register the owner account with a strong private account password, click Staff in the account header and enter the owner secret. Staff permissions for additional regular accounts are granted by the Owner under Staff roles using the player ID shown in Players. Never share the owner secret or commit it. The admin123 password remains restricted to test accounts; do not use it for actual staff.
Staff features: Overview, player search and punishments, temporary/permanent bans, Elo and titles, session revocation, live match management and completed history, custom test rooms, official knockout lobby creation (assign a regular host; up to 128 players; host must start full bracket), question/alias/rarity editing, soft deletion, JSON import, autocorrect exceptions, automatic rejected-answer review, real counts, season duration/K/reset/thresholds/Top250 eligibility, end season, season winner title, clan editing and verified labels/reward titles, public announcements, maintenance (blocks new games), registration switch, disabled modes, journey event multipliers, timers, custom route and distance, daily category overrides (next not-yet-started daily), background color treatments, PNG rank icon overrides and Serbian translation overrides, manual anti-cheat review, role permissions, and audit records. Most settings and question editing use JSON forms. The owner secret is separate from the account password. All staff accounts are barred from official ranked play and their games are unrated; use a separate test account to experiment. Staff cannot edit a category in a live room or today's frozen daily challenge. Data such as registration time and match history is recorded from this version onward. Dashboard online count is activity within 5 minutes, not a websocket count. Existing active sessions and rooms remain in memory and reset on restart. Public settings refresh on reload. A permanent ban is -1 minutes, 0 removes restrictions.
Limitations: no live PostgreSQL deployment verification, no 128-person load test, no refunds of completed matches, no full translation of every new staff field; historical match data is not backfilled. Background presets are color treatments, not four new scenes. Clan tournaments use the official tournament lobby, not a separate clan-vs-clan bracket; rewards are titles, not a separate item/XP system. Anti-cheat flags are review signals only. Owner unlock and all ten staff tabs were checked in Chromium via a local API bridge; server regression tests and staff permissions passed with SQLite. Use a PostgreSQL backup before updating production. No database or secrets included in this ZIP.


ZERO-CONFIG OWNER SETUP (alternative to RR_OWNER_EMAIL and RR_OWNER_SECRET)
Leave both owner variables unset. On startup the server prints a private, random ONE-TIME OWNER SETUP CODE in deploy logs. Register or sign in to a regular account with a unique private password (not admin123). Click Staff and enter the code. Ownership is stored in the database by account ID, persists across redeploys, and is automatically enabled on subsequent logins. The code is invalidated on claim and rotated at any restart before claim. Never share the code or log screenshots containing it. Lock console requires re-entering the account password. Existing configured-owner mode remains supported. admin123 accounts stay isolated test accounts.
