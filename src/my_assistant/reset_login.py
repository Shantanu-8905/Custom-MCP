import asyncio

from my_assistant.db import create_tables
from my_assistant.login import remove_owner


async def main() -> None:
    await create_tables()
    await remove_owner()


if __name__ == "__main__":
    if input("Remove your login and sign out everywhere? Your chats are kept. Type yes: ").strip().lower() == "yes":
        asyncio.run(main())
        print("Done. Open the app to create a new login.")
    else:
        print("Nothing was changed.")
