from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from .conftest import create_telanganaproject_table
from telangana.models.models import TelanganaProject
from telangana.services.projects import find_duplicate_project


def test_smart_duplicate_check_matches_name_and_project_type() -> None:
    engine = create_engine("sqlite://")
    create_telanganaproject_table(engine)
    with Session(engine) as db:
        db.add(
            TelanganaProject(
                rera_id="TS/001",
                project_name="River View",
                raw_data={"Project - Project Type": "Residential"},
            )
        )
        db.flush()

        match = find_duplicate_project(
            db,
            {
                "rera_id": "TS/002",
                "project_name": "  river   view ",
                "project_type": "RESIDENTIAL",
            },
            smart_check=True,
        )
        different_type = find_duplicate_project(
            db,
            {
                "rera_id": "TS/002",
                "project_name": "River View",
                "project_type": "Commercial",
            },
            smart_check=True,
        )
        registration_only = find_duplicate_project(
            db,
            {
                "rera_id": "TS/001",
                "project_name": "Unrelated Name",
                "project_type": "Commercial",
            },
            smart_check=False,
        )

        assert match is not None
        assert match.rera_id == "TS/001"
        assert different_type is None
        assert registration_only is not None
        assert registration_only.rera_id == "TS/001"
