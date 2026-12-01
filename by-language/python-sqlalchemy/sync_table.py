"""
About
=====

Example program to demonstrate how to connect to CrateDB using its SQLAlchemy
dialect, and exercise a few basic examples using the low-level table API.

Both the HTTP driver, and the PostgreSQL driver `psycopg` are exercised.
The corresponding SQLAlchemy connection strings are::

    # CrateDB HTTP API on port 4200
    crate://localhost:4200

    # PostgreSQL protocol on port 5432
    crate+psycopg://crate@localhost:5432/doc

The `crate+psycopg://` dialect is experimental. It needs the `psycopg` extra::

    pip install 'sqlalchemy-cratedb[psycopg]'

Synopsis
========
::

    # Run CrateDB
    docker run --rm -it --publish=4200:4200 --publish=5432:5432 crate

    # Use HTTP API
    python sync_table.py http

    # Use PostgreSQL protocol
    python sync_table.py psycopg

    # Use with both variants
    python sync_table.py http psycopg

"""
import sys
import typing as t
from functools import lru_cache

import sqlalchemy as sa

DSN = {
    "http": "crate://localhost:4200",
    "psycopg": "crate+psycopg://crate@localhost:5432/doc",
}


class SynchronousTableExample:
    """
    Demonstrate the CrateDB SQLAlchemy dialect with the HTTP and `psycopg` drivers.
    """

    def __init__(self, dsn: str):
        self.dsn = dsn

    @property
    @lru_cache
    def engine(self):
        """
        Provide an SQLAlchemy engine object.
        """
        return sa.create_engine(self.dsn, echo=True)

    @property
    @lru_cache
    def table(self):
        """
        Provide an SQLAlchemy table object.
        """
        metadata = sa.MetaData()
        return sa.Table(
            "testdrive",
            metadata,
            sa.Column("x", sa.Integer, primary_key=True),
            sa.Column("y", sa.Integer),
        )

    def run(self):
        """
        Run the whole recipe, returning the result from the "read" step.
        """
        self.create()
        self.insert()
        return self.read()

    def create(self):
        """
        Create table schema, completely dropping it upfront.
        """
        self.table.drop(bind=self.engine, checkfirst=True)
        self.table.create(bind=self.engine)

    def insert(self):
        """
        Write data to the database, taking CrateDB-specific `REFRESH TABLE` into account.
        """
        with self.engine.connect() as connection:
            connection.execute(self.table.insert(), [{"x": 1, "y": 42}, {"x": 2, "y": 42}])
            connection.execute(sa.text("REFRESH TABLE testdrive"))

    def read(self):
        """
        Read data from the database.
        """
        with self.engine.connect() as connection:
            result = connection.execute(sa.select(self.table).order_by(self.table.c.x))
            return result.fetchall()

    def reflect(self):
        """
        Reflect the table schema from the database.
        """
        meta = sa.MetaData()

        # Optionally enable tracing SQLAlchemy calls.
        # self.trace()

        reflected_table = sa.Table("testdrive", meta, autoload_with=self.engine)
        print("Table information:")
        print(f"Table:       {reflected_table}")
        print(f"Columns:     {reflected_table.columns}")
        print(f"Constraints: {reflected_table.constraints}")
        print(f"Primary key: {reflected_table.primary_key}")
        return reflected_table

    @staticmethod
    def trace():
        """
        Trace execution flow through SQLAlchemy.

        pip install hunter
        """
        from hunter import Q, trace

        constraint = Q(module_startswith="sqlalchemy")
        trace(constraint)


def run_example(dsn: str):
    example = SynchronousTableExample(dsn)

    # Run a basic conversation.
    # It also includes a catalog inquiry at `table.drop(checkfirst=True)`.
    result = example.run()
    print(result)
    assert result == [(1, 42), (2, 42)], result

    # Reflect the table schema.
    reflected_table = example.reflect()
    assert [column.name for column in reflected_table.columns] == ["x", "y"]

    example.engine.dispose()


def run_drivers(drivers: t.List[str]):
    for driver in drivers:
        if driver not in DSN:
            raise ValueError(f"Unknown driver: {driver}")
        run_example(DSN[driver])


if __name__ == "__main__":

    drivers = sys.argv[1:]
    if not drivers:
        raise ValueError("Please select driver")
    run_drivers(drivers)
