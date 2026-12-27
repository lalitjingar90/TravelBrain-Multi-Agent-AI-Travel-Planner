"""Fetches current weather and forecast for the extracted destination."""

import time
from langchain_core.messages import AIMessage

from src.agents.destination import extract_destination
from src.agents.prompts import WEATHER_RESULTS_TEMPLATE
from src.graph.state import TravelState
from src.mcp_servers.local import forecast_mcp_search, weather_mcp_search
from src.utils.async_utils import run_async


def weather_agent(state: TravelState):
    start_time = time.time()
    query = state.get("user_query", "")
    status = "live"

    # 1. Extract destination safely
    try:
        city = extract_destination(query).strip()
        if not city:
            raise ValueError("Empty destination returned")
    except Exception as err:
        city = ""
        status = "fallback"
        print(f"[weather_agent] destination extraction failed ({err})")

    # 2. Fetch current weather
    if city:
        try:
            weather_data = run_async(weather_mcp_search(city))
        except Exception as err:
            status = "partial"
            print(f"[weather_agent] current weather MCP failed ({err})")
            weather_data = (
                f"Live weather unavailable for {city}. "
                "Provide typical seasonal weather guidance."
            )
    else:
        weather_data = "Destination could not be identified; note typical seasonal weather."

    # 3. Fetch forecast
    if city:
        try:
            forecast_data = run_async(forecast_mcp_search(city))
        except Exception as err:
            status = "partial" if status == "live" else "fallback"
            print(f"[weather_agent] forecast MCP failed ({err})")
            forecast_data = (
                f"Live forecast unavailable for {city}. "
                "Advise packing based on the current season."
            )
    else:
        forecast_data = "Live forecast unavailable; advise checking weather closer to travel dates."

    elapsed = time.time() - start_time
    print(f"[weather_agent] completed in {elapsed:.2f}s | status: {status}")

    return {
        "weather_results": WEATHER_RESULTS_TEMPLATE.format(
            weather_data=weather_data,
            forecast_data=forecast_data,
        ),
        "messages": [
            AIMessage(content=f"Weather information fetched ({status})")
        ],
    }

    