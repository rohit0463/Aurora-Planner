import os
import requests
from datetime import datetime, timedelta, timezone
from statistics import mean


class FlightDelayAnalysis:

    def __init__(self):
        self.api_key = os.getenv("RAPIDAPI_KEY")
        self.host = "aerodatabox.p.rapidapi.com"

    def analyze(self, carrier, number):

        if not self.api_key:
            return {
                "status": "error",
                "message": "RAPIDAPI_KEY is missing"
            }

        flight_number = f"{carrier}{number}".upper().replace(" ", "")

        today = datetime.now(timezone.utc).date()
        end_date = today - timedelta(days=1)
        start_date = end_date - timedelta(days=6)

        url = (
            f"https://{self.host}/flights/number/"
            f"{flight_number}/{start_date}/{end_date}"
        )

        headers = {
            "x-rapidapi-key": self.api_key,
            "x-rapidapi-host": self.host
        }

        params = {"dateLocalRole": "Departure"}

        try:
            response = requests.get(
                url,
                headers=headers,
                params=params,
                timeout=30
            )

            if response.status_code == 204:
                return {
                    "status": "error",
                    "message": "No historical flights found"
                }

            response.raise_for_status()
            flights = response.json()

            if not isinstance(flights, list):
                return {
                    "status": "error",
                    "message": "Unexpected API response"
                }

            delays = []
            history = []
            seen = set()

            for flight in flights:

                if flight.get("status") != "Arrived":
                    continue

                departure = flight.get("departure") or {}
                arrival = flight.get("arrival") or {}

                scheduled = (
                    arrival.get("scheduledTime") or {}
                ).get("utc")

                revised = (
                    arrival.get("actualTime")
                    or arrival.get("revisedTime")
                    or {}
                ).get("utc")

                if not scheduled or not revised:
                    continue

                try:
                    scheduled_dt = datetime.fromisoformat(
                        scheduled.replace("Z", "+00:00")
                    )

                    revised_dt = datetime.fromisoformat(
                        revised.replace("Z", "+00:00")
                    )

                    delay = round(
                        (revised_dt - scheduled_dt)
                        .total_seconds() / 60
                    )

                except (ValueError, TypeError):
                    continue

                flight_date = (
                    departure.get("scheduledTime") or {}
                ).get("local", "")[:10]

                origin = (
                    departure.get("airport") or {}
                ).get("iata")

                destination = (
                    arrival.get("airport") or {}
                ).get("iata")

                identity = (
                    flight.get("number"),
                    origin,
                    destination,
                    scheduled
                )

                if identity in seen:
                    continue

                seen.add(identity)
                delays.append(delay)

                history.append({
                    "date": flight_date,
                    "origin": origin,
                    "destination": destination,
                    "delay_minutes": delay
                })

            if not delays:
                return {
                    "status": "error",
                    "message": "Insufficient completed flight data"
                }

            total = len(delays)

            def percentage(condition):
                return round(
                    sum(1 for d in delays if condition(d))
                    / total * 100, 1
                )

            average_delay = round(mean(delays), 1)

            if total < 5:
                recommendation = (
                    "Limited historical data. "
                    "Check your airline for current updates."
                )
            elif average_delay >= 60:
                recommendation = (
                    "Recent flights have experienced substantial "
                    "arrival delays. Allow extra connection time."
                )
            else:
                recommendation = (
                    "Review current flight status before travelling. "
                    "Historical performance does not guarantee "
                    "future arrival times."
                )

            return {
                "status": "success",
                "source": "AeroDataBox",
                "flight_number": flight_number,
                "date_from": str(start_date),
                "date_to": str(end_date),
                "flights_analyzed": total,

                "average_delay_minutes": average_delay,
                "minimum_delay_minutes": min(delays),
                "maximum_delay_minutes": max(delays),

                "historical_frequency": {
                    "on_time": percentage(lambda d: d < 15),
                    "delayed_15_min": percentage(
                        lambda d: 15 <= d < 30
                    ),
                    "delayed_30_min": percentage(
                        lambda d: 30 <= d < 60
                    ),
                    "delayed_60_min": percentage(
                        lambda d: d >= 60
                    )
                },

                "history": sorted(
                    history, key=lambda f: f["date"]
                ),

                "recommendation": recommendation,

                "disclaimer": (
                    "Based on historical reported arrival times. "
                    "Not a guaranteed future prediction."
                )
            }

        except requests.exceptions.Timeout:
            return {
                "status": "error",
                "message": "Flight history request timed out"
            }

        except requests.exceptions.HTTPError as e:
            return {
                "status": "error",
                "message": f"Flight history API error: {e.response.status_code}"
            }

        except (requests.exceptions.RequestException, ValueError):
            return {
                "status": "error",
                "message": "Unable to retrieve flight history"
            }
