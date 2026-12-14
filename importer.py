
import os
import html
import re
import sqlite3
import hashlib
import requests
from datetime import datetime, timezone
from urllib.parse import urlparse

# Starter company boards
COMPANIES = {
    "Highspot": "highspot",
    "Uber": "uber",
    "PhonePe": "phonepe",
    "Razorpay": "razorpay",
    "Zeta": "zeta",
    "Thoughtworks": "thoughtworks",
    "Samsara": "samsara",
    "Yext": "yext",
    "Fivetran": "fivetran",
    "Stripe": "stripe",
    "Databricks": "databricks",
    "DigitalOcean": "digitalocean",
    "GitLab": "gitlab",
    "Twilio": "twilio"
}

IT_KEYWORDS = [
    "software", "developer", "engineer",
    "python", "java", "testing", "qa",
    "cloud", "devops", "data analyst",
    "security", "technical support",
    "full stack", "frontend", "backend",
    "automation", "machine learning",
    "database", "data scientist",
    "programmer", "site reliability"
]


def fetch_jobs():
    jobs = []
    successful = 0

    for company, board in COMPANIES.items():
        try:
            api = (
                "https://boards-api.greenhouse.io"
                f"/v1/boards/{board}/jobs"
            )

            response = requests.get(
                api,
                params={"content": "true"},
                timeout=30
            )
            response.raise_for_status()

            data = response.json()
            successful += 1

            for job in data.get("jobs", []):
                title = job.get("title", "")
                location = job.get(
                    "location", {}
                ).get("name", "")

                if not ("hyderabad" in location.lower() or ("remote" in location.lower() and "india" in location.lower())):
                    continue

                if not any(
                    word in title.lower()
                    for word in IT_KEYWORDS
                ):
                    continue

                # Never treat updated_at as a posting date.
                posted = job.get("first_published")

                if not posted:
                    continue

                description = html.unescape(re.sub(
                    r"<[^>]+>", " ",
                    job.get("content", "")
                ))

                jobs.append({
                    "title": title,
                    "company": company,
                    "location": location,
                    "source": "Greenhouse",
                    "url": job.get("absolute_url", ""),
                    "posted": posted,
                    "description": description,
                    "category": "it"
                })

            print(f"Checked {company}")

        except Exception as error:
            print(f"{company}: {error}")

    if successful == 0:
        raise RuntimeError("All company feeds failed")

    return jobs


def store(rows, path):
    if not isinstance(rows, list):
        raise ValueError("Expected a list of jobs")

    count = 0

    with sqlite3.connect(path) as conn:
        for job in rows:
            try:
                title = job["title"]
                company = job["company"]
                location = job["location"]
                source = job["source"]
                url = job["url"]

                if source != "Greenhouse":
                    continue

                if not ("hyderabad" in location.lower() or ("remote" in location.lower() and "india" in location.lower())):
                    continue

                parsed = urlparse(url)

                if parsed.scheme != "https" or not parsed.hostname:
                    continue

                posted = datetime.fromisoformat(
                    job["posted"].replace("Z", "+00:00")
                )

                if posted.tzinfo is None:
                    continue

                posted = posted.astimezone(timezone.utc)

                if posted > datetime.now(timezone.utc):
                    continue

                job_id = hashlib.sha256(
                    url.encode()
                ).hexdigest()

                conn.execute("""
                    INSERT INTO jobs
                    (id, title, company, location,
                     source, url, posted)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                    title = excluded.title,
                    company = excluded.company,
                    location = excluded.location,
                    source = excluded.source,
                    url = excluded.url,
                    posted = excluded.posted
                """, (
                    job_id, title, company, location,
                    source, url, posted.isoformat()
                ))

                description = str(job.get('description', ''))
                matches = list(re.finditer(r'\b(\d+)\s*(?:[-–]\s*(\d+)|\+)?\s*years?\s+(?:of\s+)?(?:[\w-]+\s+){0,3}experience', description, re.I))
                low = max((int(m.group(1)) for m in matches), default=None)
                high = max((int(m.group(2)) for m in matches if m.group(2)), default=None)
                if low is None and re.search(r'\b(fresher[s]?|no prior experience required|no experience required|fresh graduates?)\b', description, re.I):
                    low = 0
                conn.execute('UPDATE jobs SET description=?, min_experience=?, max_experience=? WHERE id=?', (description, low, high, job_id))
                count += 1

            except (KeyError, ValueError, TypeError):
                continue

    return count


if __name__ == "__main__":
    jobs = fetch_jobs()

    print(f"Found {len(jobs)} Hyderabad IT jobs")

    site = os.environ["SITE_URL"].rstrip("/")
    token = os.environ["IMPORT_TOKEN"]

    response = requests.post(
        site + "/internal/import",
        json=jobs,
        headers={
            "Authorization": "Bearer " + token
        },
        timeout=120
    )

    response.raise_for_status()
    print(response.json())
