import asyncio
import os
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async def main():
    token = os.getenv("TWIGGY_TOKEN")

    if not token:
        print("ERROR: Token missing. Generate the evaluation token again.")
        return

    headers = {"Authorization": f"Bearer {token}"}

    async with streamablehttp_client(
        "http://127.0.0.1:8000/mcp",
        headers=headers
    ) as (read_stream, write_stream, _):

        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            print("Adding Idli Sambar Combo to cart...")

            result = await session.call_tool(
                "add_to_cart",
                arguments={
                    "dish_id": "D0238",
                    "quantity": 1
                }
            )

            for item in result.content:
                if hasattr(item, "text"):
                    print(item.text)

            if result.isError:
                print("Add to cart failed.")

if __name__ == "__main__":
    asyncio.run(main())
