# JobSearchByChandana
Full-stack Flask/SQLite starter for Hyderabad IT freshers. No fabricated live jobs.

## Local setup
Python 3.11+; run `python -m venv .venv`, activate it, then `pip install -r requirements.txt` and `python app.py`. Visit http://localhost:8000. Register and edit your profile.

## Deployment
Create a repository named JobSearchByChandana under sirichandanaiyla05-hub and upload this folder including hidden files. Deploy to a Python host with a persistent disk (not a static GitHub Pages site or ephemeral Vercel filesystem). Start `gunicorn --bind 0.0.0.0:$PORT app:app`. Set DATABASE_PATH to a file on the persistent disk, SECRET_KEY and IMPORT_TOKEN to independent strong random secrets, HTTPS=1 behind HTTPS. Add backups, rate limiting, email verification and password reset before public production use.

## Live feed
Obtain a licensed feed covering LinkedIn/Naukri with permission to republish. The generic adapter expects an HTTPS endpoint returning a JSON array with fields title, company, location, source (LinkedIn or Naukri), url (original HTTPS job link), posted (ISO 8601 with timezone), category (it), min_experience and max_experience (numeric years). Adapt importer.py if your provider uses a different schema. No provider is bundled. Configure GitHub Actions repository secrets JOB_FEED_URL, JOB_FEED_KEY, SITE_URL and IMPORT_TOKEN (same as server). Enable Actions and manually run Daily job import to test. The cron is 07:30 UTC = 13:00 IST; GitHub may delay scheduled runs. Only listings posted in the previous 24 hours are accepted and displayed. Saved jobs remain accessible after expiry. Deduplication uses title/company/location, so distinct vacancies with identical fields may merge.

## Scope
Email/password authentication, profile, live-feed dashboard, source/search filters, saved jobs and scheduled import. Google sign-in, resume upload, personalized recommendations, email alerts and application tracking are not implemented. This is a starter, not a production-audited service. No accounts or hosting are created automatically.
