# InsightIQ database (MySQL 8 + MySQL Workbench)

The database is created **only** by `InsightIQ_Database.sql`, which you run yourself in
MySQL Workbench. The Flask application never creates, drops or changes the database: it
only connects to the database that already exists.

## What the script creates

| Table | Purpose |
|---|---|
| `users` | Registered accounts. Passwords are stored as hashes. `email` is UNIQUE. |
| `datasets` | One row per uploaded file (owner, stored file name, status, column mapping, cleaning log). |
| `analysis_history` | Timeline of uploads, cleanings, KPI snapshots, AI insight requests and reports. |
| `reports` | Generated PDF and Excel reports. |
| `saved_queries` | Questions asked to the AI assistant and the answers. |

Relationships: one user has many datasets. Every other table points to its user and its dataset.
All foreign keys use `ON DELETE CASCADE`: deleting a dataset removes its history, reports and
saved questions; deleting a user removes everything of that user.

The script also adds one **demo account** so you can log in immediately:
`demo@example.com` / `Demo@12345`. Delete it before any public deployment:
`DELETE FROM users WHERE email = 'demo@example.com';`

The script is **safe to run again**: it contains no DROP, TRUNCATE or DELETE statements.

## Step by step (Windows)

1. Make sure MySQL Server 8 is running. In PowerShell: `Get-Service -Name "MySQL*"` must show
   `Running`. If it says `Stopped`, open PowerShell **as Administrator** and run
   `Start-Service MySQL80`.
2. Open **MySQL Workbench**.
3. On the home screen double-click your local connection (usually **Local instance MySQL80**) and
   enter your MySQL password. A query window opens.
4. Menu **File > Open SQL Script...** and choose `database\InsightIQ_Database.sql`.
5. Click the **yellow lightning-bolt** button (Execute) to run the **complete** script
   (do not select only part of it).
6. Look at the **Output** panel at the bottom: every line must say **OK**. The last result grid
   lists the tables.
7. In the left **SCHEMAS** panel click the refresh icon, expand **insightiq > Tables**. You must see
   exactly five tables: `analysis_history`, `datasets`, `reports`, `saved_queries`, `users`.
8. Optional check, in a new query tab:

   ```sql
   USE insightiq;
   SELECT table_name, constraint_name, delete_rule
   FROM information_schema.referential_constraints
   WHERE constraint_schema = 'insightiq';
   ```
   You should see 7 foreign keys, all with `CASCADE`.

## Optional: a dedicated MySQL user instead of root

Using `root` works, but a limited user is safer. In Workbench, connected as root, run:

```sql
CREATE USER 'insightiq_user'@'localhost' IDENTIFIED BY 'CHOOSE_A_STRONG_PASSWORD';
GRANT ALL PRIVILEGES ON insightiq.* TO 'insightiq_user'@'localhost';
FLUSH PRIVILEGES;
```

Then put `DB_USER=insightiq_user` and your password into `.env`.

## Running the automated tests (optional)

The tests use a **separate** database called `insightiq_test` (your real data is never touched).
They build it from the same SQL file. The MySQL user in `.env` therefore needs permission to
create it. `root` already can. For `insightiq_user`, run once as root:

```sql
GRANT ALL PRIVILEGES ON insightiq_test.* TO 'insightiq_user'@'localhost';
FLUSH PRIVILEGES;
```

Then: `python -m pytest`. If MySQL is not reachable, database tests are skipped with a message.

## Common problems

| Message | Meaning | Fix |
|---|---|---|
| `Error 1045 Access denied` | Wrong user or password | Check `DB_USER` / `DB_PASSWORD` in `.env`. |
| `Error 2003 Can't connect` | MySQL is stopped or wrong port | `Start-Service MySQL80`; check `DB_PORT`. |
| `Error 1049 Unknown database` | The script was not run yet | Run `InsightIQ_Database.sql` (steps above). |
| `Error 1044 Access denied for user ... to database` | The user has no rights on `insightiq` | Run the `GRANT` line above as root. |
| Output shows a red error on the `JSON` column | A very old MySQL (before 5.7) | Install MySQL 8. |
