
import os
import requests
from datetime import datetime, timedelta


class RapidAPIFlightAPI:

    def __init__(self):
        self.api_key = os.getenv("RAPIDAPI_KEY")
        self.host = "google-flights-api5.p.rapidapi.com"
        self.url = f"https://{self.host}/v2/google-flights/"

    def search_flights(
        self,
        origin,
        destination,
        departure_date="",
        passengers=1,
        travel_class="ECONOMY"
    ):

        if not self.api_key:
            return {
                "status": "error",
                "error": "RAPIDAPI_KEY is missing"
            }

        if not departure_date:
            departure_date = (
                datetime.now() + timedelta(days=7)
            ).strftime("%Y-%m-%d")

        headers = {
            "x-rapidapi-key": self.api_key,
            "x-rapidapi-host": self.host
        }

        params = {
            "departure_id": origin.upper(),
            "arrival_id": destination.upper(),
            "outbound_date": departure_date,
            "adults": str(passengers or 1),
            "currency": "INR",
            "hl": "en",
            "gl": "in",
            "trip": "one-way",
            "travel_class": travel_class or "ECONOMY",
            "children": "0",
            "infants": "0",
            "infants_in_seat": "0",
            "infants_on_lap": "0",
            "retries": "3"
        }

        try:
            response = requests.get(
                self.url,
                headers=headers,
                params=params,
                timeout=60
            )

            response.raise_for_status()
            return response.json()

        except requests.exceptions.Timeout:
            return {
                "status": "error",
                "error": "Flight search timed out"
            }

        except (requests.exceptions.RequestException, ValueError) as e:
            return {
                "status": "error",
                "error": str(e)
            }

def normalize_flights(raw_data):
    if raw_data.get("status") == "error":
        return raw_data

    if not raw_data.get("success"):
        return {
            "status": "error",
            "message": "Flight provider request failed",
            "all_flights": []
        }

    formatted = []

    def find_flights(node):
        if isinstance(node, dict):
            if "price" in node and isinstance(node.get("flights"), list):
                yield node
            else:
                for value in node.values():
                    yield from find_flights(value)

        elif isinstance(node, list):
            for item in node:
                yield from find_flights(item)

    for item in find_flights(raw_data.get("data", {})):
        segments = item.get("flights", [])

        if not segments:
            continue

        first = segments[0]
        last = segments[-1]

        departure = first.get("departure_airport", {})
        arrival = last.get("arrival_airport", {})

        duration = item.get("total_duration", 0)

        departure_time = departure.get("time", "")
        arrival_time = arrival.get("time", "")

        flight = {
            "flight_id": item.get("departure_token", ""),
            "airline": first.get("airline", ""),
            "airline_name": first.get("airline", ""),
            "flight_number": first.get("flight_number", ""),
            "source": departure.get("id", ""),
            "destination": arrival.get("id", ""),
            "departure_date": departure_time[:10],
            "arrival_date": arrival_time[:10],
            "departure_time": departure_time[11:16],
            "arrival_time": arrival_time[11:16],
            "duration": f"PT{duration // 60}H{duration % 60}M",
            "duration_minutes": duration,
            "stops": len(segments) - 1,
            "total_price": item["price"],
            "currency": "INR",
            "cabin_class": first.get("travel_class", ""),
            "aircraft_type": first.get("airplane", ""),
            "api_source": "rapidapi_google_flights"
        }

        formatted.append(flight)

    if not formatted:
        return {
            "status": "no_flights",
            "message": "No flights found",
            "all_flights": [],
            "flights": []
        }

    formatted.sort(key=lambda x: x["total_price"])

    return {
        "status": "success",
        "source": "rapidapi_google_flights",
        "total_results": len(formatted),
        "cheapest_flight": formatted[0],
        "fastest_flight": min(
            formatted,
            key=lambda x: x["duration_minutes"]
        ),
        "all_flights": formatted[:10]
    }
