import os
import requests
from datetime import datetime


class AeroDataBoxAPI:

    def __init__(self):
        self.api_key = os.getenv("RAPIDAPI_KEY")
        self.host = "aerodatabox.p.rapidapi.com"
        self.base_url = f"https://{self.host}"

    @staticmethod
    def delay_minutes(scheduled, updated):
        if not scheduled or not updated:
            return None

        try:
            start = datetime.fromisoformat(
                scheduled.replace("Z", "+00:00")
            )
            end = datetime.fromisoformat(
                updated.replace("Z", "+00:00")
            )
            return int((end - start).total_seconds() / 60)
        except (ValueError, TypeError):
            return None

    def get_flight_status(self, carrier, number, date):

        if not self.api_key:
            return {
                "status": "error",
                "message": "RAPIDAPI_KEY is missing"
            }

        flight_number = f"{carrier}{number}".upper().replace(" ", "")

        url = (
            f"{self.base_url}/flights/number/"
            f"{flight_number}/{date}"
        )

        headers = {
            "x-rapidapi-key": self.api_key,
            "x-rapidapi-host": self.host
        }

        params = {
            "withAircraftImage": "false",
            "withLocation": "false",
            "withFlightPlan": "false",
            "dateLocalRole": "Both"
        }

        try:
            response = requests.get(
                url,
                headers=headers,
                params=params,
                timeout=30
            )

            if response.status_code == 404:
                return {
                    "status": "error",
                    "message": "Flight not found"
                }

            response.raise_for_status()
            data = response.json()

            if not isinstance(data, list) or not data:
                return {
                    "status": "error",
                    "message": "No flight data found"
                }

            if len(data) > 1:
                return {
                    "status": "error",
                    "message": "Multiple matching flights found"
                }

            return self.format_flight(data[0])

        except requests.exceptions.Timeout:
            return {
                "status": "error",
                "message": "Flight tracking request timed out"
            }

        except requests.exceptions.HTTPError as e:
            return {
                "status": "error",
                "message": f"Flight API error: {e.response.status_code}"
            }

        except (requests.exceptions.RequestException, ValueError):
            return {
                "status": "error",
                "message": "Unable to retrieve flight status"
            }

    def format_flight(self, flight):

        departure = flight.get("departure") or {}
        arrival = flight.get("arrival") or {}

        dep_scheduled = departure.get("scheduledTime") or {}
        arr_scheduled = arrival.get("scheduledTime") or {}

        dep_updated = (
            departure.get("actualTime")
            or departure.get("revisedTime")
            or departure.get("predictedTime")
            or {}
        )

        arr_updated = (
            arrival.get("actualTime")
            or arrival.get("revisedTime")
            or arrival.get("predictedTime")
            or {}
        )

        dep_delay = self.delay_minutes(
            dep_scheduled.get("utc"),
            dep_updated.get("utc")
        )

        arr_delay = self.delay_minutes(
            arr_scheduled.get("utc"),
            arr_updated.get("utc")
        )

        return {
            "status": "success",
            "source": "AeroDataBox",

            "flight": {
                "number": flight.get("number", "N/A"),
                "airline": (flight.get("airline") or {}).get(
                    "name", "N/A"
                ),
                "aircraft": (flight.get("aircraft") or {}).get(
                    "model", "N/A"
                )
            },

            "origin": {
                "code": (departure.get("airport") or {}).get(
                    "iata", "N/A"
                ),
                "terminal": departure.get("terminal", "N/A"),
                "gate": departure.get("gate", "N/A")
            },

            "destination": {
                "code": (arrival.get("airport") or {}).get(
                    "iata", "N/A"
                ),
                "terminal": arrival.get("terminal", "N/A")
            },

            "times": {
                "scheduled_departure": dep_scheduled.get("local"),
                "scheduled_arrival": arr_scheduled.get("local"),
                "updated_departure": dep_updated.get("local"),
                "updated_arrival": arr_updated.get("local"),
                "delay_minutes": dep_delay,
                "arrival_delay_minutes": arr_delay
            },

            "flight_status": flight.get("status", "Unknown"),
            "last_updated": flight.get("lastUpdatedUtc")
        }
