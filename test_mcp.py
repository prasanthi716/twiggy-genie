import asyncio
import os
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async def main():
    token = os.getenv("TWIGGY_TOKEN")

    if not token:
        print("ERROR: TWIGGY_TOKEN is not set.")
        return

    headers = {
        "Authorization": f"Bearer {token}"
    }

    url = "http://127.0.0.1:8000/mcp"

    print("Connecting to Twiggy Genie MCP server...")

    async with streamablehttp_client(url, headers=headers) as (read_stream, write_stream, get_session_id):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            print("\nMCP connection successful!")

            result = await session.list_tools()

            print(f"\nTotal tools available: {len(result.tools)}")
            print("\nAvailable MCP tools:")

            for tool in result.tools:
                print(f"- {tool.name}: {tool.description}")

if __name__ == "__main__":
    asyncio.run(main())
