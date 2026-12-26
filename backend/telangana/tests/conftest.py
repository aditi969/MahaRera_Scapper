from telangana.models.models import TelanganaWorkbookRecord

from telangana.models.models import TelanganaProject


def create_telanganaproject_table(engine) -> None:
    TelanganaProject.__table__.create(engine)
    TelanganaWorkbookRecord.__table__.create(engine)
