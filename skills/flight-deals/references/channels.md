# Flight search and verification

## Anonymous searches

Use the fresh `links` in the JSON from flights.py. Run `--links-only` if the connector is unavailable. Verify every search screen because sites can silently switch airport, party, cabin, currency or dates. Look at the exact day instead of a lower calendar fare. The Google query can broaden airport selection. Check every segment.

The script uses only Kiwi's public read-only search-flight operation. It asks for economy without self-transfer, overnight layovers or airport changes. If there are no matches it tries a broader search once, retaining the requested airport pair, departure dates and economy. If the restricted search is empty, report no comparable Kiwi result and prioritize the airline, browser and apps. Treat broader offers as leads with unverified connections. Check repeated flight numbers for through-stops. Do not infer protection or self-transfer from the number of segments alone. Check warnings for a later arrival date or no overnight stay. Inspect local times even on a same-day arrival. The returned baggage counts may be totals for the whole party. Do not use an unconfirmed quantity as a per-person allowance. Review the results without exposing tracking links.

```sh
python3 - <<'PY'
import json
r=json.load(open("fares.json"))
print(r["links"])
k=r.get("kiwi",{})
print(k.get("attempts"),k.get("mode"))
for o in k.get("offers",[]):
    legs=[o[s] for s in ("outbound","inbound") if o.get(s)]
    print(o.get("priceFormatted"),o.get("baggage"),o.get("warnings",[]),[(l["route"],l["departureTime"],l["arrivalTime"],[s.get("flightNumber") for s in l["segments"]]) for l in legs])
PY
```

## Web and airline

Use the host's supported browser with a fresh private tab per site. On Google Flights check both Best and Cheapest, select the outward leg and then the return by local times and airline. If return selection fails, use Reload once. Inspect the completed booking options for the airline and the selected fare brand. The price marked “from” can refer to a different itinerary. Follow a clearly navigational airline link to the public itinerary or empty passenger form. Confirm numbers and operating carriers there and expand price and tax information. Stop immediately at the passenger gate. Skip any action that could purchase or reserve. Use the airline's own search form if handoff fails.

On KAYAK expand the exact flight pair. Check the seller, Basic versus standard fare, checked bags and whether separate tickets are involved. A rounded result is a lead. Compare against the public airline price for the same fare. Compare the next fare tier if a checked bag, changes or assigned seats could change the recommendation.

If your browser can emulate a phone, compare the finalist on phone-sized web against desktop, keeping market, currency and dates fixed, and check the user agent and touch support before calling it a mobile test. Local extras may add a fuller two-round comparison. A signed-out default versus private comparison is an additional browser-state check. Skip personal logins, never change country of residence, and do not claim ineligible fares.
