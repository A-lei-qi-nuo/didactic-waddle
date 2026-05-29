import json
from pathlib import Path
from typing import Any


class PromptManager:
    def __init__(self, prompts_folder: str | Path):
        self.prompts_folder = Path(prompts_folder)
        self.prompts = self._load_prompts()

    def _load_prompts(self) -> dict[str, Any]:
        if not self.prompts_folder.exists():
            raise FileNotFoundError(f"找不到 prompts 文件夹：{self.prompts_folder}")
        prompts = {}
        for path in sorted(self.prompts_folder.glob("*.yaml")):
            with path.open("r", encoding="utf-8") as f:
                prompts[path.stem] = self._parse_yaml(f.read())
        return prompts

    @staticmethod
    def _parse_yaml(content: str) -> dict[str, str]:
        result: dict[str, str] = {}
        for line in content.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if ":" in stripped:
                key, value = stripped.split(":", 1)
                result[key.strip()] = value.strip().strip('"')
        return result

    def get_template(self, role_id: str) -> dict[str, str] | None:
        return self.prompts.get(role_id)

    def get_system(self, role_id: str) -> str | None:
        prompt = self.get_template(role_id)
        return prompt.get("system") if prompt else None

    def get_user_template(self, role_id: str) -> str | None:
        prompt = self.get_template(role_id)
        return prompt.get("template") if prompt else None
