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

            print("Cancelling approved test order...")

            result = await session.call_tool(
                "cancel_order",
                arguments={
                    "order_id": "fabe001d-a981-4473-b951-13401e0fb361"
                }
            )

            for item in result.content:
                if hasattr(item, "text"):
                    print(item.text)

            if result.isError:
                print("Order cancellation failed.")

if __name__ == "__main__":
    asyncio.run(main())
