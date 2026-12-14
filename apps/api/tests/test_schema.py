import pytest
from sqlalchemy import create_engine, inspect
from sqlmodel import SQLModel, Session

from app.models import Project
from app.schema import HEAD, initialize


def test_existing_project_survives_upgrade_and_reopen(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/local.db")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(Project(id="home", title="בית"))
        session.commit()
    initialize(engine)
    initialize(engine)
    with Session(engine) as session:
        assert session.get(Project, "home").title == "בית"
    with engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT version_num FROM alembic_version").scalar() == HEAD
    assert any(i["column_names"] == ["status", "id"] for i in
               inspect(engine).get_indexes("scenerenderjob"))


def test_unknown_schema_is_left_alone():
    engine = create_engine("sqlite://")
    with engine.begin() as conn:
        conn.exec_driver_sql("CREATE TABLE project (name TEXT)")
    with pytest.raises(RuntimeError, match="Incompatible"):
        initialize(engine)
    assert inspect(engine).get_table_names() == ["project"]


def test_dataset_workspace_and_previous_version_upgrade():
    engine = create_engine("sqlite://")
    with engine.begin() as conn:
        conn.exec_driver_sql("CREATE TABLE revisions (case_id TEXT, revision INTEGER, payload TEXT)")
        conn.exec_driver_sql("INSERT INTO revisions VALUES ('example', 1, 'saved')")
    initialize(engine)
    with engine.begin() as conn:
        conn.exec_driver_sql("DROP TABLE extractionjob")
        conn.exec_driver_sql("UPDATE alembic_version SET version_num='florp_002'")
    initialize(engine)
    assert inspect(engine).has_table("extractionjob")
    with engine.connect() as conn:
        assert conn.exec_driver_sql("SELECT payload FROM revisions").scalar() == "saved"
