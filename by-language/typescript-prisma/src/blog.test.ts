import assert from 'node:assert/strict';
import { after, beforeEach, test } from 'node:test';
import { addUsers, createTables, publishAll, publishedPosts, removeUser, usersWithPosts } from './blog.ts';
import { db } from './prisma/db.ts';

let alice: { id: string };
let bob: { id: string };

beforeEach(async () => {
  await createTables();
  ({ alice, bob } = await addUsers());
});

after(() => db.close());

test('reads users together with their posts', async () => {
  const users = await usersWithPosts();
  assert.deepEqual(
    users.map((user) => [user.name, user.posts.map((post) => post.title)]),
    [
      ['Alice', ['Hello, CrateDB']],
      ['Bob', ['Notes on sharding', 'Prisma and CrateDB']],
    ],
  );
});

test('filters posts and reads their authors', async () => {
  const posts = await publishedPosts();
  assert.deepEqual(
    posts.map((post) => [post.title, post.author?.name]),
    [
      ['Hello, CrateDB', 'Alice'],
      ['Prisma and CrateDB', 'Bob'],
    ],
  );
});

test('updates all posts of one author', async () => {
  assert.equal(await publishAll(bob.id), 2);
  assert.equal((await publishedPosts()).length, 3);
});

test('deletes a user and returns it', async () => {
  assert.equal((await removeUser(alice.id))?.name, 'Alice');
  assert.deepEqual((await usersWithPosts()).map((user) => user.name), ['Bob']);
});
