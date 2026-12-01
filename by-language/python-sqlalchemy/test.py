import shlex
import subprocess
import pytest


def run(command: str):
    subprocess.check_call(shlex.split(command))


def test_insert_efficient_multirow():
    # CrateDB enforces statement_max_length=262144; keep well under that limit.
    insert_records = 5_000
    cmd = f"time python insert_efficient.py cratedb multirow {insert_records}"
    run(cmd)


def test_insert_efficient_batched():
    insert_records = 5_000
    cmd = f"time python insert_efficient.py cratedb batched {insert_records}"
    run(cmd)


def test_insert_efficient_unknown(capfd):
    cmd = "time python insert_efficient.py cratedb unknown 1000"
    with pytest.raises(subprocess.CalledProcessError):
        run(cmd)
    out, err = capfd.readouterr()
    assert "ValueError: Unknown variant: unknown" in err


def test_sync_table():
    cmd = "time python sync_table.py http psycopg"
    run(cmd)


def test_async_table():
    cmd = "time python async_table.py psycopg"
    run(cmd)


def test_async_streaming():
    cmd = "time python async_streaming.py psycopg"
    run(cmd)


def test_async_orm():
    cmd = "time python async_orm.py psycopg"
    run(cmd)


def test_async_unknown_driver(capfd):
    cmd = "time python async_table.py asyncpg"
    with pytest.raises(subprocess.CalledProcessError):
        run(cmd)
    out, err = capfd.readouterr()
    assert "ValueError: Unknown driver: asyncpg" in err
