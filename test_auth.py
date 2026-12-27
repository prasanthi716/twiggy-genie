import asyncio
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async def main():
    url = "http://127.0.0.1:8000/mcp"

    print("Testing MCP connection without authentication...")

    try:
        async with streamablehttp_client(url) as (read_stream, write_stream, _):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()

        print("WARNING: Unauthenticated connection was accepted.")

    except Exception as e:
        print("Authentication rejection received.")
        print("Error:", str(e))

if __name__ == "__main__":
    asyncio.run(main())
