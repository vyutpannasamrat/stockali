"""Stage 1: Deterministic Indian Geographic Hierarchy Generator (State -> District -> City/Town -> Locality)."""
from __future__ import annotations

import argparse
import asyncio
import json
import math
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.data.india_config import ScaleConfig, det_uuid, get_scale_config
from app.models.geography import IndiaCity, IndiaDistrict, IndiaLocality, IndiaState


@dataclass(frozen=True)
class CitySpec:
    state_code: str
    state_name: str
    district_name: str
    district_code: str
    city_name: str
    city_tier: str  # metro | tier1 | tier2
    lat: float
    lon: float
    pincode_prefix: str
    localities: tuple[tuple[str, str], ...]  # (name, urban_density)


# 8 States, 24 Cities/Towns across multiple districts (some districts share multiple towns), 180 Localities
INDIA_GEO_CATALOG: tuple[CitySpec, ...] = (
    # 1. Karnataka
    CitySpec(
        "KA", "Karnataka", "Bengaluru Urban", "KA-BLR", "Bengaluru", "metro", 12.9716, 77.5946, "560",
        (
            ("Indiranagar", "high"), ("Koramangala", "high"), ("Jayanagar", "high"),
            ("Malleshwaram", "high"), ("Whitefield", "high"), ("HSR Layout", "high"),
            ("BTM Layout", "high"), ("Marathahalli", "high"), ("Yelahanka", "medium"),
            ("Rajajinagar", "medium"), ("Electronic City", "medium"), ("Banashankari", "medium"),
        ),
    ),
    CitySpec(
        "KA", "Karnataka", "Mysuru", "KA-MYS", "Mysuru", "tier1", 12.2958, 76.6394, "570",
        (
            ("Gokulam", "medium"), ("Vijayanagar", "medium"), ("Saraswathipuram", "medium"),
            ("Kuvempunagar", "medium"), ("Nazarbad", "low"), ("Hebbal Industrial", "low"),
        ),
    ),
    CitySpec(
        "KA", "Karnataka", "Dakshina Kannada", "KA-DK", "Mangaluru", "tier1", 12.9141, 74.8560, "575",
        (
            ("Hampankatta", "medium"), ("Kadri", "medium"), ("Bejai", "medium"),
            ("Kankanady", "medium"), ("Surathkal", "low"), ("Derebail", "low"),
        ),
    ),
    CitySpec(
        "KA", "Karnataka", "Dharwad", "KA-DHW", "Hubballi", "tier2", 15.3647, 75.1240, "580",
        (
            ("Vidyanagar", "medium"), ("Keshwapur", "medium"), ("Deshpande Nagar", "medium"),
            ("Gokul Road", "low"), ("Unkal", "low"),
        ),
    ),
    # 2. Telangana
    CitySpec(
        "TS", "Telangana", "Hyderabad", "TS-HYD", "Hyderabad", "metro", 17.3850, 78.4867, "500",
        (
            ("Banjara Hills", "high"), ("Jubilee Hills", "high"), ("Madhapur", "high"),
            ("Gachibowli", "high"), ("Kondapur", "high"), ("Kukatpally", "high"),
            ("Ameerpet", "high"), ("Begumpet", "medium"), ("Secunderabad", "high"),
            ("Dilsukhnagar", "medium"), ("LB Nagar", "medium"), ("Miyapur", "medium"),
        ),
    ),
    CitySpec(
        "TS", "Telangana", "Warangal", "TS-WGL", "Warangal", "tier1", 17.9689, 79.5941, "506",
        (
            ("Hanamkonda", "medium"), ("Kazipet", "medium"), ("Subedari", "medium"),
            ("Nakkalagutta", "low"), ("Hunter Road", "low"),
        ),
    ),
    CitySpec(
        "TS", "Telangana", "Nizamabad", "TS-NZB", "Nizamabad", "tier2", 18.6725, 78.0941, "503",
        (
            ("Khaleelwadi", "medium"), ("Vinayak Nagar", "medium"), ("Subhash Nagar", "low"),
            ("Kanteshwar", "low"),
        ),
    ),
    # 3. Andhra Pradesh
    CitySpec(
        "AP", "Andhra Pradesh", "Visakhapatnam", "AP-VSP", "Visakhapatnam", "tier1", 17.6868, 83.2185, "530",
        (
            ("MVP Colony", "high"), ("Dwaraka Nagar", "high"), ("Seethammadhara", "medium"),
            ("Madhurawada", "medium"), ("Gajuwaka", "medium"), ("Rushikonda", "low"),
            ("Siripuram", "medium"), ("NAD Junction", "low"),
        ),
    ),
    CitySpec(
        "AP", "Andhra Pradesh", "NTR", "AP-NTR", "Vijayawada", "tier1", 16.5062, 80.6480, "520",
        (
            ("Benz Circle", "high"), ("Patamata", "medium"), ("Governorpet", "high"),
            ("Moghalrajpuram", "medium"), ("Poranki", "low"), ("Gollapudi", "low"),
        ),
    ),
    CitySpec(
        "AP", "Andhra Pradesh", "Guntur", "AP-GNT", "Guntur", "tier2", 16.3067, 80.4365, "522",
        (
            ("Brodipet", "medium"), ("Arundelpet", "medium"), ("Lakshmipuram", "medium"),
            ("Pattabhipuram", "low"), ("Koretipadu", "low"),
        ),
    ),
    CitySpec(
        "AP", "Andhra Pradesh", "Tirupati", "AP-TPT", "Tirupati", "tier2", 13.6288, 79.4192, "517",
        (
            ("Korlagunta", "medium"), ("KT Road", "medium"), ("Air Bypass Road", "low"),
            ("Tiruchanur", "low"),
        ),
    ),
    # 4. Tamil Nadu
    CitySpec(
        "TN", "Tamil Nadu", "Chennai", "TN-CHE", "Chennai", "metro", 13.0827, 80.2707, "600",
        (
            ("T. Nagar", "high"), ("Adyar", "high"), ("Velachery", "high"),
            ("Anna Nagar", "high"), ("Mylapore", "high"), ("Nungambakkam", "high"),
            ("Porur", "medium"), ("Tambaram", "medium"), ("OMR Thoraipakkam", "medium"),
            ("Besant Nagar", "medium"),
        ),
    ),
    CitySpec(
        "TN", "Tamil Nadu", "Coimbatore", "TN-CBE", "Coimbatore", "tier1", 11.0168, 76.9558, "641",
        (
            ("RS Puram", "high"), ("Gandhipuram", "high"), ("Peelamedu", "medium"),
            ("Saibaba Colony", "medium"), ("Race Course", "medium"), ("Singanallur", "low"),
        ),
    ),
    CitySpec(
        "TN", "Tamil Nadu", "Madurai", "TN-MDU", "Madurai", "tier1", 9.9252, 78.1198, "625",
        (
            ("Anna Nagar Madurai", "medium"), ("KK Nagar Madurai", "medium"), ("Tallakulam", "medium"),
            ("Simmakkal", "low"), ("Thirunagar", "low"),
        ),
    ),
    # 5. Maharashtra
    CitySpec(
        "MH", "Maharashtra", "Mumbai Suburban", "MH-MUM", "Mumbai", "metro", 19.0760, 72.8777, "400",
        (
            ("Bandra West", "high"), ("Andheri West", "high"), ("Powai", "high"),
            ("Dadar", "high"), ("Lower Parel", "high"), ("Juhu", "high"),
            ("Malad West", "medium"), ("Chembur", "medium"), ("Borivali West", "medium"),
            ("Goregaon East", "medium"), ("Ghatkopar", "medium"), ("Mulund West", "low"),
        ),
    ),
    CitySpec(
        "MH", "Maharashtra", "Pune", "MH-PUN", "Pune", "metro", 18.5204, 73.8567, "411",
        (
            ("Kothrud", "high"), ("Koregaon Park", "high"), ("Baner", "high"),
            ("Viman Nagar", "high"), ("Aundh", "medium"), ("Wakad", "medium"),
            ("Hadapsar", "medium"), ("Shivajinagar", "high"),
        ),
    ),
    CitySpec(
        "MH", "Maharashtra", "Pune", "MH-PUN", "Pimpri-Chinchwad", "tier1", 18.6298, 73.7997, "411",
        (
            ("Akurdi", "medium"), ("Nigdi", "medium"), ("Pimple Saudagar", "high"),
            ("Chinchwad", "medium"), ("Bhosari", "low"),
        ),
    ),
    CitySpec(
        "MH", "Maharashtra", "Nagpur", "MH-NGP", "Nagpur", "tier1", 21.1458, 79.0882, "440",
        (
            ("Dharampeth", "high"), ("Sitabuldi", "high"), ("Ramdaspeth", "medium"),
            ("Pratap Nagar", "medium"), ("Manish Nagar", "low"),
        ),
    ),
    # 6. Kerala
    CitySpec(
        "KL", "Kerala", "Ernakulam", "KL-EKM", "Kochi", "tier1", 9.9312, 76.2673, "682",
        (
            ("Edappally", "high"), ("Kakkanad", "high"), ("MG Road Kochi", "high"),
            ("Panampilly Nagar", "medium"), ("Kaloor", "medium"), ("Fort Kochi", "low"),
            ("Vyttila", "medium"),
        ),
    ),
    CitySpec(
        "KL", "Kerala", "Ernakulam", "KL-EKM", "Aluva", "tier2", 10.1004, 76.3570, "683",
        (
            ("Aluva Town", "medium"), ("Periyar Nagar", "low"), ("Companypady", "low"),
            ("Desom", "low"),
        ),
    ),
    CitySpec(
        "KL", "Kerala", "Thiruvananthapuram", "KL-TVM", "Thiruvananthapuram", "tier1", 8.5241, 76.9366, "695",
        (
            ("Kowdiar", "high"), ("Pattom", "medium"), ("Kazhakootam", "medium"),
            ("Vazhuthacaud", "medium"), ("Peroorkada", "low"),
        ),
    ),
    # 7. Punjab
    CitySpec(
        "PB", "Punjab", "Ludhiana", "PB-LDH", "Ludhiana", "tier1", 30.9010, 75.8573, "141",
        (
            ("Sarabha Nagar", "high"), ("Model Town Ludhiana", "high"), ("Civil Lines Ludhiana", "medium"),
            ("BRS Nagar", "medium"), ("Dugri", "low"), ("Pakhowal Road", "low"),
        ),
    ),
    CitySpec(
        "PB", "Punjab", "Amritsar", "PB-ASR", "Amritsar", "tier1", 31.6340, 74.8723, "143",
        (
            ("Ranjit Avenue", "high"), ("Lawrence Road", "medium"), ("Majitha Road", "medium"),
            ("Chheharta", "low"), ("GT Road Amritsar", "low"),
        ),
    ),
    CitySpec(
        "PB", "Punjab", "Jalandhar", "PB-JUC", "Jalandhar", "tier1", 31.3260, 75.5762, "144",
        (
            ("Model Town Jalandhar", "high"), ("Urban Estate Phase 1", "high"), ("Adarsh Nagar", "medium"),
            ("Nakodar Road", "medium"), ("Jalandhar Cantt", "medium"), ("GT Road Jalandhar", "low"),
        ),
    ),
    CitySpec(
        "PB", "Punjab", "Kapurthala", "PB-PGW", "Phagwara", "tier2", 31.2240, 75.7708, "144",
        (
            ("Model Town Phagwara", "high"), ("Hargobind Nagar", "high"), ("Law Gate", "high"),
            ("Chaheru", "medium"), ("Banga Road", "medium"), ("GT Road Phagwara", "low"),
        ),
    ),
    # 8. Delhi
    CitySpec(
        "DL", "Delhi", "New Delhi", "DL-ND", "New Delhi", "metro", 28.6139, 77.2090, "110",
        (
            ("Connaught Place", "high"), ("Lajpat Nagar", "high"), ("Saket", "high"),
            ("Hauz Khas", "high"), ("Dwarka Sector 10", "high"), ("Rohini Sector 7", "high"),
            ("Janakpuri", "medium"), ("Vasant Kunj", "medium"), ("Karol Bagh", "high"),
            ("Mayur Vihar", "medium"), ("Pitampura", "medium"), ("Greater Kailash", "high"),
        ),
    ),
)


def _locality_coords(city_lat: float, city_lon: float, idx: int, total: int) -> tuple[float, float]:
    """Place localities on deterministic concentric rings (~1.5 to 7.5 km from city centroid)."""
    angle = (2.0 * math.pi * idx) / max(total, 1)
    ring_km = 1.5 + (idx % 3) * 2.2
    dlat = (ring_km / 111.0) * math.sin(angle)
    dlon = (ring_km / (111.0 * max(math.cos(math.radians(city_lat)), 0.2))) * math.cos(angle)
    return round(city_lat + dlat, 6), round(city_lon + dlon, 6)


async def generate_geography(session: AsyncSession, cfg: ScaleConfig) -> dict:
    selected_states: list[str] = []
    for spec in INDIA_GEO_CATALOG:
        if spec.state_code not in selected_states:
            if len(selected_states) >= cfg.max_states:
                continue
            selected_states.append(spec.state_code)

    state_rows, dist_rows, city_rows, loc_rows = [], [], [], []
    seen_states, seen_dists = set(), set()

    for spec in INDIA_GEO_CATALOG:
        if spec.state_code not in selected_states:
            continue
        state_id = det_uuid("state", spec.state_code)
        if spec.state_code not in seen_states:
            seen_states.add(spec.state_code)
            state_rows.append({"id": state_id, "code": spec.state_code, "name": spec.state_name, "is_synthetic": True})

        dist_id = det_uuid("district", spec.state_code, spec.district_name)
        if (spec.state_code, spec.district_name) not in seen_dists:
            seen_dists.add((spec.state_code, spec.district_name))
            dist_rows.append({
                "id": dist_id,
                "state_id": state_id,
                "name": spec.district_name,
                "code": spec.district_code,
                "is_synthetic": True,
            })

        city_id = det_uuid("city", spec.state_code, spec.district_name, spec.city_name)
        city_rows.append({
            "id": city_id,
            "district_id": dist_id,
            "state_id": state_id,
            "name": spec.city_name,
            "city_tier": spec.city_tier,
            "centroid_lat": spec.lat,
            "centroid_lon": spec.lon,
            "is_synthetic": True,
        })

        for idx, (loc_name, density) in enumerate(spec.localities):
            if len(loc_rows) >= cfg.max_localities:
                break
            clat, clon = _locality_coords(spec.lat, spec.lon, idx, len(spec.localities))
            pincode = f"{spec.pincode_prefix}{100 + (idx * 7) % 899:03d}"
            loc_rows.append({
                "id": det_uuid("locality", spec.city_name, loc_name),
                "city_id": city_id,
                "district_id": dist_id,
                "name": loc_name,
                "pincode": pincode,
                "urban_density": density,
                "centroid_lat": clat,
                "centroid_lon": clon,
                "centroid": f"SRID=4326;POINT({clon} {clat})",
                "is_synthetic": True,
            })
        if len(loc_rows) >= cfg.max_localities:
            break

    for table, rows in (
        (IndiaState, state_rows),
        (IndiaDistrict, dist_rows),
        (IndiaCity, city_rows),
        (IndiaLocality, loc_rows),
    ):
        if rows:
            await session.execute(pg_insert(table).values(rows).on_conflict_do_nothing())
    await session.commit()

    return {
        "states": len(state_rows),
        "districts": len(dist_rows),
        "cities": len(city_rows),
        "localities": len(loc_rows),
    }


async def _main() -> None:
    parser = argparse.ArgumentParser(description="Generate STOCKALI Indian Geographic Hierarchy")
    parser.add_argument("--scale", default=None, help="small | medium | large")
    args = parser.parse_args()
    cfg = get_scale_config(args.scale)
    async with AsyncSessionLocal() as session:
        summary = await generate_geography(session, cfg)
    print(json.dumps({"stage": "india_geography", "scale": cfg.scale, **summary}))


if __name__ == "__main__":
    asyncio.run(_main())
