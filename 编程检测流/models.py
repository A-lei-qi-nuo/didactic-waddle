from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class PromptTemplate:
    system: str
    template: str

    def render(self, context: str, full_context: str, imported_files: list[str] | None = None) -> str:
        imported_files_text = ""
        if imported_files:
            imported_files_text = "\n".join(f"- {file_path}" for file_path in imported_files)
        return self.template.format(
            context=context,
            full_context=full_context,
            imported_files=imported_files_text,
        )


@dataclass
class StepResult:
    role_title: str
    prompt: str
    response: str
    context_inputs: list[str]
    status: str = "pending"
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    finished_at: datetime | None = None
    error: str | None = None
    is_error: bool = False
    retry_count: int = 0


@dataclass
class FlowState:
    requirement: str
    steps: list[StepResult] = field(default_factory=list)
    current_step: int = 0
    retry_count: dict[str, int] = field(default_factory=dict)

    def last_steps_text(self) -> str:
        parts = [f"需求：{self.requirement}"]
        for step in self.steps:
            parts.append(f"[{step.role_title}] Prompt:\n{step.prompt}\nResponse:\n{step.response}")
        return "\n\n".join(parts)

    def truncate_after(self, role_title: str) -> None:
        index = next((i for i, step in enumerate(self.steps) if step.role_title == role_title), None)
        if index is None:
            return
        self.steps = self.steps[: index + 1]

    def add_step(self, step: StepResult) -> None:
        self.steps.append(step)
