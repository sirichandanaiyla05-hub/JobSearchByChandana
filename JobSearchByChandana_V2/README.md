# JobSearchByChandana 2.0

Upload the contents of this folder to your existing GitHub repository, preserving directories. Replace existing files. Render build: pip install -r requirements.txt. Start: gunicorn app:app. Set SECRET_KEY to a stable generated secret, HTTPS=1, IMPORT_TOKEN to a separate generated secret. Do not publish secrets or resumes.

SQLite is used for compatibility with the original project. Render free storage is ephemeral: profiles, resumes and jobs may disappear on restart/redeploy. Before real users upload resumes, configure durable private storage (e.g. paid persistent disk and DATABASE_PATH pointing to it), backups and production security review. Do not upload personal resumes to GitHub.

GitHub Actions workflow targets 07:30 UTC (13:00 IST), subject to scheduling delays. Add repository Actions secrets SITE_URL (https://jobsearchbychandana.onrender.com), IMPORT_TOKEN (same as Render), JOB_FEED_URL and JOB_FEED_KEY from an authorized provider. Feed must return JSON array of title, company, location, source (LinkedIn or Naukri), url, posted (ISO 8601 timezone), category (IT), min_experience, max_experience; optional description, work_mode (Remote/Hybrid/Office), employment (Full-time/Part-time/Internship/Contract), salary (numeric annual LPA). No provider is bundled. Run Actions > Daily job import > Run workflow to test. Latest jobs show last 24 hours; All Jobs retains imported jobs, which may expire on source. Recommendations are keyword skill overlap, not AI hiring predictions. Scanned resumes require text conversion before upload. No fake vacancies are included.

Local: pip install -r requirements.txt; python app.py; open http://localhost:8000. Set HTTPS=0 locally. Python syntax checked; full runtime testing not completed in build environment.
