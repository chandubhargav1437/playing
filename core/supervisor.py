"""
MedFlow AI - Agent Supervisor
==============================
Monitors all agent processes via HTTP health checks.
Automatically restarts failed agents up to a threshold to maintain resilience.
Broadcasts A2A recovery events to the message bus on restart.
"""

import asyncio
import logging
import multiprocessing as mp
import os
import time
import uuid
import httpx
import aiofiles
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional

from a2a.message_bus import A2AMessage, message_bus

logger = logging.getLogger(__name__)

@dataclass
class AgentConfig:
    agent_id: str
    agent_type: str
    launcher_fn: Callable
    port: int
    max_restarts: int = 5
    health_path: str = "/health"

    @property
    def health_url(self) -> str:
        return f"http://localhost:{self.port}{self.health_path}"

class AgentSupervisor:
    """
    Monitors all agent processes.
    Automatically restarts failed agents up to max_restarts.
    Broadcasts A2A events on restart.
    """
    
    def __init__(self, configs: List[AgentConfig]):
        self._configs: List[AgentConfig] = configs
        self._processes: Dict[str, mp.Process] = {}
        self._restart_counts: Dict[str, int] = defaultdict(int)
        self._last_restart: Dict[str, Optional[float]] = {}
        self._consecutive_failures: Dict[str, int] = defaultdict(int)
        self._status: Dict[str, str] = {}
        self._lock = asyncio.Lock()
    
    async def start_all(self) -> None:
        """Spawn all agent processes concurrently and wait for health."""
        await asyncio.gather(*(self._spawn(config) for config in self._configs))
            
    async def stop_all(self) -> None:
        """Stop all managed agent processes gracefully."""
        for p in self._processes.values():
            if p.is_alive():
                p.terminate()
                p.join(timeout=3)
                if p.is_alive():
                    p.kill()
        
    async def monitor_loop(self) -> None:
        """Check all agents periodically."""
        interval = int(os.getenv("SUPERVISOR_INTERVAL", "10"))
        while True:
            await asyncio.sleep(interval)
            for config in self._configs:
                await self._check_agent(config)
    
    async def _check_agent(self, config: AgentConfig) -> None:
        alive = await self._ping(config.health_url)
        async with self._lock:
            if alive:
                if self._status.get(config.agent_id) != "healthy":
                    logger.info(f"Agent {config.agent_id} is healthy again.")
                self._consecutive_failures[config.agent_id] = 0
                self._status[config.agent_id] = "healthy"
                return
            
            self._consecutive_failures[config.agent_id] += 1
            failures = self._consecutive_failures[config.agent_id]
            
            if failures == 1:
                self._status[config.agent_id] = "degraded"
                logger.warning(f"Agent {config.agent_id} degraded (failure 1/3)")
            elif failures == 2:
                logger.warning(f"Agent {config.agent_id} degraded (failure 2/3)")
            elif failures >= 3:
                restarts = self._restart_counts[config.agent_id]
                if restarts < config.max_restarts:
                    self._status[config.agent_id] = "restarting"
                    logger.warning(f"Agent {config.agent_id} triggering auto-restart...")
                    asyncio.create_task(self._restart_agent(config))
                else:
                    self._status[config.agent_id] = "failed"
                    logger.critical(
                        f"Agent {config.agent_id} exceeded "
                        f"max_restarts={config.max_restarts}. "
                        f"Manual intervention required."
                    )
    
    async def _ping(self, url: str) -> bool:
        try:
            async with httpx.AsyncClient(timeout=2.0) as c:
                r = await c.get(url)
                return r.status_code == 200
        except Exception:
            return False
    
    async def _spawn(self, config: AgentConfig) -> None:
        p = mp.Process(target=config.launcher_fn, daemon=True)
        p.start()
        self._processes[config.agent_id] = p
        self._status[config.agent_id] = "starting"
        # Wait up to 60 seconds for health (large LLM models take time to boot)
        for _ in range(60):
            await asyncio.sleep(1)
            if await self._ping(config.health_url):
                self._status[config.agent_id] = "healthy"
                logger.info(f"Agent {config.agent_id} healthy.")
                return
        self._status[config.agent_id] = "degraded"
        logger.warning(f"Agent {config.agent_id} did not become healthy within 60s.")
    
    async def _restart_agent(self, config: AgentConfig) -> None:
        # 1. Kill old process
        old = self._processes.get(config.agent_id)
        if old and old.is_alive():
            old.terminate()
            old.join(timeout=5)
            if old.is_alive():
                old.kill()
        
        # 2. Spawn new
        await self._spawn(config)
        
        # 3. Update counters
        self._restart_counts[config.agent_id] += 1
        self._last_restart[config.agent_id] = time.time()
        self._consecutive_failures[config.agent_id] = 0
        
        # 4. Broadcast A2A event
        try:
            await message_bus.publish(A2AMessage(
                from_agent="supervisor",
                to_agent="broadcast",
                message_type="status",
                payload={
                    "event": "agent_restarted",
                    "agent_id": config.agent_id,
                    "restart_count": self._restart_counts[config.agent_id],
                    "timestamp": time.time()
                },
                correlation_id=str(uuid.uuid4())
            ))
        except Exception as e:
            logger.error(f"Failed to broadcast restart: {e}")
        
        # 5. Write supervisor log
        log_entry = (
            f"[{datetime.now(timezone.utc).isoformat()}] RESTARTED "
            f"agent={config.agent_id} "
            f"attempt={self._restart_counts[config.agent_id]}\n"
        )
        log_path = os.path.join(os.getenv("LOGS_DIR", "logs"), f"{config.agent_id}_supervisor.log")
        try:
            async with aiofiles.open(log_path, "a") as f:
                await f.write(log_entry)
        except Exception as e:
            logger.error(f"Supervisor log failed: {e}")
    
    def get_status(self) -> List[dict]:
        now = time.time()
        return [
            {
                "agent_id": c.agent_id,
                "status": self._status.get(c.agent_id, "unknown"),
                "restart_count": self._restart_counts.get(c.agent_id, 0),
                "last_restart_ago": (
                    round(now - self._last_restart[c.agent_id])
                    if c.agent_id in self._last_restart and self._last_restart[c.agent_id]
                    else None
                ),
                "consecutive_failures": self._consecutive_failures.get(c.agent_id, 0),
                "process_alive": (
                    self._processes[c.agent_id].is_alive()
                    if c.agent_id in self._processes else False
                )
            }
            for c in self._configs
        ]
