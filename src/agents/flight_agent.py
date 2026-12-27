"""Turns the user query into concrete flight guidance using AviationStack MCP."""

import time
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from src.agents.prompts import FLIGHT_AGENT_PROMPT, FLIGHT_SYSTEM_PROMPT
from src.clients.llm import get_llm
from src.config.settings import (
    AIRLINE_DATA_CHAR_LIMIT,
    AIRPORT_DATA_CHAR_LIMIT,
)
from src.graph.state import TravelState
from src.mcp_servers.local import aviation_mcp_call
from src.utils.async_utils import bump_llm_calls, run_async, truncate


def flight_agent(state: TravelState):
    start_time = time.time()
    query = state.get("user_query", "")
    status = "live"

    # 1. Try fetching live airport/airline data from AviationStack MCP
    try:
        airports = run_async(aviation_mcp_call("list_airports"))
        airlines = run_async(aviation_mcp_call("list_airlines"))
        airport_text = truncate(airports, AIRPORT_DATA_CHAR_LIMIT)
        airline_text = truncate(airlines, AIRLINE_DATA_CHAR_LIMIT)
    except Exception as mcp_err:
        status = "fallback"
        print(f"[flight_agent] MCP unavailable ({mcp_err}); falling back to LLM estimate.")
        airport_text = "Live airport data unavailable (API error or rate limit)."
        airline_text = "Live airline data unavailable. Provide approximate Indian/budget airline options and rough INR cost estimates, clearly marked as estimated."

    # 2. Generate flight guidance (works even if MCP failed)
    try:
        prompt = FLIGHT_AGENT_PROMPT.format(
            query=query,
            airport_data=airport_text,
            airline_data=airline_text,
        )

        response = get_llm().invoke([
            SystemMessage(content=FLIGHT_SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ])
        flight_data = response.content
    except Exception as llm_err:
        status = "failed"
        flight_data = f"Flight information unavailable (LLM error): {str(llm_err)}"

    elapsed = time.time() - start_time
    print(f"[flight_agent] completed in {elapsed:.2f}s | status: {status}")

    return {
        "flight_results": flight_data,
        "messages": [
            AIMessage(content=f"Flight recommendations generated ({status})")
        ],
        "llm_calls": bump_llm_calls(state),
    }

    