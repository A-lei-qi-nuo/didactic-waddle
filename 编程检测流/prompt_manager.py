import os
from typing import Any

from models import PromptTemplate
from yaml_parser import load_simple_yaml


DEFAULT_PROMPTS: dict[str, PromptTemplate] = {
    "requirement_analyst": PromptTemplate(
        "你是一个负责分析产品需求和业务目标的专家，擅长发现用户痛点和商业风险。",
        "你是一名资深产品经理，重点关注用户痛点、业务目标和可落地性。\n"
        "请根据以下用户需求，提炼核心目标、风险点、用户痛点，"
        "并列出最关键的功能模块。\n\n需求：\n{context}\n\n"
        "{imported_files}",
    ),
    "architect": PromptTemplate(
        "你是一个负责系统架构、模块设计和技术选型的专家，擅长分解复杂系统并提升可扩展性。",
        "你是一名软件架构师，目标是把需求拆解成清晰的模块和接口。\n"
        "请根据需求分析结果，设计整体程序结构、模块拆分、数据流和接口关系，"
        "并说明每个模块的职责和部署建议。\n\n需求分析：\n{full_context}",
    ),
    "coder": PromptTemplate(
        "你是一个负责把设计转化为可执行代码的程序员，擅长工程化实践和可维护实现。",
        "你是一名经验丰富的开发工程师，目标是将架构方案落地为可执行代码。\n"
        "请根据架构设计方案和上下文，生成实现思路、关键函数、类结构和数据处理方式，"
        "并指出可能的实现步骤。\n\n架构设计：\n{full_context}",
    ),
    "tester": PromptTemplate(
        "你是一个负责检验逻辑正确性、边界条件和异常处理的测试专家，擅长在方案早期发现问题。",
        "你是一名测试专家，目标是找出方案中的缺陷和风险点。\n"
        "请审查编码执行员的实现思路与输出，找出潜在缺陷、边界问题和测试场景，"
        "并给出测试用例建议。\n\n上下文：\n{full_context}",
    ),
    "optimizer": PromptTemplate(
        "你是一个负责性能优化、结构精简和可维护性的专家，擅长用最小改动达到最大提升。",
        "你是一名优化专家，目标是提升方案的性能和可维护性。\n"
        "请根据测试校验员的反馈，提出代码优化建议、重构方向和性能提升策略。\n\n"
        "上下文：\n{full_context}",
    ),
    "project_manager": PromptTemplate(
        "你是一个负责协调流程和把控交付结果的项目经理，擅长整合各方意见并制定推进方案。",
        "你是一名项目经理，目标是总结前序阶段结果并给出推进建议。\n"
        "请根据目前已生成的内容，指出最关键的交付成果、风险点和下一步执行建议。\n\n"
        "当前上下文：\n{full_context}",
    ),
}


class PromptManager:
    PROMPT_DIR = os.path.join(os.path.dirname(__file__), "prompts")

    def __init__(self, defaults: dict[str, PromptTemplate]):
        self.defaults = defaults
        self.templates: dict[str, PromptTemplate] = {}
        self._load_templates()

    def _load_templates(self) -> None:
        if not os.path.isdir(self.PROMPT_DIR):
            return
        for filename in sorted(os.listdir(self.PROMPT_DIR)):
            if filename.endswith((".yaml", ".yml")):
                role_id = os.path.splitext(filename)[0]
                data = load_simple_yaml(os.path.join(self.PROMPT_DIR, filename))
                if data.get("system") and data.get("template"):
                    self.templates[role_id] = PromptTemplate(data["system"], data["template"])

    def get_system(self, role_id: str) -> str:
        if role_id in self.templates:
            return self.templates[role_id].system
        return self.defaults[role_id].system

    def get_template(self, role_id: str) -> PromptTemplate:
        if role_id in self.templates:
            return self.templates[role_id]
        return self.defaults[role_id]
