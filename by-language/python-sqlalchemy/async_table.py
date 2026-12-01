"""
About
=====

Example program to demonstrate how to connect to CrateDB using its SQLAlchemy
dialect, and exercise a few basic examples using the low-level table API, in
asynchronous mode.

Asynchronous mode uses the PostgreSQL wire protocol, with the `psycopg` driver.
The corresponding SQLAlchemy connection string is::

    # PostgreSQL protocol on port 5432
    crate+psycopg://crate@localhost:5432/doc

The `crate+psycopg://` dialect is experimental. It needs the `psycopg` extra::

    pip install 'sqlalchemy-cratedb[psycopg]'

The HTTP dialect `crate://` has no asynchronous mode, and
`create_async_engine("crate://...")` raises an error.

Synopsis
========
::

    # Run CrateDB
    docker run --rm -it --publish=4200:4200 --publish=5432:5432 crate

    # Use PostgreSQL protocol, with asynchronous support of `psycopg`
    python async_table.py psycopg

"""
import asyncio
import sys
import typing as t
from functools import lru_cache

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy_cratedb.support import arefresh_table

DSN = {
    "psycopg": "crate+psycopg://crate@localhost:5432/doc",
}


class AsynchronousTableExample:
    """
    Demonstrate the CrateDB SQLAlchemy dialect in asynchronous mode,
    using the `psycopg` driver.
    """

    def __init__(self, dsn: str):
        self.dsn = dsn

    @property
    @lru_cache
    def engine(self):
        """
        Provide an SQLAlchemy engine object.
        """
        return create_async_engine(self.dsn, echo=True)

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

    async def conn_run_sync(self, func: t.Callable, *args, **kwargs):
        """
        To support SQLAlchemy DDL methods as well as legacy functions, the
        AsyncConnection.run_sync() awaitable method will pass a "sync"
        version of the AsyncConnection object to any synchronous method,
        where synchronous IO calls will be transparently translated for
        await.

        https://docs.sqlalchemy.org/en/20/_modules/asyncio/basic.html
        """
        # `conn` is an instance of `AsyncConnection`
        async with self.engine.begin() as conn:
            return await conn.run_sync(func, *args, **kwargs)

    async def run(self):
        """
        Run the whole recipe, returning the result from the "read" step.
        """
        await self.create()
        await self.insert()
        return await self.read()

    async def create(self):
        """
        Create table schema, completely dropping it upfront.
        """
        await self.conn_run_sync(self.table.drop, checkfirst=True)
        await self.conn_run_sync(self.table.create)

    async def insert(self):
        """
        Write data to the database, taking CrateDB-specific `REFRESH TABLE` into account.
        """
        async with self.engine.connect() as conn:
            await conn.execute(self.table.insert(), [{"x": 1, "y": 42}, {"x": 2, "y": 42}])
            # Make the new rows visible to the next query.
            await arefresh_table(conn, self.table)

    async def read(self):
        """
        Read data from the database.
        """
        async with self.engine.connect() as conn:
            result = await conn.execute(sa.select(self.table).order_by(self.table.c.x))
            return result.fetchall()

    async def reflect(self):
        """
        Reflect the table schema from the database.
        """

        # Optionally enable tracing SQLAlchemy calls.
        # self.trace()

        def reflect(connection):
            """
            A function written in "synchronous" style that will be invoked
            within the asyncio event loop.

            The connection object passed is a traditional `Connection` object
            with synchronous interface.

            https://docs.sqlalchemy.org/en/20/_modules/asyncio/greenlet_orm.html
            """
            meta = sa.MetaData()
            reflected_table = sa.Table("testdrive", meta, autoload_with=connection)
            print("Table information:")
            print(f"Table:       {reflected_table}")
            print(f"Columns:     {reflected_table.columns}")
            print(f"Constraints: {reflected_table.constraints}")
            print(f"Primary key: {reflected_table.primary_key}")
            return reflected_table

        return await self.conn_run_sync(reflect)

    @staticmethod
    def trace():
        """
        Trace execution flow through SQLAlchemy.

        pip install hunter
        """
        from hunter import Q, trace

        constraint = Q(module_startswith="sqlalchemy")
        trace(constraint)


async def run_example(dsn: str):
    example = AsynchronousTableExample(dsn)

    # Run a basic conversation.
    # It also includes a catalog inquiry at `table.drop(checkfirst=True)`.
    result = await example.run()
    print(result)
    assert result == [(1, 42), (2, 42)], result

    # Reflect the table schema.
    reflected_table = await example.reflect()
    assert [column.name for column in reflected_table.columns] == ["x", "y"]

    await example.engine.dispose()


def run_drivers(drivers: t.List[str]):
    for driver in drivers:
        if driver not in DSN:
            raise ValueError(f"Unknown driver: {driver}")
        asyncio.run(run_example(DSN[driver]))


if __name__ == "__main__":

    drivers = sys.argv[1:]
    if not drivers:
        raise ValueError("Please select driver")
    run_drivers(drivers)
