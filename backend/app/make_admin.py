import asyncio
import sys

from app.db import connect, get_db

async def make_admin(username):
    client = connect()
    result = await get_db(client).users.update_one({"username": username.lower()}, {"$set": {"role": "admin"}})
    await client.close()
    if result.matched_count == 0:
        print("ese usuario no existe")
    else:
        print(f"{username} ya es admin")


if __name__ == "__main__":
    asyncio.run(make_admin(sys.argv[1]))


# usa python -m app.make_admin elusuario

