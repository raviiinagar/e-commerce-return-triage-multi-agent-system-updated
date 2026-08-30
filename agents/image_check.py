"""Backward-compatible import for the production image agent."""

from agents.image_agent import run_image_agent

run_image_check = run_image_agent
run = run_image_agent
