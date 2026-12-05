from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.models import Department, Organization, Project, User


def ensure_seed_data(db: Session) -> None:
    """
    Create default organizations, departments, projects, and demo role accounts
    if the database is empty. Never fabricates documents, chunks, or analytics.
    """
    if db.query(Organization).count() > 0:
        return

    org_main = Organization(
        name="Apex Dynamics",
        slug="apex-dynamics",
        domain="apexdynamics.io",
    )
    org_other = Organization(
        name="Nova Labs",
        slug="nova-labs",
        domain="novalabs.io",
    )
    db.add_all([org_main, org_other])
    db.flush()

    dept_eng = Department(
        organization_id=org_main.id,
        name="Engineering",
        description="Platform architecture, core AI services, and infrastructure",
    )
    dept_prod = Department(
        organization_id=org_main.id,
        name="Product & Strategy",
        description="Roadmap, customer requirements, and executive alignment",
    )
    dept_fin = Department(
        organization_id=org_main.id,
        name="Finance & Operations",
        description="Budgeting, procurement, compliance, and vendor governance",
    )
    dept_nova = Department(
        organization_id=org_other.id,
        name="R&D",
        description="Nova Labs Research",
    )
    db.add_all([dept_eng, dept_prod, dept_fin, dept_nova])
    db.flush()

    admin_user = User(
        organization_id=org_main.id,
        department_id=dept_prod.id,
        email="admin@echo.org",
        full_name="Elena Vance",
        password_hash=hash_password("Admin@123"),
        role="ADMINISTRATOR",
        job_title="VP of Knowledge & Operations",
    )
    manager_user = User(
        organization_id=org_main.id,
        department_id=dept_eng.id,
        email="manager@echo.org",
        full_name="Marcus Chen",
        password_hash=hash_password("Manager@123"),
        role="MANAGER",
        job_title="Engineering Manager",
    )
    employee_user = User(
        organization_id=org_main.id,
        department_id=dept_eng.id,
        email="employee@echo.org",
        full_name="Priya Nair",
        password_hash=hash_password("Employee@123"),
        role="EMPLOYEE",
        job_title="Senior Software Engineer",
    )
    fin_manager = User(
        organization_id=org_main.id,
        department_id=dept_fin.id,
        email="finance@echo.org",
        full_name="David Sterling",
        password_hash=hash_password("Finance@123"),
        role="MANAGER",
        job_title="Finance Director",
    )
    nova_admin = User(
        organization_id=org_other.id,
        department_id=dept_nova.id,
        email="nova@novalabs.org",
        full_name="Alex Mercer",
        password_hash=hash_password("Nova@123"),
        role="ADMINISTRATOR",
        job_title="Head of R&D",
    )
    db.add_all([admin_user, manager_user, employee_user, fin_manager, nova_admin])
    db.flush()

    proj_alpha = Project(
        organization_id=org_main.id,
        department_id=dept_eng.id,
        name="Project Alpha",
        code="ALPHA-01",
        description="Next-generation enterprise telemetry & customer analytics platform",
        status="ACTIVE",
        budget="$680,000",
        created_by_id=admin_user.id,
    )
    proj_cloud = Project(
        organization_id=org_main.id,
        department_id=dept_eng.id,
        name="Cloud Core Migration",
        code="CLOUD-02",
        description="Multi-region Kubernetes and pgvector cluster modernization",
        status="ACTIVE",
        budget="$320,000",
        created_by_id=manager_user.id,
    )
    db.add_all([proj_alpha, proj_cloud])
    db.commit()
