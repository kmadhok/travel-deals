"""Generate public fare searches and query Kiwi's read-only flight search."""
import argparse
from datetime import date, datetime
import json
import re
import subprocess
from urllib.parse import quote, urlencode


def links(origin, destination, depart, back, adults):
    rt = back is not None
    start = depart.isoformat()
    end = back.isoformat() if rt else None
    query = f"Flights from {origin} to {destination} on {start}"
    query += f" returning {end}" if rt else " one way"
    query += f" for {adults} adults" if adults > 1 else ""
    path = f"{origin}-{destination}/{start}" + (f"/{end}" if rt else "")
    def leg(a, b, day):
        return f"from:{a},to:{b},departure:{day:%m/%d/%Y}TANYT"
    exp = dict(trip="roundtrip" if rt else "oneway", leg1=leg(origin,destination,depart))
    if rt:
        exp["leg2"] = leg(destination,origin,back)
    exp.update(passengers=f"adults:{adults}",options="cabinclass:economy",mode="search")
    a, b = origin+".AIRPORT", destination+".AIRPORT"
    bk = dict(type="ROUNDTRIP" if rt else "ONEWAY",adults=adults,cabinClass="ECONOMY")
    bk.update({"from":a,"to":b,"depart":start})
    if rt:
        bk["return"] = end
    bk["currency"] = "USD"
    return {
        "google": "https://www.google.com/travel/flights?q="+quote(query)+"&curr=USD&hl=en&gl=US",
        "kayak": "https://www.kayak.com/flights/"+path+(f"/{adults}adults" if adults>1 else "")+"?sort=bestflight_a",
        "expedia": "https://www.expedia.com/Flights-Search?"+urlencode(exp),
        "booking": f"https://flights.booking.com/flights/{a}-{b}/?"+urlencode(bk)
    }


def kiwi(args):
    query = {"jsonrpc":"2.0","id":1,"method":"tools/call",
             "params":{"name":"search-flight","arguments":args}}
    response = subprocess.check_output(
        ["curl","-q","-fsS","--max-time","30","--connect-timeout","8",
         "-H","Content-Type: application/json","-H","Accept: application/json, text/event-stream",
         "--data-binary","@-","https://mcp.kiwi.com/"],input=json.dumps(query).encode()).decode().strip()
    messages = [line[5:].strip() for line in response.splitlines() if line.startswith("data:")]
    for msg in messages or [response]:
        if msg=="[DONE]":
            continue
        obj=json.loads(msg)
        if obj.get("id")!=1:
            continue
        result=obj.get("result",{})
        if result.get("isError") or "error" in obj:
            raise ValueError("Kiwi search error")
        data=json.loads(next(c["text"] for c in result["content"] if c.get("type")=="text"))
        if data.get("error") or data.get("currency")!="USD":
            raise ValueError("Missing fares or unexpected currency")
        people=data.get("passengers") or {}
        if people.get("adults") != args["adults"] or people.get("children") or people.get("infants"):
            raise ValueError("Check traveler count")
        return data["itineraries"]
    raise ValueError("No response for this search")


def matches(leg, a, b, day):
    return (isinstance(leg,dict) and leg.get("from")==a and leg.get("to")==b and
            all(seg.get("cabinClass") in (None,"Economy") for seg in leg.get("segments",[])) and
            leg.get("departureTime","")[:10]==day.isoformat() and
            leg.get("cabinClass","").lower()=="economy")


def search(origin,dest,depart,back,adults):
    base=dict(flyFrom=origin,flyTo=dest,departureDate=depart.strftime("%d/%m/%Y"),
              currency="USD",adults=adults)
    if back:
        base["returnDate"]=back.strftime("%d/%m/%Y")
    strict=dict(base,cabinClass="M",sort="price",allow_self_transfer=False,
                allow_diff_airport_connection=False,allow_overnight_stopovers=False)
    report={"attempts":[],"offers":[]}
    for kind, params in (("restricted",strict),("broader leads only",base)):
        attempt={"mode":kind}
        report["attempts"].append(attempt)
        try:
            rows=kiwi(params)
            attempt["returned"]=len(rows)
            for row in rows:
                if not matches(row["outbound"],origin,dest,depart):
                    continue
                if back and not matches(row.get("inbound") or {},dest,origin,back):
                    continue
                if not back and row.get("inbound"):
                    continue
                # Omit tracking and booking URLs. Only a seller can confirm the fare.
                offer={k:row[k] for k in
                    ("price","priceFormatted","baggage","outbound","inbound","totalDurationSeconds") if k in row}
                flags=[]
                arrival=row["outbound"]["arrivalTime"][:10]
                if arrival>depart.isoformat():
                    flags.append("Arrives after outbound date")
                if back and arrival>=back.isoformat():
                    flags.append("No overnight stay at destination")
                if kind!="restricted":
                    flags.append("Verify transfers, separate tickets and overnight stops")
                if flags:
                    offer["warnings"]=flags
                report["offers"].append(offer)
            if report["offers"]:
                report["mode"]=kind
                break
        except (ValueError,KeyError,TypeError,AttributeError,StopIteration,subprocess.SubprocessError,OSError) as exc:
            attempt["error"]=type(exc).__name__
            break
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin",type=str.upper)
    parser.add_argument("destination",type=str.upper)
    parser.add_argument("departure",type=date.fromisoformat)
    parser.add_argument("inbound",nargs="?",type=date.fromisoformat)
    parser.add_argument("--adults",type=int,choices=range(1,10),default=1)
    parser.add_argument("--links-only",action="store_true")
    a=parser.parse_args()
    if a.origin==a.destination or any(not re.fullmatch("[A-Z]{3}",code) for code in (a.origin,a.destination)):
        parser.error("Use two distinct three-letter airport codes")
    if a.inbound and a.inbound<a.departure:
        parser.error("Return date precedes departure")
    args=(a.origin,a.destination,a.departure,a.inbound,a.adults)
    data=dict(origin=a.origin,destination=a.destination,departure=str(a.departure),
              inbound=str(a.inbound) if a.inbound else None,adults=a.adults,
              currency="USD",cabin="economy",started=datetime.now().astimezone().isoformat(),
              links=links(*args))
    if not a.links_only:
        data["kiwi"]=search(*args)
    data["finished"]=datetime.now().astimezone().isoformat()
    print(json.dumps(data,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
