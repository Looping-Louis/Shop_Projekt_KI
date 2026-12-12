"""Kleiner Client zum manuellen Ausprobieren des MCP-Servers über stdio.

Startet mcp_server.py als Subprozess (so wie ein Agent es tun würde), listet die Tools
und ruft optional eines davon auf.

Beispiele (aus dem Projektverzeichnis, CATALOG_SOURCE=json oder MONGODB_URI gesetzt):
    python scripts/try_mcp_client.py --variant A
    python scripts/try_mcp_client.py --variant B get_offers '{"product_id": "PB-005"}'
"""

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

SERVER = Path(__file__).resolve().parent.parent / "mcp_server.py"


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--variant", default="B")
    parser.add_argument("tool", nargs="?")
    parser.add_argument("arguments", nargs="?", default="{}", help="Argumente als JSON")
    args = parser.parse_args()

    params = StdioServerParameters(
        command=sys.executable,
        args=[str(SERVER), "--variant", args.variant],
        env=dict(os.environ),  # gibt CATALOG_SOURCE bzw. MONGODB_URI an den Server weiter
    )
    async with Client(params) as client:
        if not args.tool:
            for tool in (await client.list_tools()).tools:
                print(f"## {tool.name}\n{tool.description}\n")
                print(json.dumps(tool.input_schema["properties"], ensure_ascii=False, indent=2), "\n")
            return
        result = await client.call_tool(args.tool, json.loads(args.arguments))
        print("is_error:", result.is_error)
        print(result.content[0].text if result.content else result)


if __name__ == "__main__":
    asyncio.run(main())
