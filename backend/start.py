import asyncio
import os
import socket

import uvicorn


async def main():
    port = int(os.environ.get("PORT", "5000"))

    sock = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    # IPv4とIPv6の両方を受け付ける
    sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)

    sock.bind(("::", port))
    sock.listen(2048)
    sock.setblocking(False)

    config = uvicorn.Config(
        "app.main:app",
        log_level="info",
    )

    server = uvicorn.Server(config)
    await server.serve(sockets=[sock])


if __name__ == "__main__":
    asyncio.run(main())
