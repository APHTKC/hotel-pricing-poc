# OTA integration status

The dashboard stores OTA and official-site observations in the same rate schema,
while preserving `source_platform`, `source_method`, and `source_property_id`.
This makes source-to-source comparisons possible without mixing unlike prices.

## First provider: Booking.com Demand API

The first production-ready client uses Booking.com's official Demand API. It
requests one room for two adults in TWD and keeps the returned room product,
meal plan, cancellation policy, base price, and total price. The API credentials
are read only from environment variables and must never be committed.

Room sizes from the partner room-details response are accepted only when the
measurement unit is explicit. `SQM` is stored directly, while `SQFT` is converted
to square metres. Missing or unfamiliar units remain `null`, which keeps the
Canonical Comparison Key fail-closed instead of assigning an incorrect size band.

Required GitHub Actions secrets:

- `BOOKING_COM_API_KEY`
- `BOOKING_COM_AFFILIATE_ID`

Hotel mappings belong in `config/ota-properties.yaml` as internal Booking.com
accommodation IDs. Until both credentials and at least one mapping exist, the
OTA step exits successfully without making a network request. This prevents the
normal official-hotel collection from failing or consuming OTA quota.

Booking.com partner access is required before live use. After access is
approved, map one pilot hotel first, validate all six lead dates, and only then
add additional hotels in small batches.

### Price basis and the next parity pilot

Demand API availability distinguishes the display price (`price.book`) from
the payable price (`price.total`). Mandatory charges in `extra_charges.excluded`
are outside the display price. Calculated mandatory charges are included in
`price.total`. When an excluded charge has mode `incalculable`, the API can
still return a numerical `price.total`. This product is skipped because the
full payable price is incomplete.
For a public snapshot, an add-on tax label is evidence about the adjacent rate
card and amount. Keep the historical quote's tax basis unknown unless retained
evidence identifies that same product and explains which amount was captured.
Do not apply a property-wide or market-wide percentage. See the
[Booking.com charge calculation guide](https://developers.booking.com/demand/docs/accommodations/charge-calculation).

The scheduled Booking.com step already follows official collection, but builds
its dates from configured lead days. A parity pilot can instead select one
approved property and stay from the successful official batch, using a
complete comparison key and a still-valid query timestamp. Use the as-sold
stay dates and occupancy for the OTA search and evaluate the returned products
with the existing exact comparison key and 24-hour window. Keep provider
credentials, property mappings and cooldown checks as prerequisites.

A 2026-12-04 offline check used the latest official query timestamp
(`2026-12-04T11:21:22.975951Z`) as its reference. Of 590 future-stay official
quotes with a complete key across 11 hotels, 410 quotes at five hotels were
less than 24 hours old. Okura Prestige Taipei had 106 eligible quotes. Its
2026-12-11 to 2026-12-12 Executive King offer for one room and two adults was
TWD 16,215 including tax, room-only, with a conditional cancellation deadline
of 2026-12-08. This is an example of the input for a one-property pilot. Select
a fresh stay from the successful official run when the partner property
mapping is available.

### Find a property ID without scanning the full catalog

After the two credentials are present, resolve exactly one hotel at a time:

```powershell
.venv\Scripts\python.exe scripts\discover_booking_property.py capella_taipei
```

The command uses Booking.com's official `/common/autocomplete` endpoint with a
hotel-only filter. It prints ranked candidates and a mapping hint, but does not
modify configuration automatically. Review the name and city before copying the
chosen ID into `config/ota-properties.yaml`. This keeps API usage predictable
and avoids accidental bulk requests.

The scheduled collector also limits waste automatically: two consecutive empty
or failed responses stop the remaining dates for that hotel; HTTP 400/404/422
stops that property's remaining dates; and HTTP 401/403/429 stops the whole
provider run so invalid credentials or throttling are not retried across every
hotel.

## Deferred providers

- Agoda: official Online Affiliate/MSE credentials and certification required.
- Expedia/Hotels.com: Expedia Rapid partner access required.
- Rakuten Travel: retained for a future Japan market dataset; the current
  official Travel API is not a suitable primary source for Taiwan hotels.

## Visible-browser public snapshots

When partner credentials are not yet available, an operator may use a normal,
visible browser to capture a low-frequency public OTA offer. This is not a
CAPTCHA bypass and must stop at any login, verification, paywall, or access
barrier. Captures are stored separately in
`data/ota_browser_snapshots.jsonl`. A complete room offer must identify the
hotel, stay dates, occupancy, room, size band, meal plan, cancellation policy,
and displayed total. If the OTA page does not explicitly state whether that
total includes taxes, the observation may still appear in source-filtered
details with `tax_inclusion: unknown`, but it cannot form a Canonical
Comparison Key or enter strict parity results.

The latest public dashboard keeps the newest official batch and the newest OTA
batch for each platform and hotel. Official rates alone feed the market ADR and
heatmap; OTA snapshots may appear in source-filtered details and strict
rate-parity results. This prevents a small asynchronous OTA capture from
replacing or distorting the daily official market batch, while allowing
low-frequency OTA checks for different hotels to accumulate independently.
Strict parity results are calculated from the deduplicated history so they do
not disappear when the daily official lead dates roll forward. For each exact
Canonical Comparison Key, the newest OTA batch is paired only with the closest
official observation collected within 24 hours; older official observations
are rejected rather than mixed into a misleading median.

On 2026-12-04, one check of the existing [Hotels.com Mitsui Garden Taipei
Zhongxiao offer](https://tw.hotels.com/ho1678565888/he-yuan-san-jing-hua-yuan-fan-dian-tai-bei-zhong-xiao-tai-bei-tai-wan/?chkin=2027-01-11&chkout=2027-01-12&rm1=a2&top_cur=TWD)
for 2027-01-11 to 2027-01-12 (one room, two adults) returned no accessible
response in the web retrieval tool. No HTTP status or product fields were
available to verify. The check stopped there. Retry only when the public
booking flow changes or a supported partner feed is available.

On 2026-12-04, one [Capella Taipei public Booking.com check](https://www.booking.com/hotel/tw/capella-taipei.zh-tw.html?checkin=2026-12-11&checkout=2026-12-12&group_adults=2&no_rooms=1&group_children=0&selected_currency=TWD)
for 2026-12-11 to 2026-12-12 (one room, two adults, TWD) returned a robot
verification prompt. The check stopped at that prompt. No dated room offer,
tax-inclusive total, breakfast or cancellation metadata was captured. Do not
retry the same flow until the access condition changes.

The first verified browser pilot was Capella Taipei for 2026-11-06 to
2026-11-07 (one room, two adults), observed on 2026-10-08. Booking.com publicly
showed two complete products without login: a 48 sqm breakfast-inclusive,
free-cancellation room at TWD 30,800 including taxes and fees, and a 60 sqm
product under the same terms at TWD 42,300 including taxes and fees. These
records remain non-comparable until an official-site observation has the exact
same Canonical Comparison Key.

The second verified capture was W Taipei for 2026-11-13 to 2026-11-14. The
public room table exposed a 43 sqm Wonderful King room, the exact occupancy,
free-cancellation deadline, breakfast variants, and separate pre-tax and final
prices. The stored room-only total is TWD 15,015 and the breakfast-inclusive
total is TWD 16,632. Both totals include the separately displayed taxes and
other charges; the individual tax/service split remains null because the page
did not identify that split.

The third verified capture was Palais de Chine Hotel for 2026-10-15 to
2026-10-16. Booking.com exposed a 30 sqm Superior Double room for two adults,
without breakfast, with a dated free-cancellation deadline and a TWD 8,160
tax-and-fee-inclusive total. This product shares the official observation's
Canonical Comparison Key. Deadline-based free cancellation is normalized as
`conditional` regardless of whether a source places the date before or after
the words "free cancellation". Its absolute or check-in-relative cutoff is
also normalized to an exact `cancellation_deadline`, so wording order cannot
block a valid comparison and two different refund deadlines cannot be treated
as the same product.

The fourth verified capture was Hotel Metropolitan Premier Taipei for
2026-10-15 to 2026-10-16. Booking.com exposed three room-only products for two
adults under the same dated free-cancellation and tax-inclusive terms: a 36 sqm
Standard Twin at TWD 6,696, a 43 sqm Superior King at TWD 7,254, and a 43 sqm
Superior Twin at TWD 7,254. These products share the official observations'
Canonical Comparison Key and therefore form a second strict rate-parity sample.

The fifth verified capture was The Okura Prestige Taipei for 2026-10-15 to
2026-10-16. Booking.com exposed a 44 sqm Deluxe Twin at TWD 10,349 under a
non-refundable room-only plan, TWD 10,350 under a full-cancellation-fee
room-only plan, and TWD 12,066 with breakfast under the same full-fee policy;
all totals include taxes and fees. The latest official batch exposed different
room-size bands and an unknown tax-inclusion field, so these snapshots are
published with complete Canonical Keys but correctly do not appear in strict
rate-parity results until an official observation has the exact same key.

The sixth verified capture was Mandarin Oriental, Taipei for 2026-10-19 to
2026-10-20. Booking.com publicly exposed seven two-adult products across 55 sqm
Deluxe King, Deluxe Twin, Executive Deluxe King and Club Deluxe Twin rooms, plus
a 70 sqm Mandarin Room. Displayed totals ranged from TWD 12,705 to TWD 22,176,
with explicit breakfast and dated free-cancellation terms. Because the page did
not explicitly label the displayed total as tax-inclusive or tax-exclusive,
these records use `tax_inclusion: unknown` and are deliberately excluded from
strict parity.

The seventh verified capture was Shangri-La Far Eastern, Taipei for 2026-10-19
to 2026-10-20. The normal public Booking.com room table exposed ten two-adult
products across 40 sqm Deluxe rooms, 60 sqm Premier and Horizon Club rooms, and
a 72 sqm Plaza Suite. Displayed totals ranged from TWD 11,781 to TWD 19,173,
with room-only and breakfast variants plus a dated free-cancellation deadline.
The page did not explicitly identify whether its displayed totals included or
excluded tax, so the snapshots remain visible source evidence with
`tax_inclusion: unknown` and cannot enter strict parity calculations.

The eighth verified capture was Grand HiLai Taipei for 2026-10-19 to
2026-10-20. Booking.com's normal public room table exposed room-only and
breakfast variants for 44 sqm Deluxe King and Deluxe Twin rooms at TWD 7,650
and TWD 8,925, plus a 59 sqm lounge-access Deluxe Suite with breakfast at
TWD 19,825. All five two-adult products displayed a dated free-cancellation
deadline and pay-at-property terms. The visible table did not explicitly state
whether totals included taxes, so the records use `tax_inclusion: unknown` and
remain outside strict parity calculations.

The ninth verified capture was Grand Mayfull Taipei for 2026-10-19 to
2026-10-20. Booking.com's public room table exposed twelve representative
two-adult products spanning 50, 60, 70, 95, and 105 sqm rooms and suites, with
room-only and breakfast variants. Displayed totals ranged from TWD 6,718 to
TWD 37,884 and included the visible promotional label plus a dated
free-cancellation deadline. Because the table did not explicitly state the tax
inclusion basis, these records use `tax_inclusion: unknown` and are excluded
from strict parity. A separate one-time check of Hotel Royal-Nikko Taipei for
the same stay explicitly returned no availability; that result is recorded in
`data/ota_browser_checks.jsonl` and was not retried in this batch.

The tenth verified capture was Grand Hyatt Taipei for 2026-10-19 to
2026-10-20. Booking.com's public room table exposed twenty-eight selected
two-adult products: room-only and breakfast-inclusive, free-cancellation
variants across fourteen rooms from 30 to 83 sqm, including city-view rooms,
Taipei 101-view rooms, lounge-access rooms, studios, and executive suites.
Displayed totals ranged from TWD 16,055 to TWD 29,915. Single-occupancy and
non-refundable variants were deliberately omitted from this capture so the
published set retains a consistent occupancy and cancellation class. Because
the visible table did not explicitly label its tax-inclusion basis, all records
use `tax_inclusion: unknown` and remain outside strict parity calculations.

The eleventh verified capture was Sheraton Grand Taipei Hotel for 2026-10-19
to 2026-10-20. Booking.com's public room table exposed six two-adult products:
room-only and breakfast-inclusive, free-cancellation variants for a 40 sqm
Premier Twin and 35 sqm Executive Deluxe King and Twin rooms. Displayed totals
ranged from TWD 10,280 to TWD 12,821, with a common dated cancellation deadline
and pay-at-property terms. The page did not explicitly label the displayed
total's tax-inclusion basis, so these records use `tax_inclusion: unknown` and
remain outside strict parity calculations.

The twelfth verified capture was Hotel Resonance Taipei for 2026-12-11 to
2026-12-12. Booking.com's public room table exposed a 30 sqm King room for two
adults under a dated free-cancellation and pay-at-property policy: TWD 10,395
without breakfast and TWD 10,857 with continental breakfast. The page did not
explicitly label the displayed total's tax-inclusion basis, so both records use
`tax_inclusion: unknown` and remain outside strict parity calculations.

The thirteenth verified capture was DoubleTree by Hilton Taipei Zhongshan for
2026-12-12 to 2026-12-13. Booking.com's public room table exposed four
two-adult, free-cancellation products: room-only and breakfast-inclusive
variants for a 33 sqm Corner King Balcony room and a 46 sqm One-Bedroom Corner
Suite, with totals from TWD 11,204 to TWD 16,748. The page did not explicitly
label the displayed total's tax-inclusion basis, so these records use
`tax_inclusion: unknown` and remain outside strict parity calculations.

The fourteenth verified capture was Humble House Taipei for 2026-12-13 to
2026-12-14. Booking.com's public room table exposed four selected two-adult,
room-only, free-cancellation products across 26 sqm Deluxe and Landmark Deluxe
rooms plus 36 sqm Premium and Landmark Premium rooms. Displayed totals ranged
from TWD 10,395 to TWD 13,282. The visible table did not explicitly label the
tax-inclusion basis, so these records use `tax_inclusion: unknown` and remain
outside strict parity calculations.

The fifteenth verified capture was Kimpton Da An Hotel for 2026-12-14 to
2026-12-15. Booking.com's public room table exposed six selected two-adult,
free-cancellation products: room-only and breakfast-inclusive variants for a
32 sqm Essential room, a 38 sqm accessible King room, and a 32 sqm Balcony
King room. Displayed totals ranged from TWD 10,060 to TWD 12,289. The visible
table did not explicitly label the tax-inclusion basis, so these records use
`tax_inclusion: unknown` and remain outside strict parity calculations.

The sixteenth verified capture was EPISODE Daan Taipei for 2026-12-15 to
2026-12-16. Booking.com's public room table exposed eight selected two-adult,
free-cancellation products: room-only and breakfast-inclusive variants across
four 30 to 36 sqm rooms. Displayed totals ranged from TWD 8,432 to TWD 10,164.
The visible table did not explicitly label the tax-inclusion basis, so these
records use `tax_inclusion: unknown` and remain outside strict parity
calculations.

The seventeenth verified capture was Hotel Indigo Taipei North for 2026-12-16
to 2026-12-17. Booking.com's public room table exposed eight selected
two-adult, free-cancellation products: room-only and breakfast-inclusive
variants for 35 and 36 sqm standard rooms, a 40 sqm Premium King, and a 60 sqm
King Suite. Displayed totals ranged from TWD 7,213 to TWD 12,988. The table
explicitly labelled these totals as inclusive of taxes and fees, so the records
use `tax_inclusion: included` and may enter strict parity only when an official
observation supplies the same complete Canonical Comparison Key.

The eighteenth verified capture was Hotel Proverbs Taipei for 2026-12-17 to
2026-12-18. Booking.com's public room table exposed eight selected two-adult,
free-cancellation products: room-only and breakfast-inclusive variants for
33 sqm Urban, 37 sqm Classic, 38 sqm Deluxe, and 41 sqm Premium rooms.
Displayed totals ranged from TWD 8,270 to TWD 10,950. The visible table did not
explicitly label the tax-inclusion basis, so these records use
`tax_inclusion: unknown` and remain outside strict parity calculations.

The nineteenth verified capture was Le Meridien Taipei for 2026-12-18 to
2026-12-19. Booking.com's public room table exposed eighteen selected two-adult,
free-cancellation products: room-only and breakfast-inclusive variants across
eight 38, 60, and 75 sqm rooms and suites. The set includes Deluxe, Pure
Deluxe, Executive, Junior Suite, Corner Suite, and Executive Suite products,
with displayed totals from TWD 15,015 to TWD 57,981. Single-occupancy variants
were deliberately omitted. The visible table did not explicitly label the
tax-inclusion basis, so these records use `tax_inclusion: unknown` and remain
outside strict parity calculations.

The twentieth verified capture was Courtyard by Marriott Taipei Downtown for
2026-12-20 to 2026-12-21. Booking.com's public room table exposed twelve
selected two-adult, free-cancellation products: room-only and
breakfast-inclusive variants across six 28 and 30 sqm rooms, including
Superior, Deluxe, and Taipei 101-view Grand rooms. Displayed totals ranged from
TWD 7,508 to TWD 10,164. Single-occupancy variants were deliberately omitted.
The visible table did not explicitly label the tax-inclusion basis, so these
records use `tax_inclusion: unknown` and remain outside strict parity
calculations.

The twenty-first verified capture was Renaissance Taipei Shihlin Hotel for
2026-12-21 to 2026-12-22. Booking.com's public room table exposed seven
selected two-adult, free-cancellation products across four 31 sqm rooms,
including Deluxe, mountain-view Premium, and club-lounge-access rooms.
Room-only and breakfast-inclusive variants were retained where available;
single-occupancy variants were omitted. Displayed totals ranged from TWD 7,415
to TWD 9,516. The table did not explicitly label the tax-inclusion basis, so
the records use `tax_inclusion: unknown` and remain outside strict parity.

The twenty-second verified capture was The Howard Plaza Hotel Taipei for
2026-12-22 to 2026-12-23. Booking.com's public room table exposed four
two-adult, free-cancellation products: room-only and breakfast-inclusive
variants for a 26 sqm Superior Twin and a 20 sqm Standard Double room.
Displayed totals were TWD 5,850 and TWD 7,050. The table did not explicitly
label the tax-inclusion basis, so these records use `tax_inclusion: unknown`
and remain outside strict parity calculations.

The next low-cost availability batch checked Le Meridien Taipei and Taipei
Marriott Hotel for 2026-10-19 to 2026-10-20. Booking.com's public property
pages explicitly reported no availability for both hotels. No rate rows were
published and no alternate dates were retried in the same batch. These are
dated availability observations rather than permanent source failures.

A subsequent one-check batch searched Courtyard by Marriott Taipei for
2026-11-11 to 2026-11-12. Booking.com's own search resolved the canonical
property page but explicitly marked the selected stay unavailable. The result
was recorded without publishing a price row or trying alternate dates.

A later low-cost recheck of Courtyard by Marriott Taipei for 2026-12-19 to
2026-12-20 again reached the canonical public property page, which explicitly
reported no availability. The dated result was recorded without publishing a
price row or retrying another stay in the same batch.

The following one-check batch searched Courtyard by Marriott Taipei Downtown
for the same 2026-11-11 to 2026-11-12 stay. Booking.com's canonical property
result likewise reported no availability. No price was inferred or published,
and the batch did not retry another date.

Hotel Proverbs Taipei was then checked once for 2026-11-11 to 2026-11-12.
Booking.com's own search resolved the canonical property page but explicitly
reported no availability. The batch published no price row and did not retry
another date.

Renaissance Taipei Shihlin Hotel was checked once for 2026-11-12 to
2026-11-13. Booking.com's canonical result explicitly marked the selected stay
unavailable, so the batch recorded the observation without publishing a price
or trying another date.

Humble House Taipei, Curio Collection by Hilton was checked once for
2026-11-13 to 2026-11-14. Booking.com's site search resolved the canonical
property page but explicitly reported no availability for the selected stay.
The batch published no price row and did not retry another date.

Kimpton Da An was checked once for 2026-11-15 to 2026-11-16. Booking.com's
canonical property result explicitly reported no availability for the selected
stay, so the batch kept a dated diagnostic only and did not retry another date.

Hotel Indigo Taipei North was checked once for 2026-11-16 to 2026-11-17.
Booking.com's site search resolved the canonical property page but explicitly
reported no availability for the selected stay. The batch published no price
row and did not retry another date.

Hotel Resonance Taipei was checked once for 2026-11-17 to 2026-11-18.
Booking.com's canonical property result explicitly reported no availability.
The page exposed alternate-date lead prices but not a complete room product,
so none were published and no alternate date was retried.

DoubleTree by Hilton Taipei Zhongshan was checked once for 2026-11-18 to
2026-11-19. Booking.com's site search resolved the canonical property page but
explicitly reported no availability. No price row was published and the batch
did not retry another date.

Howard Plaza Hotel Taipei was checked once for 2026-11-19 to 2026-11-20.
Booking.com's site search resolved the canonical property page but explicitly
reported no availability. No price row was published and the batch did not
retry another date.

Grand View Resort Beitou was checked once for 2026-11-20 to 2026-11-21.
Booking.com's site search resolved the canonical property page but explicitly
reported no availability. No price row was published and the batch did not
retry another date.

Miramar Garden Taipei was checked once for 2026-11-21 to 2026-11-22.
Booking.com's site search resolved the canonical property page but explicitly
reported no availability. No price row was published and the batch did not
retry another date.

Radium Kagaya Taipei was checked once for 2026-11-22 to 2026-11-23.
Booking.com's site search resolved the canonical property page but explicitly
reported no availability. No price row was published and the batch did not
retry another date.

The Landis Taipei was checked once for 2026-11-23 to 2026-11-24. Booking.com's
site search resolved the canonical property page but explicitly reported no
availability. No price row was published and the batch did not retry another
date.

Hotel Gracery Taipei was checked once for 2026-11-24 to 2026-11-25.
Booking.com's site search resolved the canonical property page but explicitly
reported no availability. No price row was published and the batch did not
retry another date.

EPISODE Daan Taipei was checked once for 2026-11-26 to 2026-11-27.
Booking.com's site search resolved the canonical property page but explicitly
reported no availability. No price row was published and the batch did not
retry another date.

Regent Taipei was checked once for 2026-11-27 to 2026-11-28. Booking.com's
site search resolved the canonical property page but explicitly reported no
availability. No price row was published and the batch did not retry another
date.

InterContinental Taichung was checked once for 2026-11-28 to 2026-11-29.
Booking.com's site search resolved the canonical property page but explicitly
reported no availability. No price row was published and the batch did not
retry another date.

The Lin Hotel Taichung was checked once for 2026-11-29 to 2026-11-30.
Booking.com's site search resolved the canonical property page but explicitly
reported no availability. No price row was published and the batch did not
retry another date.

Millennium Hotel Taichung was checked once for 2026-11-30 to 2026-12-01.
Booking.com's site search resolved the canonical property page but explicitly
reported no availability. No price row was published and the batch did not
retry another date.

Le Meridien Taichung was checked once for 2026-12-01 to 2026-12-02.
Booking.com's site search resolved the canonical property page but explicitly
reported no availability. No price row was published and the batch did not
retry another date.

InterContinental Kaohsiung was checked once for 2026-12-02 to 2026-12-03.
Booking.com's site search resolved the canonical property page but explicitly
reported no availability. No price row was published and the batch did not
retry another date.

Kaohsiung Marriott Hotel was checked once for 2026-12-03 to 2026-12-04.
Booking.com's site search resolved the canonical property page but explicitly
reported no availability. No price row was published and the batch did not
retry another date.

THE AMNIS Kaohsiung (catalog ID `silks_club_kaohsiung`) was checked once for
2026-12-04 to 2026-12-05. Booking.com's site search resolved the canonical
property page but explicitly reported no availability. No price row was
published and the batch did not retry another date.

TAI Urban Resort was checked once for 2026-12-05 to 2026-12-06. Booking.com's
site search resolved the canonical property page but explicitly reported no
availability. No price row was published and the batch did not retry another
date.

E-Da Royal Hotel was checked once for 2026-12-06 to 2026-12-07. Booking.com's
site search resolved the canonical property page but explicitly reported no
availability. No price row was published and the batch did not retry another
date.

Hotel Nikko Kaohsiung was checked once for 2026-12-07 to 2026-12-08.
Booking.com's site search resolved the canonical property page but explicitly
reported no availability. No price row was published and the batch did not
retry another date.

Grand Hi-Lai Hotel Kaohsiung was checked once for 2026-12-08 to 2026-12-09.
Booking.com's site search resolved the canonical property page but explicitly
reported no availability. No price row was published and the batch did not
retry another date.

Sheraton Hsinchu Hotel was checked once for 2026-12-09 to 2026-12-10.
Booking.com's site search resolved the canonical property page but explicitly
reported no availability. No price row was published and the batch did not
retry another date.

EPISODE Hsinchu was checked once for 2026-12-10 to 2026-12-11. Booking.com's
site search resolved the canonical property page but explicitly reported no
availability. No price row was published and the batch did not retry another
date.

Visible-browser checks that do not yield a complete bookable product are kept
in `data/ota_browser_checks.jsonl`. The log records the hotel, platform, stay,
status, and reason without publishing a price row. It prevents the next batch
from repeating the same hotel/date check after a legitimate no-availability or
access-barrier result.
