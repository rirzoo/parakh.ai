"""Entry point for `adk web adk_agents` (run from backend/): the Phase 5 workflow."""

from parakh.agent import gemini, loaded_years
from parakh.config import get_settings
from parakh.multi_agent import build_workflow

root_agent = build_workflow(gemini(get_settings().answer_model), loaded_years())
