"""Seed demo users and SYNTHETIC patients. Never seed real identifiers.

Usage: python -m app.seed
Demo passwords are for local development only; the seed refuses to run in production.
"""
from sqlalchemy import select

from app.auth import hash_password
from app.config import settings
from app.db import SessionLocal
from app.models import Assessment, AssessmentStatus, Patient, Role, User
from app.schemas_pac import PACData
from app.synthetic import CASES
from app.clinical.medications import enrich

DEMO_USERS = [
    ("anesth", "Dr Demo Anaesthesiologist", Role.anesthesiologist),
    ("resident", "Dr Demo Resident", Role.resident),
    ("nurse", "Demo Nurse", Role.nurse),
    ("admin", "Demo Admin", Role.admin),
]
DEMO_PASSWORD = "demo-password"


def main():
    if settings.env == "production":
        raise SystemExit("Refusing to seed demo data in production")
    db = SessionLocal()
    for username, name, role in DEMO_USERS:
        if not db.scalar(select(User).where(User.username == username)):
            db.add(User(username=username, full_name=name, role=role, password_hash=hash_password(DEMO_PASSWORD)))
    db.flush()
    anesth = db.scalar(select(User).where(User.username == "anesth"))
    for i, c in enumerate(CASES, start=1):
        hn = f"SYN-{i:04d}"
        if db.scalar(select(Patient).where(Patient.hospital_number == hn)):
            continue
        p = Patient(hospital_number=hn, full_name=c["name"], date_of_birth=c["dob"], sex=c["sex"], synthetic=True)
        db.add(p)
        db.flush()
        pac = PACData.model_validate(c["data"])
        enrich(pac)
        db.add(Assessment(patient_id=p.id, data=pac.model_dump(mode="json"),
                          status=AssessmentStatus.in_progress, responsible_user_id=anesth.id, current_stage=1))
    db.commit()
    print(f"Seeded {len(DEMO_USERS)} users and {len(CASES)} synthetic patients")


if __name__ == "__main__":
    main()
