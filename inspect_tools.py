import asyncio
import os
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async def main():
    token = os.getenv("TWIGGY_TOKEN")

    if not token:
        print("ERROR: TWIGGY_TOKEN is missing. Generate a new evaluation token.")
        return

    headers = {"Authorization": f"Bearer {token}"}

    async with streamablehttp_client(
        "http://127.0.0.1:8000/mcp",
        headers=headers
    ) as (read_stream, write_stream, _):

        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            result = await session.list_tools()

            for tool in result.tools:
                print("\n" + "=" * 60)
                print("TOOL:", tool.name)
                print("DESCRIPTION:", tool.description)
                print("INPUT PARAMETERS:")
                print(tool.inputSchema)

if __name__ == "__main__":
    asyncio.run(main())
