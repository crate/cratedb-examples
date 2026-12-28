# Using CrateDB with Prisma

## About

[Prisma ORM] is a TypeScript library that maps database tables to typed
objects. This example uses Prisma 8 to store users and their posts in CrateDB,
over the PostgreSQL wire protocol.

Prisma can read and write data in CrateDB, but it cannot create or migrate the
tables. This example creates them with SQL. See [Using Prisma with CrateDB] for
this and other differences.

- `src/prisma/contract.prisma` describes the tables as models.
- `src/blog.ts` creates the tables, and writes, reads, updates and deletes rows.
- `src/main.ts` runs these functions one after the other.

## Usage

The example needs Node.js 24.11 or newer.

Start a CrateDB instance for evaluation purposes.
```shell
docker run -it --rm --publish=4200:4200 --publish=5432:5432 \
  crate:latest -Cdiscovery.type=single-node
```

Install the dependencies, and run the example program.
```shell
npm install
npm start
```

Run the test cases.
```shell
npm test
```

The program connects to `postgresql://crate@localhost:5432/doc`. Set the
`DATABASE_URL` environment variable to use a different database.

## Using Prisma with CrateDB

- **Create the tables with SQL.** The commands `prisma db init` and
  `prisma contract infer` call the PostgreSQL function `set_config`, which
  CrateDB does not provide. For the same reason, Prisma prints the warning
  `CONTRACT.SIGNATURE_MISSING` when the program starts. It does not affect
  queries.
- **Let Prisma generate the keys.** CrateDB has no auto-incrementing integers.
  The models use `@onCreate(uuid())`, and the columns are of type `TEXT`.
- **Refresh after writing.** CrateDB makes new rows visible to searches after
  a refresh, by default once per second. The example runs `REFRESH TABLE` to
  read its own writes at once.
- **Insert several rows with `createAndCount()`.** The method `createAll()`
  reads the new rows back before they are visible, and reports an error
  although it has stored them.
- **Do not use `db.transaction()`.** CrateDB does not support transactions.


[Prisma ORM]: https://www.prisma.io/orm
[Using Prisma with CrateDB]: #using-prisma-with-cratedb
