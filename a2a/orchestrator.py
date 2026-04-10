"""
MedFlow AI - DAG Orchestrator
===============================
Executes a TaskDAG by:
  1. Resolving capability → agent via the Agent Registry (never hardcoded names)
  2. Calling each agent's MCP tool over SSE transport using the MCP client
  3. Passing results through the context dict to downstream tasks
  4. Publishing A2A messages for full audit trail
  5. Handling timeouts and retries per task retry_policy
  6. Trying ALL live agents for a capability before failing (FIX 7)

No two agents share memory — all data flows through the Orchestrator context dict.
"""

import asyncio
import json
import logging
import uuid
from typing import Any, Callable, Dict, List, Optional

from mcp import ClientSession
from mcp.client.sse import sse_client

from a2a.message_bus import A2AMessage, MessageBus, message_bus
from core.task_dag import TaskDAG, TaskNode
from registry.agent_registry import AgentRegistry, agent_registry

logger = logging.getLogger(__name__)


# ── Standalone retry helper (FIX 6) ───────────────────────────────────────────

async def call_with_retry(
    fn: Callable,
    *args,
    retries: int = 3,
    base_delay: float = 1.0,
) -> Any:
    """
    Try calling fn(*args) up to `retries` times with exponential backoff.

    On failure, waits base_delay * (2 ** attempt) seconds before retrying.
    On the final attempt, re-raises the exception.
    Logs each retry attempt with logging.warning().
    """
    last_exc: Optional[Exception] = None

    for attempt in range(retries):
        try:
            return await fn(*args)
        except Exception as exc:
            last_exc = exc
            if attempt < retries - 1:
                delay = base_delay * (2 ** attempt)
                logging.warning(
                    f"[call_with_retry] Attempt {attempt + 1}/{retries} failed: "
                    f"{type(exc).__name__}: {exc} — retrying in {delay:.1f}s"
                )
                await asyncio.sleep(delay)
            else:
                logging.warning(
                    f"[call_with_retry] Final attempt {attempt + 1}/{retries} failed: "
                    f"{type(exc).__name__}: {exc} — giving up"
                )

    raise last_exc  # type: ignore[misc]


# ── Task Result ────────────────────────────────────────────────────────────────

class TaskResult:
    def __init__(
        self,
        task_id: str,
        capability: str,
        status: str,   # "success" | "failed"
        data: Dict[str, Any],
        error: Optional[str] = None,
    ) -> None:
        self.task_id = task_id
        self.capability = capability
        self.status = status
        self.data = data
        self.error = error


# ── Orchestrator ───────────────────────────────────────────────────────────────

class Orchestrator:
    """
    Executes a TaskDAG by routing each task to the appropriate MCP agent
    discovered via the Agent Registry (capability-based, no hardcoded names).
    """

    def __init__(
        self,
        bus: MessageBus = None,
        registry: AgentRegistry = None,
    ) -> None:
        self.bus = bus or message_bus
        self.registry = registry or agent_registry
        self.progress_updates: List[str] = []

    # ── Internal helpers ───────────────────────────────────────────────────────

    def _log(self, msg: str) -> None:
        logger.info(msg)
        self.progress_updates.append(msg)

    async def _call_mcp_tool(
        self,
        sse_url: str,
        tool_name: str,
        tool_args: Dict[str, Any],
    ) -> Any:
        """
        Open an SSE connection to an MCP server and call a named tool.
        Returns the parsed JSON result dict.
        """
        async with sse_client(sse_url) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                call_result = await session.call_tool(tool_name, tool_args)

                # MCP returns list of content items; extract first text item
                if call_result.content:
                    item = call_result.content[0]
                    text = getattr(item, "text", None)
                    if text:
                        try:
                            return json.loads(text)
                        except json.JSONDecodeError:
                            return {"raw": text}
                return {}

    def _build_tool_args(
        self,
        task: TaskNode,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Merge static task.tool_args with runtime context data for downstream tasks.
        This is where results from completed tasks are injected into the next call.
        """
        tool_args = dict(task.tool_args)

        if task.capability == "risk_detection":
            tool_args["patient_data"] = context.get("pdf_extraction", {})
            tool_args["lab_results"]  = context.get("lab_analysis", {})
            tool_args["notes"]        = context.get("notes", "")

        elif task.capability == "report_generation":
            risk_result = context.get("risk_detection", {})
            tool_args["patient_data"] = context.get("pdf_extraction", {})
            tool_args["lab_results"]  = context.get("lab_analysis", {})
            tool_args["risks"]        = risk_result.get("risk_flags", [])
            tool_args["warnings"]     = context.get("warnings", [])

        return tool_args

    # ── Task execution with retry + multi-agent fallback (FIX 6 + 7) ───────────

    async def _execute_task(
        self,
        task: TaskNode,
        context: Dict[str, Any],
        correlation_id: str,
    ) -> TaskResult:
        """
        Execute a single task node:
          1. Resolve capability → ALL live agents via Registry (FIX 7)
          2. Build tool arguments from static args + runtime context
          3. Try each agent in order; only fail if ALL agents fail
          4. Use call_with_retry() for each attempt (FIX 6)
          5. Publish A2A audit messages
        """
        # Capability-based agent resolution — get ALL live agents (FIX 7)
        agents = self.registry.get_agents_for_capability(task.capability)
        if not agents:
            # Fallback to query() for backwards compatibility
            agents = self.registry.query([task.capability])

        if not agents:
            err = f"No live agent registered for capability '{task.capability}'"
            self._log(f"❌ {err}")
            return TaskResult(task.task_id, task.capability, "failed", {}, err)

        tool_args = self._build_tool_args(task, context)
        last_error: Optional[str] = None

        # FIX 7: Try each agent in order, only fail if ALL agents are unavailable
        for agent in agents:
            # Publish A2A task_request for audit
            req_msg = A2AMessage(
                from_agent="orchestrator",
                to_agent=agent.agent_id,
                message_type="task_request",
                correlation_id=correlation_id,
                payload={
                    "tool":        task.tool_name,
                    "capability":  task.capability,
                    "arg_keys":    list(tool_args.keys()),
                },
            )
            await self.bus.publish(req_msg)
            self._log(
                f"🔧 [{agent.agent_id}:{agent.port}] calling {task.tool_name} "
                f"(corr={correlation_id[:8]})"
            )

            try:
                # FIX 6: Use call_with_retry with exponential backoff
                data = await call_with_retry(
                    self._call_mcp_tool_with_timeout,
                    agent.sse_url,
                    task.tool_name,
                    tool_args,
                    retries=3,
                    base_delay=1.0,
                )

                # Publish success response
                await self.bus.publish(A2AMessage(
                    from_agent=agent.agent_id,
                    to_agent="orchestrator",
                    message_type="task_response",
                    correlation_id=correlation_id,
                    payload={"status": "success", "capability": task.capability},
                ))

                self._log(f"✅ [{agent.agent_id}] {task.capability} complete")
                return TaskResult(task.task_id, task.capability, "success", data)

            except Exception as exc:
                last_error = str(exc)
                self._log(
                    f"⚠️  [{agent.agent_id}] failed for {task.capability}: "
                    f"{exc} — trying next agent..."
                )

        # All agents exhausted for this capability
        await self.bus.publish(A2AMessage(
            from_agent="orchestrator",
            to_agent="none",
            message_type="error",
            correlation_id=correlation_id,
            payload={"error": last_error, "capability": task.capability},
        ))
        self._log(f"❌ All agents failed for {task.capability}: {last_error}")
        return TaskResult(task.task_id, task.capability, "failed", {}, last_error)

    async def _call_mcp_tool_with_timeout(
        self,
        sse_url: str,
        tool_name: str,
        tool_args: Dict[str, Any],
    ) -> Any:
        """Wrapper that applies a 90-second timeout to _call_mcp_tool."""
        return await asyncio.wait_for(
            self._call_mcp_tool(sse_url, tool_name, tool_args),
            timeout=90.0,
        )

    # ── Public API ─────────────────────────────────────────────────────────────

    async def execute(
        self,
        dag: TaskDAG,
        input_files: Dict[str, str],
    ) -> Dict[str, Any]:
        """
        Execute the full TaskDAG and return a result dict compatible with the
        existing Streamlit display functions (_display_risks, _display_labs, etc.).

        Flow:
          1. Topological sort → parallel batches
          2. For each batch: asyncio.gather (parallel execution)
          3. Merge results into context for downstream tasks
          4. Build and return final result dict
        """
        correlation_id = str(uuid.uuid4())
        self.progress_updates = []

        context: Dict[str, Any] = {
            "input_files": input_files,
            "notes":       input_files.get("notes", ""),
            "warnings":    [],
        }

        self._log(
            f"🚀 Orchestrator: DAG execution started "
            f"(dag_id={dag.dag_id[:8]}, corr={correlation_id[:8]})"
        )
        self._log(f"📋 Plan: {dag.planning_reasoning}")
        self._log(f"   Tasks: {[t.capability for t in dag.tasks]}")

        batches = dag.get_execution_order()

        for batch_idx, batch in enumerate(batches):
            caps = [t.capability for t in batch]
            self._log(
                f"⚡ Batch {batch_idx + 1}/{len(batches)}: "
                f"{caps} (parallel)"
            )

            # Run all tasks in this batch concurrently
            results: List[Any] = await asyncio.gather(
                *[self._execute_task(t, context, correlation_id) for t in batch],
                return_exceptions=True,
            )

            for result in results:
                if isinstance(result, Exception):
                    warn = f"Task exception: {result}"
                    context["warnings"].append(warn)
                    self._log(f"⚠️  {warn}")
                    continue

                if result.status == "success":
                    context[result.capability] = result.data
                else:
                    context["warnings"].append(
                        f"{result.capability} failed: {result.error}"
                    )

        # Build final state dict — matches ClinicalState shape for Streamlit compat
        risk_result   = context.get("risk_detection", {})
        report_result = context.get("report_generation", {})

        final: Dict[str, Any] = {
            "patient_data":  context.get("pdf_extraction", {"status": "skipped"}),
            "lab_results":   context.get("lab_analysis",   {"status": "skipped"}),
            "risks":         risk_result.get("risk_flags", []),
            "final_report":  report_result.get("report", ""),
            "tasks": [
                {
                    "agent":    t.capability,
                    "priority": i + 1,
                    "reason":   t.description,
                }
                for i, t in enumerate(dag.tasks)
            ],
            "execution_log": self.progress_updates,
            "warnings":      context.get("warnings", []),
        }

        n_risks  = len(final["risks"])
        n_chars  = len(final["final_report"])
        self._log(
            f"🏁 Orchestrator: DAG complete — "
            f"{n_risks} risks detected, report={n_chars} chars"
        )
        return final
