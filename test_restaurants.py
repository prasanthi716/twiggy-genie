import asyncio
import os
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async def main():
    token = os.getenv("TWIGGY_TOKEN")

    if not token:
        print("ERROR: Token missing. Generate a new evaluation token.")
        return

    headers = {"Authorization": f"Bearer {token}"}

    async with streamablehttp_client(
        "http://127.0.0.1:8000/mcp",
        headers=headers
    ) as (read_stream, write_stream, _):

        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            print("Searching vegetarian restaurants in Hyderabad...")

            result = await session.call_tool(
                "search_restaurants",
                arguments={
                    "city": "Hyderabad",
                    "cuisine": "",
                    "min_rating": 0,
                    "vegetarian_only": True,
                    "max_dish_price": 500
                }
            )

            print("\nSEARCH RESULT:")
            for item in result.content:
                if hasattr(item, "text"):
                    print(item.text)
                else:
                    print(item)

            if result.isError:
                print("\nTool returned an error.")

if __name__ == "__main__":
    asyncio.run(main())
