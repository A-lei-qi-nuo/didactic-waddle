import abc
from typing import Any

from models import PromptTemplate, StepResult


class Role(abc.ABC):
    """抽象角色，负责生成每个窗口中的思考结果。"""

    def __init__(
        self,
        role_id: str,
        title: str,
        default_system: str,
        default_template: str,
        persona: str,
        max_tokens: int = 800,
    ):
        self.id = role_id
        self.title = title
        self.persona = persona
        self.max_tokens = max_tokens
        self.default_template = PromptTemplate(default_system, default_template)
        self.prompt_manager: Any = None

    def set_prompt_manager(self, manager: Any) -> None:
        self.prompt_manager = manager

    def _system_prompt(self) -> str:
        if self.prompt_manager:
            return self.prompt_manager.get_system(self.id)
        return self.default_template.system

    def build_prompt(
        self,
        context: str,
        full_context: str,
        imported_files: list[str] | None = None,
    ) -> str:
        template = self.default_template
        if self.prompt_manager:
            template = self.prompt_manager.get_template(self.id)
        return template.render(context=context, full_context=full_context, imported_files=imported_files)

    def produce(
        self,
        client: Any,
        context: str,
        full_context: str,
        imported_files: list[str] | None = None,
    ) -> StepResult:
        prompt = self.build_prompt(context, full_context, imported_files)
        step = StepResult(
            role_title=self.title,
            prompt=prompt,
            response="",
            context_inputs=[context, full_context],
            status="running",
        )
        response = client.chat(self._system_prompt(), prompt, max_tokens=self.max_tokens)
        step.response = response
        step.finished_at = step.started_at
        if self._is_error_response(response):
            step.status = "failed"
            step.is_error = True
            step.error = response
            return step
        step.status = "done"
        return step

    @classmethod
    def _is_error_response(cls, response: str) -> bool:
        if not isinstance(response, str) or not response:
            return True
        error_prefixes = (
            "API 请求失败",
            "网络错误",
            "未知错误",
            "API 错误",
            "流程已被用户取消",
            "未获得有效回复",
        )
        return response.startswith(error_prefixes)


class RequirementAnalyst(Role):
    def __init__(self):
        super().__init__(
            role_id="requirement_analyst",
            title="需求分析员",
            default_system="你是一个负责分析产品需求和业务目标的专家，擅长发现用户痛点和商业风险。",
            default_template=(
                "你是一名资深产品经理，重点关注用户痛点、业务目标和可落地性。\n"
                "请根据以下用户需求，提炼核心目标、风险点、用户痛点，"
                "并列出最关键的功能模块。\n\n需求：\n{context}\n\n"
                "{imported_files}"
            ),
            persona="资深产品经理｜以用户价值为核心，优先级敏感，擅长把控业务方向。",
            max_tokens=600,
        )


class Architect(Role):
    def __init__(self):
        super().__init__(
            role_id="architect",
            title="架构设计师",
            default_system="你是一个负责系统架构、模块设计和技术选型的专家，擅长分解复杂系统并提升可扩展性。",
            default_template=(
                "你是一名软件架构师，目标是把需求拆解成清晰的模块和接口。\n"
                "请根据需求分析结果，设计整体程序结构、模块拆分、数据流和接口关系，"
                "并说明每个模块的职责和部署建议。\n\n需求分析：\n{full_context}"
            ),
            persona="软件架构师｜关注模块职责、耦合度和部署可行性，擅长高内聚低耦合设计。",
            max_tokens=1200,
        )


class Coder(Role):
    def __init__(self):
        super().__init__(
            role_id="coder",
            title="编码执行员",
            default_system="你是一个负责把设计转化为可执行代码的程序员，擅长工程化实践和可维护实现。",
            default_template=(
                "你是一名经验丰富的开发工程师，目标是将架构方案落地为可执行代码。\n"
                "请根据架构设计方案和上下文，生成实现思路、关键函数、类结构和数据处理方式，"
                "并指出可能的实现步骤。\n\n架构设计：\n{full_context}"
            ),
            persona="资深开发工程师｜注重可读性、可复用性和实现细节，目标是落地可靠代码。",
            max_tokens=1000,
        )


class Tester(Role):
    def __init__(self):
        super().__init__(
            role_id="tester",
            title="测试校验员",
            default_system="你是一个负责检验逻辑正确性、边界条件和异常处理的测试专家，擅长在方案早期发现问题。",
            default_template=(
                "你是一名测试专家，目标是找出方案中的缺陷和风险点。\n"
                "请审查编码执行员的实现思路与输出，找出潜在缺陷、边界问题和测试场景，"
                "并给出测试用例建议。\n\n上下文：\n{full_context}"
            ),
            persona="测试专家｜关注稳定性、异常场景和真实用户行为，擅长制定高覆盖测试策略。",
            max_tokens=700,
        )


class Optimizer(Role):
    def __init__(self):
        super().__init__(
            role_id="optimizer",
            title="优化调优员",
            default_system="你是一个负责性能优化、结构精简和可维护性的专家，擅长用最小改动达到最大提升。",
            default_template=(
                "你是一名优化专家，目标是提升方案的性能和可维护性。\n"
                "请根据测试校验员的反馈，提出代码优化建议、重构方向和性能提升策略。\n\n"
                "上下文：\n{full_context}"
            ),
            persona="性能优化师｜关注运行成本、代码复杂度和长期维护，擅长给出可执行改进方案。",
            max_tokens=800,
        )


class ProjectManager(Role):
    def __init__(self):
        super().__init__(
            role_id="project_manager",
            title="项目经理",
            default_system="你是一个负责协调流程和把控交付结果的项目经理，擅长整合各方意见并制定推进方案。",
            default_template=(
                "你是一名项目经理，目标是总结前序阶段结果并给出推进建议。\n"
                "请根据目前已生成的内容，指出最关键的交付成果、风险点和下一步执行建议。\n\n"
                "当前上下文：\n{full_context}"
            ),
            persona="项目总管｜关注全局目标、风险控制、交付时间与资源协调，擅长给出执行建议。",
            max_tokens=600,
        )
