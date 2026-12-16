"""
About
=====

Example program to demonstrate how to use the SQLAlchemy ORM with CrateDB in
asynchronous mode, using `AsyncSession` and `async_sessionmaker`.

CrateDB makes written rows visible to queries after a table refresh. The
`refresh_after_dml()` helper of `sqlalchemy-cratedb` runs `REFRESH TABLE`
after each flush of the sessions created by a session factory, so a session
can read its own writes.

Asynchronous mode uses the PostgreSQL wire protocol, with the `psycopg` driver.
The corresponding SQLAlchemy connection string is::

    # PostgreSQL protocol on port 5432
    crate+psycopg://crate@localhost:5432/doc

The `crate+psycopg://` dialect is experimental. It needs the `psycopg` extra::

    pip install 'sqlalchemy-cratedb[psycopg]'

When connecting to a cluster, name several hosts, and set `client_timeout`,
so that a node that stops responding does not hold statements forever::

    crate+psycopg://crate@/doc?host=node1:5432&host=node2:5432&client_timeout=30

Synopsis
========
::

    # Run CrateDB
    docker run --rm -it --publish=4200:4200 --publish=5432:5432 crate

    # Use PostgreSQL protocol, with asynchronous support of `psycopg`
    python async_orm.py psycopg

"""
import asyncio
import sys
import typing as t

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy_cratedb import ObjectType
from sqlalchemy_cratedb.support import refresh_after_dml

DSN = {
    "psycopg": "crate+psycopg://crate@localhost:5432/doc",
}


class Base(DeclarativeBase):
    pass


class Sensor(Base):
    """
    An ORM entity with a CrateDB `OBJECT` column.
    """

    __tablename__ = "testdrive_sensor"

    id: Mapped[str] = mapped_column(primary_key=True)
    location: Mapped[str]
    reading: Mapped[float]
    details: Mapped[dict] = mapped_column(ObjectType, default=dict)


async def run_example(dsn: str):
    engine = create_async_engine(dsn, echo=True)

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all, checkfirst=True)
        await connection.run_sync(Base.metadata.create_all)

    Session = async_sessionmaker(engine, expire_on_commit=False)

    refresh_after_dml(Session)

    async with Session() as session:
        session.add_all(
            [
                Sensor(id="s1", location="kitchen", reading=21.5, details={"unit": "C"}),
                Sensor(id="s2", location="garden", reading=12.0, details={"unit": "C"}),
                Sensor(id="s3", location="garage", reading=15.25),
            ]
        )
        await session.commit()

    # Query, and update an entity, including a single key of its `OBJECT` column.
    async with Session() as session:
        sensors = (await session.scalars(sa.select(Sensor).order_by(Sensor.id))).all()
        print(sensors)
        assert [sensor.id for sensor in sensors] == ["s1", "s2", "s3"]

        kitchen = await session.get(Sensor, "s1")
        kitchen.reading = 22.0
        kitchen.details["battery"] = 87
        await session.commit()

    # Aggregate, and read back the update.
    async with Session() as session:
        average = await session.scalar(sa.select(sa.func.avg(Sensor.reading)))
        print(f"Average reading: {average}")
        assert average == (22.0 + 12.0 + 15.25) / 3, average

        kitchen = await session.get(Sensor, "s1")
        assert kitchen.details == {"unit": "C", "battery": 87}, kitchen.details

        # Delete.
        await session.delete(await session.get(Sensor, "s3"))
        await session.commit()
        count = await session.scalar(sa.select(sa.func.count()).select_from(Sensor))
        assert count == 2, count

    await engine.dispose()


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
