import asyncio
import os
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async def main():
    token = os.getenv("TWIGGY_TOKEN")

    if not token:
        print("ERROR: Token missing.")
        return

    headers = {"Authorization": f"Bearer {token}"}

    async with streamablehttp_client(
        "http://127.0.0.1:8000/mcp",
        headers=headers
    ) as (read_stream, write_stream, _):

        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            print("Placing approved test order...")

            result = await session.call_tool(
                "place_order",
                arguments={
                    "confirmation_id": "8996beb7-720d-442d-8310-9a1a6c3d41b9",
                    "confirm_over_2000": False
                }
            )

            for item in result.content:
                if hasattr(item, "text"):
                    print(item.text)

            if result.isError:
                print("Order placement failed.")

if __name__ == "__main__":
    asyncio.run(main())
