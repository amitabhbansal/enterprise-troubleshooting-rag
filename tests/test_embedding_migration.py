from alembic import command
from alembic.config import Config


def test_embedding_migration_isolated(isolated_database):
    c = isolated_database
    sql = c.exec_driver_sql
    schema = sql("select current_schema()").scalar_one()
    assert schema.startswith("test_rag_")
    assert "public" not in sql("select current_schemas(false)").scalar_one()
    assert sql("select vector_dims('[1,0]'::vector)").scalar_one() == 2
    config = Config("alembic.ini")
    config.attributes["connection"] = c
    command.downgrade(config, "130b8ac6b4be")
    assert sql("select to_regclass('chunk_embeddings')").scalar_one() is None
    assert sql("select to_regtype('vector') is not null").scalar_one()
    command.upgrade(config, "head")
    assert sql("select format_type(atttypid,atttypmod) from pg_attribute "
               "where attrelid='chunk_embeddings'::regclass and attname='embedding'").scalar_one() == "vector(768)"


def test_vector_constraints_before_fk(isolated_database):
    import pytest
    from sqlalchemy.exc import DBAPIError

    c = isolated_database
    # No source rows in this schema. A valid unit vector reaches the FK check.
    statement = """INSERT INTO chunk_embeddings
        (chunk_id, config_hash, input_hash, config, embedding)
        VALUES (-1, repeat('a',64), repeat('b',64), '{}'::jsonb, %s::vector)"""
    for vector, state in [([1], "22000"), ([0] * 768, "23514"), ([1] + [0] * 767, "23503")]:
        with pytest.raises(DBAPIError) as error, c.begin_nested():
            c.exec_driver_sql(statement, (str(vector),))
        assert error.value.orig.sqlstate == state
