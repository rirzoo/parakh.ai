"""Entry point for `adk web adk_agents` (run from backend/): ADK looks for `root_agent`."""

from parakh.agent import build_agent, gemini, loaded_years
from parakh.config import get_settings

root_agent = build_agent(gemini(get_settings().answer_model), loaded_years())
