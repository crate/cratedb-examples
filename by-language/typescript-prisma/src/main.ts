import { addUsers, createTables, publishAll, publishedPosts, removeUser, usersWithPosts } from './blog.ts';
import { db } from './prisma/db.ts';

await createTables();

const { alice, bob } = await addUsers();
console.log('Users with their posts:', JSON.stringify(await usersWithPosts(), null, 2));

console.log('Posts of Bob published:', await publishAll(bob.id));
for (const post of await publishedPosts()) {
  console.log(`- ${post.title}, by ${post.author?.name}`);
}

console.log('Removed:', (await removeUser(alice.id))?.email);

await db.close();
