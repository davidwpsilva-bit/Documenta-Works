from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, Literal

from .acp_client import KiroACPClient
from .models import ExecutionResult, OrganizationPlan, ScanResult
from .plan_parser import parse_plan
from .prompt import build_organization_prompt
from .safety import execute_plan, validate_plan
from .scanner import scan_folder
from .simple import build_simple_plan


class FolderOrganizerController:
    def __init__(self, *, debug_acp: bool = False, agent: str | None = None) -> None:
        self.debug_acp = debug_acp
        self.agent = agent
        self.scan: ScanResult | None = None
        self.plan: OrganizationPlan | None = None
        self.acp: KiroACPClient | None = None

    async def analyze(
        self,
        root: Path,
        mode: Literal["simple", "smart"],
        emit: Callable[[str, dict[str, Any]], Awaitable[None] | None] | None = None,
    ) -> OrganizationPlan:
        self.scan = await asyncio.to_thread(scan_folder, root)
        if mode == "simple":
            self.plan = validate_plan(self.scan.root, build_simple_plan(self.scan))
            return self.plan

        self.acp = KiroACPClient(self.scan.root, agent=self.agent, emit=emit, debug=self.debug_acp)
        try:
            await self.acp.initialize()
            await self.acp.new_session()
            response = await self.acp.prompt(build_organization_prompt(self.scan))
            self.plan = validate_plan(self.scan.root, parse_plan(response))
            return self.plan
        finally:
            await self.acp.stop()
            self.acp = None

    async def cancel(self) -> None:
        if self.acp:
            await self.acp.cancel()

    def execute(self) -> ExecutionResult:
        if self.scan is None or self.plan is None:
            raise RuntimeError("Nenhum plano analisado")
        return execute_plan(self.scan.root, self.plan)
