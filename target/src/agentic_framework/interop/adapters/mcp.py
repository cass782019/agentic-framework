"""MCP transport — real interoperability over stdio/JSON-RPC.

The ``mcp`` SDK is anyio-based: a ClientSession's cancel scope MUST be entered
and exited in the SAME task. Driving it with one ``run_until_complete`` per call
(the legacy pattern, never actually run — RISK-005) breaks with
"exit cancel scope in a different task". So we run the WHOLE session inside a
single coroutine on a dedicated background-thread event loop, and the
synchronous ``call_tool`` hands requests to it over a queue.

Imported lazily so importing this module never requires ``mcp``.
Transport/protocol failures and timeouts become ToolError (RF-05/RN-14).
"""

from __future__ import annotations

import queue
import threading
from typing import Any, Dict, List, Optional

from ..ports import ToolTransport, ToolError
from ..tools import TOOL_NAMES

_STOP = object()


class MCPTools(ToolTransport):
    name = "mcp"

    def __init__(self, server_command: Optional[List[str]] = None, timeout_s: float = 5.0) -> None:
        self.server_command = server_command or ["python", "-m", "agentic_framework.interop.adapters.mcp_server"]
        self.timeout_s = timeout_s
        self._req: "queue.Queue" = queue.Queue()
        self._ready = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._start_error: Optional[Exception] = None

    # -- lifecycle: session lives entirely inside one task ------------------ #

    def start(self) -> None:
        self._thread = threading.Thread(target=self._thread_main, daemon=True)
        self._thread.start()
        self._ready.wait()
        if self._start_error is not None:
            raise ToolError("<transport>", str(self._start_error))

    def stop(self) -> None:
        if self._thread is None:
            return
        self._req.put(_STOP)
        self._thread.join(timeout=10)
        self._thread = None

    def _thread_main(self) -> None:
        import asyncio
        try:
            asyncio.run(self._session_main())
        except Exception as exc:  # surfaced via start()
            if not self._ready.is_set():
                self._start_error = exc
                self._ready.set()

    async def _session_main(self) -> None:
        import asyncio
        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client
        except ImportError as exc:  # pragma: no cover - env without mcp
            self._start_error = RuntimeError(
                "the 'mcp' package is required for the mcp transport "
                "(uv sync --extra mcp; Python >= 3.10). Use transport='in_process'.")
            self._ready.set()
            return

        cmd, *cmd_args = self.server_command
        params = StdioServerParameters(command=cmd, args=cmd_args)
        loop = asyncio.get_running_loop()
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                self._ready.set()  # start() unblocks only after a successful handshake
                while True:
                    item = await loop.run_in_executor(None, self._req.get)
                    if item is _STOP:
                        break
                    tool_name, arguments, box = item
                    try:
                        box["result"] = await asyncio.wait_for(
                            session.call_tool(tool_name, arguments), self.timeout_s)
                    except asyncio.TimeoutError:
                        box["error"] = f"timeout after {self.timeout_s}s"
                    except Exception as exc:  # transport/protocol failure
                        box["error"] = f"transport error: {exc}"
                    finally:
                        box["event"].set()

    # -- invocation --------------------------------------------------------- #

    def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Any:
        if self._thread is None:
            raise ToolError(tool_name, "MCP transport not started; call start() (or use as context manager)")
        if tool_name not in TOOL_NAMES:
            raise ToolError(tool_name, f"unknown tool (expected one of {TOOL_NAMES})")
        box: Dict[str, Any] = {"event": threading.Event()}
        self._req.put((tool_name, arguments, box))
        # Bound the wait: the session loop sets the event within timeout_s on
        # success/timeout/error. If it never fires, the session thread died after
        # the handshake (server crash mid-session) — fail loudly instead of
        # blocking the caller forever.
        if not box["event"].wait(timeout=max(0.1, self.timeout_s + 2.0)):
            raise ToolError(tool_name, "MCP session unresponsive (transport thread may have died)")
        if "error" in box:
            raise ToolError(tool_name, box["error"])
        return self._parse_result(tool_name, box["result"])

    @staticmethod
    def _parse_result(tool_name: str, result: Any) -> Any:
        """Defensive parse (avoids DT-04): isError → structuredContent → JSON text."""
        import json
        if getattr(result, "isError", False):
            raise ToolError(tool_name, "server reported isError=true")
        structured = getattr(result, "structuredContent", None)
        if structured is not None:
            if isinstance(structured, dict) and set(structured.keys()) == {"result"}:
                return structured["result"]
            return structured
        content = getattr(result, "content", None) or []
        for block in content:
            if getattr(block, "type", None) == "text":
                try:
                    return json.loads(getattr(block, "text", ""))
                except (ValueError, TypeError) as exc:
                    raise ToolError(tool_name, f"malformed JSON in text content: {exc}") from exc
        raise ToolError(tool_name, "no structured or text content in MCP response")
