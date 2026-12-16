# LapVerify on Render Free and Neon Free

The configuration was prepared and verified locally on 15 December 2026. The student subsequently deployed LapVerify and verified its demonstration records after redeploying on 16 December. The provisioning steps below document how to set up a fresh demonstration. [Live application](https://lapverify.onrender.com/) · [Final verification](../testing/final/final-testing-summary.md)

## Architecture and database separation

Render terminates public HTTPS and proxies HTTP to Gunicorn. Gunicorn runs `config.wsgi:application`. WhiteNoise serves the build's hashed Bootstrap, application and Django admin assets. Django uses a direct TLS connection to Neon PostgreSQL through `DATABASE_URL`. One worker and two threads keep connection and memory demand small for the demonstration. Connections close at the end of each request. [Render TLS](https://render.com/docs/tls) · [Render proxy behaviour](https://render.com/tutorials/web-service-vs-static-site/web-services) · [WhiteNoise Django configuration](https://whitenoise.readthedocs.io/en/stable/django.html)

Local development and the disposable testing guides continue to use `config.settings` and SQLite. The hosted settings use the existing models and migrations, with a fresh Neon database for fictional hosted data. Local SQLite records and accounts stay local. Redirects and secure cookies are enabled only in the hosted profile. An attempt to use local settings on Render fails at startup. [Hosted settings](../../src/config/settings_render.py) · [Local settings](../../src/config/settings.py)

## 1. Create the Neon database

1. In the Neon Console, create a **Free** project named `lapverify-demo`. Choose **AWS Europe (Frankfurt)** and **PostgreSQL 17** to match the locally verified major version. Select the `main` branch, then **Postgres database → Databases → Add database**. Name it `lapverify` and select the project's database role as its owner so Django can create tables and indexes. [Neon regions](https://neon.com/docs/introduction/regions) · [Neon database creation](https://neon.com/docs/manage/databases#create-a-database)
2. Open **Connect**, select the branch, database and owning role, then turn **Connection pooling** off to get the direct connection string. Paste the full `postgresql://…` value into Render's secret environment variable. Keep the security query parameters from Neon, such as `sslmode=require&channel_binding=require`. The hosted profile requires TLS, rejects weaker modes, and preserves `verify-ca` or `verify-full` if configured with an appropriate trust store. [Neon connection setup](https://neon.com/docs/connect/connect-from-any-app)
3. Keep this connection string in your password manager or the provider dashboards. Use another project or branch for experiments. Run automated tests against a disposable database, with a separate test database and credentials.

## 2. Configure the Render web service

When you are ready to deploy, commit and push the preparation files yourself. In Render, choose **New → Web Service** and connect the LapVerify GitHub repository. Use these values. If Render assigns a hostname suffix, use the exact assigned hostname throughout. [Render deployment controls](https://render.com/docs/deploys) · [Render regions](https://render.com/docs/regions)

| Dashboard field | Value |
| --- | --- |
| Name | `lapverify` |
| Branch | `main` |
| Runtime | **Python 3** |
| Region | **Frankfurt** |
| Root Directory | Leave blank so the repository root is used |
| Instance Type | **Free** |
| Build Command | `bash scripts/render-build.sh` |
| Start Command | `bash scripts/render-start.sh` |
| Health Check Path | `/` |
| Auto-Deploy | **Off** for controlled assessment deployments |
| Pre-Deploy Command | Leave blank |
| Persistent disk | Leave unset |

Add the two secrets before creating the service. Render can start the first deployment when the service is created. [Render environment variables](https://render.com/docs/environment-variables) · [Python version pinning](https://render.com/docs/python-version)

| Environment variable | Source and value |
| --- | --- |
| `DJANGO_SECRET_KEY` | Set privately in Render to a newly generated random value. On macOS, `python3.13 -c 'import secrets; print(secrets.token_urlsafe(64))' \| pbcopy` generates one without printing it to the terminal. Paste it into Render, then clear your clipboard. Keep the key stable on redeploys |
| `DATABASE_URL` | Set privately in Render to the direct Neon connection string for the `lapverify` database |
| `RENDER_EXTERNAL_HOSTNAME` | Render provides the exact bare `.onrender.com` hostname. Django allows that host and trusts its HTTPS origin for CSRF |
| `PORT` | Render supplies the web port, default `10000`. The start script binds to `0.0.0.0:$PORT` |
| `RENDER` | Render supplies `true`. The local profile rejects startup under this flag |
| `DJANGO_SETTINGS_MODULE` | The scripts select `config.settings_render` |
| `PYTHON_VERSION` | Leave unset so the root `.python-version` supplies **3.13.16** |

The build installs `requirements.txt` and runs `collectstatic` into `src/staticfiles/`. Startup runs `migrate --noinput`, then the idempotent `configure_roles` command, then Gunicorn. A failing migration stops startup. A subsequent successful boot skips applied migrations and preserves accounts, equipment and loan history. Keep schema changes compatible with the previously running release during any overlapping deploy. [Build script](../../scripts/render-build.sh) · [Start script](../../scripts/render-start.sh) · [Render deploy lifecycle](https://render.com/docs/deploys)

### Hosted security policy

The hosted profile forces `DEBUG=False`, redirects HTTP, sets Secure session and CSRF cookies, and keeps a one-hour HSTS policy scoped to the assigned hostname. It trusts `X-Forwarded-Proto` from Render's TLS edge. Keep the service behind that edge and verify HTTPS handling on the assigned hostname after deployment. The private/no-store policy on protected dashboard pages remains active. [Django proxy trust requirements](https://docs.djangoproject.com/en/5.2/ref/settings/#secure-proxy-ssl-header) · [Render TLS](https://render.com/docs/tls)

The five Phase 7 deployment warnings are addressed in the hosted profile. Django still reports `security.W005` and `security.W021` because HSTS intentionally omits subdomains and preload. These checks remain visible. [Django deploy checks](https://docs.djangoproject.com/en/5.2/ref/checks/#security)

## 3. Provision fictional demo accounts from your terminal

After Render's first successful start, run the following once from the repository root in **zsh**. The block reads the Neon URL without echoing it. It uses a temporary Django secret for this management process, so the Render secret can stay in Render. Confirm the printed hostname and database against your Neon project before continuing. Keep the prompts, credentials and connection string out of recordings. Use a different password for each account and keep the admin credentials private.

```zsh
(
    set +x
    set -e
    source .venv/bin/activate
    cd src
    read -r 'RENDER_EXTERNAL_HOSTNAME?Exact Render hostname (no https://): '
    read -rs 'DATABASE_URL?Paste the direct Neon DATABASE_URL: '
    printf '\n'
    export RENDER_EXTERNAL_HOSTNAME DATABASE_URL
    DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(64))')"
    export DJANGO_SECRET_KEY
    export DJANGO_SETTINGS_MODULE=config.settings_render

    python manage.py shell -c "from django.db import connection; print(connection.settings_dict['HOST'], connection.settings_dict['NAME'])"
    read -r 'lapverify_target?Type lapverify after verifying this is your demo database: '
    [[ "$lapverify_target" == lapverify ]] || exit 1
    python manage.py migrate --check

    python manage.py shell <<'PY'
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import transaction

users = get_user_model().objects
staff = Group.objects.get(name="Staff")
students = Group.objects.get(name="Student")
accounts = (
    ("lapverify_staff", True, False, (staff,)),
    ("lapverify_student", False, False, (students,)),
    ("lapverify_other", False, False, (students,)),
    ("lapverify_admin", True, True, ()),
    ("lapverify_no_role", True, False, ()),
    ("lapverify_conflict", True, False, (students, staff)),
)
with transaction.atomic():
    if users.filter(username__in=[row[0] for row in accounts]).exists():
        raise SystemExit("A demo username already exists. Existing users were left untouched.")
    for name, is_staff, is_superuser, groups in accounts:
        user = users.create_user(username=name, is_staff=is_staff, is_superuser=is_superuser)
        user.groups.add(*groups)
PY

    for name in lapverify_staff lapverify_student lapverify_other lapverify_admin lapverify_no_role lapverify_conflict; do
        python manage.py changepassword "$name"
    done
)
```

The initial users have unusable passwords. Django's `changepassword` prompts privately, validates the chosen password and stores its hash. If a password prompt is interrupted after account creation, repeat the environment setup and run `python manage.py changepassword <username>` for the outstanding account. The creation block leaves pre-existing users untouched. The administrator has no LapVerify application group, so Django admin admission alone does not grant LapVerify domain access. The no-role and conflicting-role fixtures can also exercise the admin gate. Startup does not run this provisioning block.

## 4. Smoke-test the hosted instance

1. Check the Render deployment log for static collection, migrations, configured roles and successful Gunicorn startup. Open `https://<assigned-hostname>/` and allow for a cold start. Check that HTTP redirects to HTTPS and the homepage and local CSS load. [Render free instance behaviour](https://render.com/docs/free)
2. As the fictional Staff account, use `/dashboard/` to register and allocate test equipment. Sign in as the fictional owner from a separate browser profile, confirm the loan is visible and run one inspection workflow. Verify that another Student sees a generic 404 on the loan detail and that the protected dashboard sends `private` and `no-store`.
3. Sign in separately with the no-role and conflicting-role fixtures. Expect the 403 page and a working CSRF logout. Confirm that the authorised Staff account can open the domain admin and lacks add, edit and delete controls. Check that admin CSS loads.
4. Check that a known fictional record survives a controlled restart before relying on the hosted demo. Record personal results using the existing test IDs. The consolidated guide's disposable setup is for local work. For the hosted session use the provisioned accounts and the HTTPS service URL. Keep any destructive database check on a disposable database. Student browser evidence remains pending. [Student verification guide](../testing/phase-06/final-student-verification.md)

## Free-tier limits, troubleshooting and rollback

- Render Free services spin down after 15 minutes without traffic, can take about a minute to wake, have an ephemeral filesystem and lack interactive shell, persistent disks and paid pre-deploy commands. Workspace hours, outbound bandwidth and build usage limits still apply. Durable records live in Neon. Neon Free compute can suspend after 5 idle minutes and is subject to compute, storage, transfer and restore-history quotas. Check both dashboards before the assessment. [Render Free limits](https://render.com/docs/free) · [Neon Free limits](https://neon.com/docs/introduction/plans)
- For build failures, confirm the repository root, `.python-version`, pins and presence of both secrets. For missing static assets, rerun the build and check the `collectstatic` output. For connection failures, verify the exact Neon branch, role, direct connection string and TLS options. For 400 responses or redirect loops, check the assigned hostname and Render's HTTPS proxy before changing Django settings.
- Before a risky future schema change, take a verified Neon backup or snapshot. Roll back application code to a previous successful deployment using the Render dashboard when available. Free services expose only the two most recent previous deploys for rollback. A Render rollback does not revert Neon data or schema. Use a release compatible with the current schema, or restore to a verified database branch through the provider before changing the connection target. A previous SQLite-only commit is not a hosted rollback target. [Render rollbacks](https://render.com/docs/rollbacks) · [Neon restore limits](https://neon.com/docs/introduction/plans#instant-restore)

## Preparation verification · 15 December 2026

| Check | Observed result |
| --- | --- |
| SQLite | The original 67 tests passed in 2.030 seconds. With four deployment configuration regressions, all **71 tests passed in 4.495 seconds**. The local settings retain SQLite even when `DATABASE_URL` is set outside Render |
| Isolated PostgreSQL | The same **71 tests passed in 7.479 seconds** on PostgreSQL 17.10 over TLS 1.3. The test runner used the existing HTTP test settings with only the database replaced by the hosted parser's connection. Django created and destroyed its own database in a temporary loopback cluster. The hosted demonstration database was outside this run |
| Constraints and concurrency | Both engines passed the partial unfinished-loan uniqueness, inspection and component uniqueness, rollback, and competing allocation and collection tests. The services catch Django's backend-neutral `IntegrityError` and `OperationalError`. The simulated SQLite lock message in the tests exercises rollback without matching vendor-specific text. PostgreSQL ran at Read Committed. This verifies the tested transitions, with hosted contention and performance still to measure |
| Migration consistency | Django reported no model changes or pending migrations. The existing `loans.0001_initial` applied on PostgreSQL without model or migration changes |
| Dependencies and static collection | The existing Python 3.13.16 environment installed all pins and `pip check` passed. The build copied 130 static files and reported 388 post-processed outputs |
| Hosted profile and Gunicorn | The startup sequence ran with real Gunicorn bound to loopback for verification. It served hashed Bootstrap, application and admin CSS, enforced HTTPS redirect and HSTS, rejected an invalid host, issued Secure cookies, required CSRF for logout, preserved private/no-store and returned a generic 404. A second startup retained the existing loan and role configuration |
| Deployment checks | The five prior diagnostics were absent. Django reported only `security.W005` and `security.W021` for the host-only, non-preloaded HSTS policy |

These were preparation results. The final review records the subsequent live service checks, student-hosted browser observations and post-redeployment persistence. [Final testing summary](../testing/final/final-testing-summary.md)
