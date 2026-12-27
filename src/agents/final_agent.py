"""Formats everything the other agents produced into the user-facing answer."""

import time
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from src.agents.prompts import FINAL_AGENT_PROMPT, FINAL_SYSTEM_PROMPT
from src.clients.llm import get_llm
from src.graph.state import TravelState
from src.utils.async_utils import bump_llm_calls


def final_agent(state: TravelState):
    start_time = time.time()

    prompt = FINAL_AGENT_PROMPT.format(
        user_query=state.get("user_query", ""),
        flight_results=state.get("flight_results") or "Live flight data unavailable; provide rough INR estimate.",
        hotel_results=state.get("hotel_results") or "Live hotel data unavailable; suggest budget-friendly options in INR.",
        weather_results=state.get("weather_results") or "Live weather data unavailable; note typical seasonal weather.",
        itinerary=state.get("itinerary") or "No pre-built itinerary; generate a concise day-by-day plan.",
    )

    try:
        response = get_llm().invoke([
            SystemMessage(content=FINAL_SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ])
        elapsed = time.time() - start_time
        print(f"[final_agent] completed in {elapsed:.2f}s | status: ok")
    except Exception as err:
        elapsed = time.time() - start_time
        print(f"[final_agent] failed in {elapsed:.2f}s | error: {err}")
        response = AIMessage(
            content=(
                "Sorry, I couldn't generate the final summary right now due to an LLM error. "
                "Here is the raw itinerary gathered so far:\n\n"
                f"{state.get('itinerary', 'No itinerary available.')}"
            )
        )

    return {
        "messages": [response],
        "llm_calls": bump_llm_calls(state),
    }