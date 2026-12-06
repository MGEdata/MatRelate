"""Shared, serializable prompt inputs. No file upload or global mutable settings."""
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class MaterialRole(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(min_length=1, pattern=r"^[A-Za-z][A-Za-z0-9_]*$")
    label: str = Field(min_length=1)
    description: str = ""


class PromptConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scene: str = "材料加工 / material processing"
    domain_definitions: str = ""
    material_roles: list[MaterialRole] = Field(default_factory=lambda: [
        MaterialRole(key="input_material", label="输入材料 / input material",
                     description="参与当前加工过程的原材料 / Input to the current process."),
    ])
    # Markdown always comes from prompts/{zh,en}. Select only the example folder.
    # None loads that folder, [] disables that stage, and a list overrides the file.
    examples_dir: str | None = None
    skeleton_examples: Any = None
    material_examples: Any = None
    sample_examples: Any = None

    @model_validator(mode="after")
    def check_contract(self):
        keys = [role.key for role in self.material_roles]
        if not keys or len(keys) != len(set(keys)):
            raise ValueError("material_roles must contain unique, nonempty role keys")
        return self


def resolve_prompt_config(value=None) -> PromptConfig:
    return value if isinstance(value, PromptConfig) else PromptConfig.model_validate(value or {})
