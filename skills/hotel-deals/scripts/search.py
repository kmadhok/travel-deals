"""Anonymous public price lookups. Writes one JSON document to stdout."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from decimal import Decimal
import json
import re
import subprocess
import time
from urllib.parse import urlsplit, urlencode, quote

TRI = "https://mcp.trivago.com/mcp"
LOCK = "https://locktrip.com/mcp/rpc"
ENDPOINT = {"trivago-accommodation-search": TRI, "trivago-accommodation-radius-search": TRI,
            "search_location": LOCK, "hotel_search": LOCK, "get_search_results": LOCK,
            "get_hotel_rooms": LOCK, "check_cancellation_policy": LOCK}


def call(name, **args):
    payload = dict(jsonrpc="2.0", id=1, method="tools/call", params=dict(name=name, arguments=args))
    cmd = ["curl", "-q", "-fsS", "--connect-timeout", "10", "--max-time", "23" if ENDPOINT[name] == LOCK else "45",
           "-H", "Content-Type: application/json", "-H", "Accept: application/json, text/event-stream",
           "--data-binary", "@-", ENDPOINT[name]]
    try:
        raw = subprocess.check_output(cmd, input=json.dumps(payload).encode()).decode()
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"{name} failed (curl {exc.returncode})") from exc
    for chunk in raw.splitlines() if raw.lstrip().startswith(("event:", "data:", ":")) else [raw]:
        if not chunk.startswith("data:") and not chunk.lstrip().startswith("{"):
            continue
        obj = json.loads(chunk.removeprefix("data:").strip())
        if obj.get("id") != 1:
            continue
        result = obj.get("result", {})
        if result.get("isError") or not result.get("content"):
            raise ValueError("MCP error or no result for " + name)
        txt = next(c["text"] for c in result["content"] if c.get("type") == "text")
        return json.JSONDecoder().raw_decode(txt[txt.index("{"):])[0]
    raise ValueError("No matching MCP response")


def take(obj, keys):
    return {k: obj[k] for k in keys.split() if k in obj}


def links(h, start, end, location):
    name, code = h["accommodation_name"], h["accommodation_id"]
    if not re.fullmatch(r"100-\d+", code):
        raise ValueError("Unexpected property ID")
    path = urlsplit(h["deals"][0]["deal_url"]).path
    if not path.startswith("/en-US/lm/"):
        path = "/en-US/lm/" + quote(name, safe="")
    search = f"{code};dr-{start.replace('-', '')}-{end.replace('-', '')};drs-40;rc-1-2"
    out = {"trivago": "https://www.trivago.com" + path + "?" +
           urlencode(dict(currencyCode="USD", search=search))}
    dest = name + ", " + location
    out["booking"] = "https://www.booking.com/searchresults.html?" + urlencode(dict(
        ss=dest, checkin=start, checkout=end, group_adults=2, no_rooms=1,
        group_children=0, selected_currency="USD"), quote_via=quote)
    for key, host in [("expedia", "expedia.com"), ("hotels", "hotels.com")]:
        out[key] = "https://www." + host + "/Hotel-Search?" + urlencode(dict(
            destination=dest, startDate=start, endDate=end, adults=2, rooms=1,
            sort="RECOMMENDED"), quote_via=quote)
    return out


def trivago(a):
    params = dict(arrival=a.start, departure=a.end, adults=2, rooms=1,
                  country=a.market, currency="USD", language="EN_US")
    if a.center:
        result = call("trivago-accommodation-radius-search",
                      latitude=a.center[0], longitude=a.center[1], **params)
    else:
        result = call("trivago-accommodation-search", query=a.location, **params)
    hotels = json.loads(result["output"])
    rows = []
    for h in hotels:
        if (h.get("arrival"), h.get("departure")) != (a.start, a.end) or not h.get("deals"):
            continue
        row = take(h, "accommodation_id accommodation_name country_city latitude longitude distance hotel_rating review_rating")
        row["offers"] = [dict(**take(d, "advertiser price_per_stay price_per_night currency"),
                              terms=[p.get("id") for p in d.get("price_attributes", [])])
                         for d in h["deals"]]
        row["links"] = links(h, a.start, a.end, a.location)
        rows.append(row)
    if not rows:
        raise ValueError("No dated listings. Try --center LAT LON or the app.")
    return rows


def locktrip(a):
    places = call("search_location", query=a.location)["locations"]
    result = {"locations": [take(p, "id fullName type") for p in places[:8]],
              "nationality_scenario": "US (hypothetical)", "tax_basis": "unverified"}
    if not places or (not a.region and not a.hotel):
        return result
    if not a.region and places[0].get("type") != "CITY":
        result["note"] = "Choose --region after checking the destination."
        return result
    region = a.region or places[0]["id"]
    if region not in [p["id"] for p in places]:
        raise ValueError("Check --region against search_location for this destination")
    result["region"] = region
    params = dict(regionId=region, startDate=a.start, endDate=a.end, rooms=[dict(adults=2)],
                  currency="USD", nationality="US")
    key = call("hotel_search", **params)["searchKey"]
    query = {"filters": {"hotelName": a.hotel}} if a.hotel else {}
    for delay in (5, 4):
        time.sleep(delay)
        page = call("get_search_results", searchKey=key, size=35, currency="USD", **query)
        if page.get("hotels"):
            break
    result["status"] = page.get("searchStatus")
    result["hotels"] = [take(h, "hotelId name address latitude longitude minPrice currency isRefundable refundableUntil")
                        for h in page.get("hotels", [])]
    if not a.hotel:
        return result
    selected = [h for h in result["hotels"] if (str(h["hotelId"]) == a.hotel_id if a.hotel_id
                else h["name"].casefold().strip() == a.hotel.casefold().strip())]
    if len(selected) != 1:
        result["note"] = "Verify address and choose --hotel-id from these matches, or refine --hotel."
        return result
    hid = selected[0]["hotelId"]
    try:
        data = call("get_hotel_rooms", searchKey=key, hotelId=hid, **params)
    except (ValueError, RuntimeError, KeyError) as exc:
        result["note"] = f"Room details unavailable. {exc}"
        return result
    if (str(data["hotelId"]), data["checkIn"], data["checkOut"]) != (str(hid), a.start, a.end):
        raise ValueError("Room response mismatch")
    result["property"] = selected[0]
    packages = [r for r in sorted(data["packages"], key=lambda r: Decimal(str(r["price"])))
                if int(r.get("maxOccupancy") or 2) >= 2]
    result["rooms"] = [take(r, "roomName mealType maxOccupancy price currency pricePerNight totalNights isRefundable refundableUntil cancellationPolicy fees taxes additionalFees")
                       for r in packages]
    # The policy endpoint accepts bare package IDs, never the hotel suffix.
    candidates = {}
    names = set()
    for index, r in enumerate(packages):
        name = r.get("roomName")
        key_id = str(r.get("quoteId") or r.get("packageId") or "").split("_")[0]
        if r.get("isRefundable") and key_id and name not in names:
            candidates[key_id] = index
            names.add(name)
        if len(candidates) == 4:
            break
    if candidates:
        try:
            policies = call("check_cancellation_policy", searchKey=key, hotelId=hid,
                            packageIds=list(candidates))["policies"]
            for policy in policies:
                ref = str(policy.get("packageId", "")).split("_")[0]
                if ref in candidates:
                    result["rooms"][candidates[ref]]["policy"] = take(
                        policy, "isRefundable freeCancellationUntil fees")
        except (KeyError, RuntimeError, ValueError, TypeError) as exc:
            result["note"] = f"Detailed cancellation terms unavailable. {exc}"
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("location")
    p.add_argument("start", type=date.fromisoformat)
    p.add_argument("end", nargs="?", type=date.fromisoformat)
    p.add_argument("--center", nargs=2, type=float, metavar=("LAT", "LON"))
    p.add_argument("--market", choices=["US", "CA", "GB"], default="US")
    p.add_argument("--region", help="LockTrip location ID from a prior lookup")
    p.add_argument("--hotel", help="Also search LockTrip by hotel name")
    p.add_argument("--hotel-id", help="Disambiguate --hotel")
    p.add_argument("--only", choices=["trivago", "locktrip"])
    a = p.parse_args()
    a.end = a.end or a.start + timedelta(days=1)
    if a.end <= a.start or not a.location.strip() or (a.hotel_id and not a.hotel):
        p.error("Supply a place, checkout after arrival, and --hotel with --hotel-id")
    if a.center and not (abs(a.center[0]) <= 90 and abs(a.center[1]) <= 180):
        p.error("Invalid coordinates")
    a.start, a.end = a.start.isoformat(), a.end.isoformat()
    out = dict(place=a.location, checkin=a.start, checkout=a.end, adults=2, rooms=1,
               currency="USD", trivago_market=a.market, started=datetime.now().astimezone().isoformat())
    with ThreadPoolExecutor(2) as pool:
        tasks = {f.__name__: pool.submit(f, a) for f in (trivago, locktrip)
                 if a.only in (None, f.__name__)}
        for k, task in tasks.items():
            try:
                out[k] = task.result()
            except Exception as ex:
                out[k] = {"error": type(ex).__name__ + " " + str(ex)[:150]}
    out["finished"] = datetime.now().astimezone().isoformat()
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if all("error" in out[k] for k in tasks):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
