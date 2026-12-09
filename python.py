import requests
import pandas as pd
from datetime import datetime
import os
import pytz
import time

# --- CONFIGURATION ---
API_KEY = os.environ.get("APIKEY")
if not API_KEY:
    raise ValueError("Error: APIKEY environment variable is missing.")

ist = pytz.timezone('Asia/Kolkata')

# Update the filename for each sector (e.g., "Sector_19_Traffic_Data.csv")
MASTER_CSV = "Sector_XX_Traffic_Data.csv"

# Central Origin for Commute Route Analysis (change only if needed)
ORIGIN_NAME = "DPS GBN (Sec 132)"
ORIGIN_COORD = "28.5020,77.3620"

# Paste your sector's locations below using the format shown
LOCATIONS = [
    {"name": "Location 1", "lat": 28.574569, "lon": 77.32751},
    {"name": "Location 2", "lat": 28.575358, "lon": 77.326781},
    {"name": "Location 3", "lat": 28.575566, "lon": 77.326748},
    {"name": "Location 4", "lat": 28.576158, "lon": 77.326218},
    {"name": "Location 5", "lat": 28.576017, "lon": 77.325782},
    {"name": "Location 6", "lat": 28.575265, "lon": 77.324799},
    {"name": "Location 7", "lat": 28.573647, "lon": 77.326549},
    {"name": "Location 8", "lat": 28.574023, "lon": 77.328129},
    {"name": "Location 9", "lat": 28.574845, "lon": 77.329295},
    {"name": "Location 10", "lat": 28.576861, "lon": 77.332661},
    {"name": "Location 11", "lat": 28.575561, "lon": 77.334163},
    {"name": "Location 12", "lat": 28.574475, "lon": 77.332313},
    {"name": "Location 13", "lat": 28.572354, "lon": 77.329684},
    {"name": "Location 14", "lat": 28.578405, "lon": 77.329033},
    {"name": "Location 15", "lat": 28.578999, "lon": 77.33062}
]

ICON_CATEGORY_MAP = {
    0: "Unknown", 1: "Accident", 2: "Fog", 3: "Dangerous Conditions",
    4: "Rain", 5: "Ice", 6: "Jam", 7: "Lane Closed", 8: "Road Closed",
    9: "Road Works", 10: "Wind", 11: "Flooding", 14: "Broken Down Vehicle"
}

MAGNITUDE_MAP = {
    0: "Unknown", 1: "Minor", 2: "Moderate", 3: "Major", 4: "Undefined/Closed"
}

COLUMNS = [
    "Timestamp", "Run_Number", "Location", "Latitude", "Longitude", "Origin_Reference",
    "Flow_Functional_Road_Class", "Flow_Current_Speed_kmh", "Flow_Free_Flow_Speed_kmh",
    "Flow_Speed_Ratio", "Flow_Current_Travel_Time_sec", "Flow_Free_Flow_Travel_Time_sec",
    "Flow_Segment_Delay_sec", "Flow_Confidence_Score", "Flow_Road_Closure",
    "Flow_Segment_Geometry_Points", "Route_Distance_km", "Route_Live_Travel_Time_sec",
    "Route_No_Traffic_Time_sec", "Route_Historic_Traffic_Time_sec",
    "Route_Live_Incidents_Time_sec", "Route_Traffic_Delay_sec", "Route_Congested_Distance_m",
    "Route_Departure_Time", "Route_Arrival_Time", "Incident_Count", "Incident_Categories",
    "Incident_Magnitudes", "Incident_Descriptions", "Incident_Total_Delay_sec",
    "Incident_Total_Length_m", "Incident_From_Locations", "Incident_To_Locations",
    "Incident_Road_Numbers"
]

# Auto-increment Run_Number from existing CSV
run_number = 1
if os.path.exists(MASTER_CSV):
    try:
        existing_df = pd.read_csv(MASTER_CSV, usecols=["Run_Number"])
        if not existing_df.empty and existing_df["Run_Number"].notna().any():
            run_number = int(existing_df["Run_Number"].max()) + 1
    except Exception:
        run_number = 1

current_time = datetime.now(ist).strftime("%Y-%m-%d %H:%M:%S")
batch_records = []

print(f"Starting Run {run_number} for {len(LOCATIONS)} locations at {current_time}...")

for loc in LOCATIONS:
    lat, lon = loc["lat"], loc["lon"]
    record = {
        "Timestamp": current_time,
        "Run_Number": run_number,
        "Location": loc["name"],
        "Latitude": lat,
        "Longitude": lon,
        "Origin_Reference": ORIGIN_NAME
    }

    # 1. Flow Segment API
    flow_url = (
        f"https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json"
        f"?key={API_KEY}&point={lat},{lon}&unit=KMPH&openLr=false"
    )
    try:
        flow_resp = requests.get(flow_url, timeout=10).json()
        flow = flow_resp.get("flowSegmentData", {})
        curr_speed = flow.get("currentSpeed")
        free_speed = flow.get("freeFlowSpeed")
        curr_tt = flow.get("currentTravelTime", 0)
        free_tt = flow.get("freeFlowTravelTime", 0)
        coords_list = flow.get("coordinates", {}).get("coordinate", [])

        record.update({
            "Flow_Functional_Road_Class": flow.get("frc"),
            "Flow_Current_Speed_kmh": curr_speed,
            "Flow_Free_Flow_Speed_kmh": free_speed,
            "Flow_Speed_Ratio": round(curr_speed / free_speed, 3) if curr_speed and free_speed else None,
            "Flow_Current_Travel_Time_sec": curr_tt,
            "Flow_Free_Flow_Travel_Time_sec": free_tt,
            "Flow_Segment_Delay_sec": curr_tt - free_tt,
            "Flow_Confidence_Score": flow.get("confidence"),
            "Flow_Road_Closure": flow.get("roadClosure"),
            "Flow_Segment_Geometry_Points": len(coords_list)
        })
    except Exception as e:
        print(f"[Flow Error] {loc['name']}: {e}")

    # 2. Routing API
    route_url = (
        f"https://api.tomtom.com/routing/1/calculateRoute/{ORIGIN_COORD}:{lat},{lon}/json"
        f"?key={API_KEY}&computeTravelTimeFor=all&routeType=fastest&traffic=true"
    )
    try:
        route_resp = requests.get(route_url, timeout=10).json()
        if "routes" in route_resp and len(route_resp["routes"]) > 0:
            summary = route_resp["routes"][0].get("summary", {})
            record.update({
                "Route_Distance_km": round(summary.get("lengthInMeters", 0) / 1000, 3),
                "Route_Live_Travel_Time_sec": summary.get("travelTimeInSeconds"),
                "Route_No_Traffic_Time_sec": summary.get("noTrafficTravelTimeInSeconds"),
                "Route_Historic_Traffic_Time_sec": summary.get("historicTrafficTravelTimeInSeconds"),
                "Route_Live_Incidents_Time_sec": summary.get("liveTrafficIncidentsTravelTimeInSeconds"),
                "Route_Traffic_Delay_sec": summary.get("trafficDelayInSeconds"),
                "Route_Congested_Distance_m": summary.get("trafficLengthInMeters"),
                "Route_Departure_Time": summary.get("departureTime"),
                "Route_Arrival_Time": summary.get("arrivalTime")
            })
    except Exception as e:
        print(f"[Routing Error] {loc['name']}: {e}")

    # 3. Incident Details v5 API
    bbox = f"{lon - 0.007},{lat - 0.007},{lon + 0.007},{lat + 0.007}"
    fields = (
        "{incidents{type,properties{id,iconCategory,magnitudeOfDelay,"
        "events{description,code},startTime,endTime,from,to,length,delay,"
        "roadNumbers,timeValidity,probabilityOfOccurrence,numberOfReports}}}"
    )
    incident_url = (
        f"https://api.tomtom.com/traffic/services/5/incidentDetails"
        f"?key={API_KEY}&bbox={bbox}&fields={fields}&language=en-GB&t=1111"
    )
    try:
        inc_resp = requests.get(incident_url, timeout=10).json()
        incidents = inc_resp.get("incidents", [])

        categories, magnitudes, descriptions = [], [], []
        from_streets, to_streets, roads = [], [], []
        total_inc_delay = 0
        total_inc_length = 0

        for inc in incidents:
            props = inc.get("properties", {})
            cat_code = props.get("iconCategory", 0)
            mag_code = props.get("magnitudeOfDelay", 0)

            categories.append(ICON_CATEGORY_MAP.get(cat_code, str(cat_code)))
            magnitudes.append(MAGNITUDE_MAP.get(mag_code, str(mag_code)))

            if props.get("from"):
                from_streets.append(props["from"])
            if props.get("to"):
                to_streets.append(props["to"])
            if props.get("roadNumbers"):
                roads.extend(props["roadNumbers"])

            total_inc_delay += props.get("delay") or 0
            total_inc_length += props.get("length") or 0

            for ev in props.get("events", []):
                if ev.get("description"):
                    descriptions.append(ev["description"])

        record.update({
            "Incident_Count": len(incidents),
            "Incident_Categories": " | ".join(categories) if categories else "None",
            "Incident_Magnitudes": " | ".join(magnitudes) if magnitudes else "None",
            "Incident_Descriptions": " | ".join(set(descriptions)) if descriptions else "None",
            "Incident_Total_Delay_sec": total_inc_delay,
            "Incident_Total_Length_m": total_inc_length,
            "Incident_From_Locations": " | ".join(from_streets) if from_streets else "None",
            "Incident_To_Locations": " | ".join(to_streets) if to_streets else "None",
            "Incident_Road_Numbers": ", ".join(set(roads)) if roads else "None"
        })
    except Exception as e:
        print(f"[Incident Error] {loc['name']}: {e}")

    batch_records.append(record)
    time.sleep(0.5)

if batch_records:
    df_batch = pd.DataFrame(batch_records).reindex(columns=COLUMNS)
    file_exists = os.path.exists(MASTER_CSV)
    df_batch.to_csv(MASTER_CSV, mode='a', header=not file_exists, index=False, lineterminator='\n')
    print(f"Successfully appended {len(batch_records)} rows (Run {run_number}) to {MASTER_CSV}.")
