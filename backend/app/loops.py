"""Event loop factory for uvicorn on Windows: psycopg's async mode cannot use the default ProactorEventLoop.

Run: uv run uvicorn app.main:app --loop app.loops:selector_loop
(PDF rendering, which needs subprocesses, runs Playwright on its own Proactor loop in a worker thread.)
"""

import asyncio

selector_loop = asyncio.SelectorEventLoop
