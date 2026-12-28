import { db } from './prisma/db.ts';

const { User, Post } = db.orm.doc;

export async function createTables() {
  await db.execute(db.raw.sql`DROP TABLE IF EXISTS doc.prisma_users`.affectedCount().build());
  await db.execute(db.raw.sql`DROP TABLE IF EXISTS doc.prisma_posts`.affectedCount().build());
  await db.execute(db.raw.sql`
    CREATE TABLE doc.prisma_users (
      id TEXT PRIMARY KEY,
      email TEXT NOT NULL,
      name TEXT
    )`.affectedCount().build());
  await db.execute(db.raw.sql`
    CREATE TABLE doc.prisma_posts (
      id TEXT PRIMARY KEY,
      title TEXT NOT NULL,
      published BOOLEAN NOT NULL,
      author_id TEXT NOT NULL
    )`.affectedCount().build());
}

/** Make rows written so far visible to queries that do not filter by primary key. */
export async function refreshTables() {
  await db.execute(db.raw.sql`REFRESH TABLE doc.prisma_users, doc.prisma_posts`.affectedCount().build());
}

export async function addUsers() {
  const alice = await User.create({ email: 'alice@example.org', name: 'Alice' });
  const bob = await User.create({ email: 'bob@example.org', name: 'Bob' });
  await Post.createAndCount([
    { title: 'Hello, CrateDB', published: true, authorId: alice.id },
    { title: 'Notes on sharding', published: false, authorId: bob.id },
    { title: 'Prisma and CrateDB', published: true, authorId: bob.id },
  ]);
  await refreshTables();
  return { alice, bob };
}

export function usersWithPosts() {
  return User
    .include('posts', (posts) => posts.orderBy((post) => post.title.asc()))
    .orderBy((user) => user.email.asc())
    .all()
    .toArray();
}

export function publishedPosts() {
  return Post
    .where({ published: true })
    .include('author')
    .orderBy((post) => post.title.asc())
    .all()
    .toArray();
}

export async function publishAll(authorId: string) {
  const count = await Post.where({ authorId }).updateAndCount({ published: true });
  await refreshTables();
  return count;
}

export async function removeUser(id: string) {
  await Post.where({ authorId: id }).deleteAndCount();
  const user = await User.where({ id }).deleteFirst();
  await refreshTables();
  return user;
}
