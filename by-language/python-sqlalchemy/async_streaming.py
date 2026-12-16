"""
About
=====

Example program to demonstrate how to connect to CrateDB using its SQLAlchemy
dialect, and exercise a few basic examples using the low-level table API, in
asynchronous mode.

Specific to the asynchronous mode of SQLAlchemy is the streaming of results:

> The `AsyncConnection` also features a "streaming" API via the `AsyncConnection.stream()`
> method that returns an `AsyncResult` object. This result object uses a server-side cursor
> and provides an async/await API, such as an async iterator.
>
> -- https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html#synopsis-core

Asynchronous mode uses the PostgreSQL wire protocol, with the `psycopg` driver.
The corresponding SQLAlchemy connection string is::

    # PostgreSQL protocol on port 5432
    crate+psycopg://crate@localhost:5432/doc

The `crate+psycopg://` dialect is experimental. It needs the `psycopg` extra::

    pip install 'sqlalchemy-cratedb[psycopg]'

Use `select()` statements for streaming: SQLAlchemy ignores the `yield_per`
option on `text()` statements.

Synopsis
========
::

    # Run CrateDB
    docker run --rm -it --publish=4200:4200 --publish=5432:5432 crate

    # Use PostgreSQL protocol, with asynchronous support of `psycopg`
    python async_streaming.py psycopg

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

RECORDS = 1_000
BATCH_SIZE = 250

metadata = sa.MetaData()
table = sa.Table(
    "t1",
    metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("name", sa.String),
)


class AsynchronousTableStreamingExample:
    """
    Demonstrate reading streamed results when using the CrateDB SQLAlchemy
    dialect in asynchronous mode with the `psycopg` driver.

    - https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html#synopsis-core
    - https://docs.sqlalchemy.org/en/20/_modules/asyncio/basic.html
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

    async def run(self):
        """
        Run the whole recipe, returning the results of both read variants.
        """
        await self.create_and_insert()
        buffered = await self.read_buffered()
        partitions = await self.read_streaming()
        return buffered, partitions

    async def create_and_insert(self):
        """
        Create table schema, completely dropping it upfront, and insert a few records.
        """
        # conn is an instance of AsyncConnection
        async with self.engine.begin() as conn:
            # to support SQLAlchemy DDL methods as well as legacy functions, the
            # AsyncConnection.run_sync() awaitable method will pass a "sync"
            # version of the AsyncConnection object to any synchronous method,
            # where synchronous IO calls will be transparently translated for
            # await.
            await conn.run_sync(metadata.drop_all, checkfirst=True)
            await conn.run_sync(metadata.create_all)

            # for normal statement execution, a traditional "await execute()"
            # pattern is used.
            await conn.execute(
                table.insert(),
                [{"id": i, "name": f"some name {i}"} for i in range(1, RECORDS + 1)],
            )

            # CrateDB specifics to flush/synchronize the write operation.
            await arefresh_table(conn, table)

    async def read_buffered(self):
        """
        Read data from the database, in buffered mode.
        """
        async with self.engine.connect() as conn:
            # the default result object is the
            # sqlalchemy.engine.Result object
            result = await conn.execute(table.select().order_by(table.c.id).limit(2))

            # the results are buffered so no await call is necessary
            # for this case.
            rows = result.fetchall()
            print(rows)
            return rows

    async def read_streaming(self):
        """
        Read data from the database, in streaming mode, in batches of `BATCH_SIZE` rows.
        """
        async with self.engine.connect() as conn:

            # for a streaming result that buffers only segments of the
            # result at time, the AsyncConnection.stream() method is used.
            # this returns a sqlalchemy.ext.asyncio.AsyncResult object.
            # `yield_per` sets how many rows the server-side cursor fetches
            # at a time.
            async_result = await conn.stream(
                table.select().order_by(table.c.id).execution_options(yield_per=BATCH_SIZE)
            )

            # this object supports async iteration and awaitable
            # versions of methods like .all(), fetchmany(), etc.
            sizes = []
            async for partition in async_result.partitions():
                print(f"Partition of {len(partition)} rows, first: {partition[0]}")
                sizes.append(len(partition))
            return sizes


async def run_example(dsn: str):
    example = AsynchronousTableStreamingExample(dsn)

    # Run a basic conversation.
    # It also includes a catalog inquiry at `table.drop(checkfirst=True)`.
    buffered, partitions = await example.run()
    assert buffered == [(1, "some name 1"), (2, "some name 2")], buffered
    assert partitions == [BATCH_SIZE] * (RECORDS // BATCH_SIZE), partitions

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
