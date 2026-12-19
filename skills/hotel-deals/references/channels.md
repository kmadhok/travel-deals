# Comparison channels

## Public connectors

Run the bundled Python script. It uses curl without saved cookies or account credentials. It calls only read operations at [trivago](https://mcp.trivago.com/docs) and [LockTrip](https://locktrip.com/agents). Never use a booking or payment operation. Use a fresh file per request. For a quick scan in the run directory use

```sh
python3 - <<'PY'
import json
j = json.load(open("offers.json"))
print(j["locktrip"].get("locations", j["locktrip"]))
for h in j["trivago"] if isinstance(j["trivago"], list) else []:
    print(h["accommodation_id"], h["accommodation_name"], h["country_city"],
          [(x["advertiser"], x["price_per_stay"], x["terms"]) for x in h["offers"]])
PY
```

After verifying the LockTrip region ID, get the competing room quotes for each finalist. Prefer the short city name for LockTrip if the qualified one times out. Recheck the city ID with the same query. Substitute the actual hotel name and a fresh output filename.

```sh
python3 -B "$S/scripts/search.py" "$place" "$arrival" "$departure" --only locktrip --region "$region" --hotel "$hotel" > rooms.json
```

If the broad city search times out or returns irrelevant properties, use a property-specific lookup. Run the first command, choose the matching location with the correct city, then use its complete ID (including any underscore and suffix) as `property_region` in the second. Property-specific results may also be labeled CITY.

```sh
python3 -B "$S/scripts/search.py" "$hotel" "$arrival" "$departure" --only locktrip > property.json
python3 -B "$S/scripts/search.py" "$hotel" "$arrival" "$departure" --only locktrip --region "$property_region" --hotel "$hotel" > exact-rooms.json
```

Inspect the returned address. If the name is ambiguous, use `--hotel-id ID` from the verified matches with the same hotel query. If the filter misses, shorten the hotel name or run with just the region and then refine. Check refundable and nonrefundable packages separately. The helper requests detailed cancellation policies for up to four distinct refundable room names, starting with the cheapest. Read each matched policy, including penalty currency. Convert a UTC deadline to the hotel’s local zone and keep the original timestamp. Missing policies stay unverified. The required US nationality is a hypothetical search scenario only. Do not infer the guest's nationality or use it to claim eligibility. Flag ambiguous taxes, mixed currencies, occupancy, room descriptions, inventory still loading and missing terms. Use seller checkout for verification. If the endpoint fails, keep the error and continue via other sources.

## Browser and profile controls

Use the host's supported browser for this requested comparison. Open fresh incognito tabs with the generated links, selecting the right property by street address. Check the hotel's own site, Booking.com, trivago, Expedia and Hotels.com. Re-enter dates and party if a link drops them. Include the hotel's mandatory fee and any direct flexible rate. Ignore member-only rates for the signed-out comparison. Check the room list and the total before submission. Stop at challenges.

Compare the same finalist and dates in signed-out default and private browser sessions if available. Skip signed-in profiles. Test iPhone and Android web profiles if supported, keeping locale, currency and route fixed. A viewport preset alone checks layout. Verify mobile user agent, touch and layout before describing mobile emulation. Record which engine actually ran. Follow host browser fallback rules. Never call a phone-sized window a native app. Match visible room rate IDs and terms where available, since display order can change.

## Geography and privacy

For each run compare the US baseline with a second market via `--only trivago --market CA` or `GB` in USD, holding dates and center fixed. Check tax display rules before comparing. Market selection does not change IP. A real second network location (a different IP region) needs a route the user has explicitly authorized for this search, such as one described in local extras. Without one, skip that leg, report the gap and finish the search. Never turn on a system VPN or change network settings.

Report what each route exposes when relevant. Connectors see request fields and egress address, browsers may add cookies, fingerprint and referral data, and apps may retain device or installation identifiers. Incognito does not guarantee anonymity. Never clear user data. A difference alone cannot identify the cause.
