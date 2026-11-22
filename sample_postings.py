"""Five made-up job postings, each one showing a different path through the office."""

from forms import Posting

POSTINGS = [
    # 1. Happy path: everything is in the first section, good match.
    Posting(
        job_id="JOB-001",
        sections=[
            "Title: ML Engineer\nCompany: Nordlicht Robotics\n"
            "Skills: Python, PyTorch, Docker\nGerman: none\nExperience: 3",
        ],
    ),
    # 2. The skills are only in the second section.
    #    The careless clerk misses them, the early check gives it one retry.
    Posting(
        job_id="JOB-002",
        sections=[
            "Title: AI Engineer\nCompany: Bergwerk Analytics\nWe build document AI for banks.",
            "Requirements\nSkills: Python, RAG, FastAPI, SQL\nGerman: B1\nExperience: 2",
        ],
    ),
    # 3. Mostly skills the candidate doesn't have -> recommend skip.
    Posting(
        job_id="JOB-003",
        sections=[
            "Title: Platform Engineer\nCompany: Quellcode Systems\n"
            "Skills: Kubernetes, AWS, Go, Python\nGerman: none\nExperience: 5",
        ],
    ),
    # 4. German C1 required -> hard blocker, stop right after the clerk.
    Posting(
        job_id="JOB-004",
        sections=[
            "Title: Data Scientist\nCompany: Stadtwerke Beispiel\n"
            "Skills: Python, SQL\nGerman: C1\nExperience: 2",
        ],
    ),
    # 5. A vague posting with no title or skills at all.
    #    Even after a retry there is nothing to find -> stop, ask the recruiter.
    Posting(
        job_id="JOB-005",
        sections=["We're hiring! Join our amazing team and shape the future. Apply now!"],
    ),
]
