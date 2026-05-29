from typing import Any, Callable

from models import FlowState, StepResult
from prompt_manager import DEFAULT_PROMPTS, PromptManager
from workflow import WorkflowManager


class ProjectOrchestrator:
    """负责按图调度多个 agent，支持条件分支与可配置流程。"""

    MAX_CONTEXT_TOKENS = 3000
    MAX_SUMMARY_CHARS = 2000
    MAX_NODE_VISITS = 2
    SEVERE_PATTERNS = ["严重缺陷", "致命错误", "安全漏洞", "数据丢失", "crash"]

    def __init__(self, client: Any | None = None):
        self.client = client
        self.prompt_manager = PromptManager(DEFAULT_PROMPTS)
        self.workflow_manager = WorkflowManager(self.prompt_manager)
        self.flow_graph = self.workflow_manager.load_workflow()

    def set_client(self, client: Any) -> None:
        self.client = client

    def get_ordered_roles(self) -> list[Any]:
        return self.flow_graph.get_ordered_roles()

    def _build_full_context(self, requirement: str, steps: list[StepResult]) -> str:
        parts = [f"需求：{requirement}"]
        for step in steps:
            summary = step.response.strip().replace("\n", " ")
            if len(summary) > self.MAX_SUMMARY_CHARS:
                summary = summary[: self.MAX_SUMMARY_CHARS].rstrip() + "..."
            parts.append(f"[{step.role_title}] 输出摘要：{summary}")
        full = "\n\n".join(parts)
        max_chars = int(self.MAX_CONTEXT_TOKENS * 1.5)
        if len(full) > max_chars:
            full = full[:max_chars].rstrip()
            full += "\n\n[上下文已截断]"
        return full

    def _get_next_node_id(self, node: Any, step: StepResult) -> str | None:
        if step.status == "failed":
            return node.next_on_failure
        if node.condition is not None and not node.condition(step):
            return node.next_on_failure
        return node.next_on_success[0] if node.next_on_success else None

    def _run_sequence(
        self,
        requirement: str,
        imported_files: list[str] | None = None,
        knowledge_context: str | None = None,
        step_callback: Callable[[StepResult, int], None] | None = None,
    ) -> list[StepResult]:
        steps: list[StepResult] = []
        current_node_id = self.flow_graph.entry
        visit_count: dict[str, int] = {}

        while current_node_id:
            visit_count[current_node_id] = visit_count.get(current_node_id, 0) + 1
            if visit_count[current_node_id] > self.MAX_NODE_VISITS:
                break

            node = self.flow_graph.get_node(current_node_id)
            full_context = self._build_full_context(requirement, steps)
            if knowledge_context and node.role.title == "编码执行员":
                full_context += "\n\n知识库摘要：\n" + knowledge_context
            context = requirement if current_node_id == self.flow_graph.entry else steps[-1].response
            step = node.role.produce(self.client, context, full_context, imported_files)
            steps.append(step)
            if step_callback:
                try:
                    step_callback(step, len(steps) - 1)
                except Exception:
                    pass
            next_node_id = self._get_next_node_id(node, step)
            if not next_node_id:
                break
            current_node_id = next_node_id

        return steps

    def run(
        self,
        requirement: str,
        imported_files: list[str] | None = None,
        knowledge_context: str | None = None,
        step_callback: Callable[[StepResult, int], None] | None = None,
    ) -> FlowState:
        if self.client is None:
            raise EnvironmentError("API 客户端未配置，请先输入 API Key 并运行。")

        flow = FlowState(requirement=requirement)
        flow.steps = self._run_sequence(
            requirement,
            imported_files=imported_files,
            knowledge_context=knowledge_context,
            step_callback=step_callback,
        )
        return flow
