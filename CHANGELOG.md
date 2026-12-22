# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [2.4.1] — 2026-12-22

Contributed by [@olliemaller](https://github.com/olliemaller) in
[#23](https://github.com/JimboHamez/ha-sew-water/pull/23).

### Fixed
- While South East Water's portal is offline, the integration no longer asks for a new one-time code
  ([#21](https://github.com/JimboHamez/ha-sew-water/issues/21)). Earlier versions took the portal's offline
  notice for an expired session and brought up the *Reauthentication required* card, and the re-login then
  failed with *The portal responded unexpectedly*. Polls now fail and retry without starting a re-login, and
  setup, re-login, the **Update now** button and the poll error say *The South East Water portal is offline.
  Try again later*.

A session that has really expired still brings up the *Reauthentication required* card. If yours expires while
the portal is down, the card appears once it is back. The next poll re-imports the last 30 days, which fills in
the days missed during the outage.

## [2.4.0] — 2026-11-28

Water cost and billing-period sensors, requested in [#9](https://github.com/JimboHamez/ha-sew-water/discussions/9).
Same code as the 2.4.0b4 beta, confirmed by testers in #9, plus the two small fixes at the end. Usage statistics
and the existing sensors are unchanged.

### Added
- **Water cost for the Energy dashboard** ([#9](https://github.com/JimboHamez/ha-sew-water/discussions/9)). New
  statistics `sew_water:water_cost_mains` and, with a recycled-water meter, `sew_water:water_cost_recycled` hold the
  cost of every hour's usage. In the water source dialog choose *Use an entity tracking the total costs* and pick
  the cost statistic.
- South East Water's published residential usage prices are built in for each financial year (2025-26 and
  2026-27). A new **Prices for water cost** option picks *water and sewage* (the default), *water only*, or
  *custom prices* with your own step 1 and step 2 prices, daily allowance and recycled-water price.
- A **Repairs** issue appears when a new financial year starts before the integration has its prices.
- **Billing-period sensors.** Set your last meter read date (and the days between reads, 91 by default) under
  the new **Billing period** options to get usage and usage cost for the bill so far, the litres left at the step 1
  price, a daily allowance to stay within step 1, and projected usage and cost for the whole period. These use South
  East Water's own rule (440 L × the bill's day count), so they can read lower than the cost statistic.

Step 2 is applied to each day's usage above 440 L rather than over the billing period, so the cost can read a
little higher than the bill when usage is uneven. Fixed service charges and concessions are not included. After
updating, the cost history is imported once from the installation date given at setup, or for the last 90 days.

### Changed
- The device page reads *Digital water meter by JimboHamez* instead of *by South East Water*, which suggested
  the utility made the integration.

### Fixed
- The integration's icon no longer shows a white edge on dark themes.

## [2.3.1] — 2026-11-12

Same code as the 2.3.1b1 beta, confirmed by the reporter of #16. Nothing changes for a login with one
property that has a digital meter.

### Fixed
- A login that holds more than one property with a digital meter, such as a home and an investment
  property, could read the wrong one and show *Unknown* / 0.00 L forever
  ([#16](https://github.com/JimboHamez/ha-sew-water/issues/16)). Earlier versions always took the first
  property the portal listed. Setup now shows a **Choose the property** step with a drop-down of the
  property addresses. Logins with one such property see no new step.
- Re-authentication and **Reconfigure** keep the property chosen at setup instead of picking again.

If you are affected, remove the integration, delete the `sew_water:water_usage_mains` statistic in
*Developer tools → Statistics* (the wrong property filled it with days of 0 L, which the history import would
keep), then add the integration again and choose the right property. The addresses are only shown during
setup; they are not stored, logged or included in diagnostics.

## [2.3.0] — 2026-11-09

Recycled-water meters, contributed by [@businesssuccess](https://github.com/businesssuccess) in
[#15](https://github.com/JimboHamez/ha-sew-water/pull/15). Nothing changes on a property with one digital meter.

### Fixed
- On a property with a recycled-water meter, the integration could read the recycled meter and import
  its readings as mains water. The portal lists both digital meters with no type, and on at least one
  account it lists the recycled meter first, which is the one earlier versions picked. Meters are now
  told apart by serial, as the portal's *Usage* page labels them (recycled serials start with `R`), and
  the mains meter is always the one behind `sew_water:water_usage_mains` and the existing sensors. A property
  with only one digital meter is always treated as mains, as before.
- Existing installations are corrected on the first start after the update: the integration lists the
  account's meters with the stored session (no new login code), switches to the mains meter and, if the
  stored meter was the recycled one, clears `sew_water:water_usage_mains` and imports it again from the
  installation date given at setup, or the last 90 days. One info line in the log says when this happens.

### Added
- Recycled-water meters. The recycled meter's hourly readings go into a new long-term statistic,
  `sew_water:water_usage_recycled` (*South East Water recycled usage*), for the Energy dashboard's water
  section, with *Recycled daily usage*, *Recycled total usage* and a disabled-by-default *Recycled last
  reading date* sensor. They appear only on properties that have a recycled meter.
- `sew_water.force_import`, `sew_water.import_from_date`, the **Update now** button and the
  installation-date import cover every meter. The installation-date import also fills in a meter whose
  history is missing when the other meter's is already there.

## [2.2.4] — 2026-10-31

Same code as 2.2.4b1, plus the README changes below. Promoted after a live Reconfigure on the beta
and a poll that collected the previous day's readings.

### Changed
- General privacy and hardening improvements.
- The integration entry is now titled *South East Water*. Existing entries are renamed on update
  unless you have given yours a different name.
- The README's HACS badge is now a Marketplace badge that links to the install steps.

### Added
- README install steps for the Marketplace, which replaces HACS in Home Assistant 2026.11: add the
  integration with **Settings → Marketplace → Add from link**. Installs made through HACS move to the
  Marketplace on their own when Home Assistant updates. The HACS steps stay for 2026.10 and older, and the
  removal steps cover both.

## [2.2.4b1] — 2026-10-30

Beta. Everyone not testing it should stay on 2.2.3.

### Changed
- General privacy and hardening improvements.
- The integration entry is now titled *South East Water*. Existing entries are renamed on update
  unless you have given yours a different name.

## [2.2.3] — 2026-10-21

### Fixed
- A stored session that the portal stops allowing to read usage data now brings up the
  *Reauthentication required* card. Before, setup failed with *Aura action failed: You do not have
  access to the Apex class named 'MysewUsageBillingGraphController'* and retried indefinitely; the only
  way out was to remove and re-add the integration
  ([#10](https://github.com/JimboHamez/ha-sew-water/issues/10)).

## [2.2.2] — 2026-10-08

### Changed
- Tested with Home Assistant 2026.10 on Python 3.14. CI now runs on Python 3.14, so it tests the
  current Home Assistant release instead of an older one. The integration needed no changes for 2026.10.
  If re-authentication fails after the one-time code with *The portal responded unexpectedly*, the
  install is on v2.2.0 or older; update ([#7](https://github.com/JimboHamez/ha-sew-water/issues/7)).
- When a login has more than one digital meter, setup logs how many it found and that it used the
  first one the portal lists. The meter serials are logged at debug level only, so they can be checked
  without showing up in normal logs. Which meter is picked has not changed.

## [2.2.1] — 2026-09-29

### Fixed
- Setup, Reconfigure and re-authentication failed for every account after the one-time code with
  *The portal responded unexpectedly* ([#5](https://github.com/JimboHamez/ha-sew-water/issues/5)).
  South East Water removed the portal call the integration used to find the billing account, and the
  portal now ignores it. Discovery now uses the call the portal's own usage page makes,
  `getBillingAccountsAndMetersForUser`, which returns the accounts and meters in one request.
  Existing installs kept polling throughout, because polling does not use this call.
- A login with several billing accounts now gets the account whose property has the digital meter.
  Before, the first account was always used, even when its property had only a mechanical meter.

### Changed
- The 2.2.1b1 fallback, which retried the old call through `ApexActionController`, is gone. The
  portal refuses that too ("No apex action available"). Its debug logging and error-message
  improvements stay.

## [2.2.1b1] — 2026-09-29

Beta for [#5](https://github.com/JimboHamez/ha-sew-water/issues/5): setup failing after the one-time
code with "The portal responded unexpectedly".

### Fixed
- When the portal silently drops the billing-account or meter lookup during setup
  ([#5](https://github.com/JimboHamez/ha-sew-water/issues/5)), the lookup is retried once through
  Salesforce's `ApexActionController`. That either returns the records or gives the portal's reason
  for refusing, instead of the generic "The portal responded unexpectedly".
- Debug logging now covers this failure. It records the shape of an unexpected Aura response (with
  session IDs masked), the page the one-time code step pointed to, and how the home page's Aura token
  was found. Portal error responses in the `*/{...}/*ERROR*/` form are reported with their message
  instead of "not JSON".

## [2.2.0] — 2026-09-23

### Added
- **Update now** button on the South East Water device. It polls the portal straight away, like
  `sew_water.force_import`, without going through *Developer tools → Actions*. It stays pressable
  after a failed poll so it can be used to retry.

### Changed
- Minimum Home Assistant is now 2025.12. The retry-after handling for a busy portal needs it; on
  older versions a throttled poll failed with a `TypeError`. The integration's own icon shows from
  2026.3.
- Only one South East Water entry can be added. Every entry wrote the same
  `sew_water:water_usage_mains` statistic, so a second account corrupted the first one's history.
- The manifest no longer claims a quality-scale tier. The portal client is bundled rather than
  published as a separate library, which leaves the Bronze `dependency-transparency` rule open; see
  the README.
- The meter serial is now redacted from diagnostics, like the other account identifiers.
- The device name comes from translations.

### Fixed
- `sew_water.force_import` now raises an error when the poll fails instead of reporting success.

## [2.1.0] — 2026-09-18

### Added
- *Poll time* option (#3). The daily poll was fixed at 02:00 local, but the portal publishes the
  previous day's readings later than that on at least some accounts, so *Daily usage* ran a day
  behind until the next poll. The time of the daily poll can now be set under the integration's
  options; the default stays 02:00.

## [2.0.0] — 2026-09-18

First stable release of the pure-HTTP rewrite. Same code as 2.0.0b5; promoted after the first
scheduled 02:00 poll collected a new day of readings on a production instance and both open
issues (#1, #2) were confirmed fixed.

If you are upgrading from 1.x: entries are not migrated, so remove the old integration and add it
again. Existing `sew_water:water_usage_mains` statistics are kept.

Everything since 1.0.1, in short:

- Talks to the portal directly over HTTPS — no Browserless, no add-ons, no extra packages.
- Setup asks for the portal's one-time code once; the session is kept, refreshed every 30 minutes
  and survives restarts. When the portal expires it, Home Assistant's standard reauth card asks
  for a new code only.
- Hourly rows in the `sew_water:water_usage_mains` long-term statistic, so the Energy dashboard's
  hourly, daily, weekly and monthly views are all real.
- Every 02:00 poll re-imports the last 30 days so late-published and corrected readings are
  filled in. The setup wizard can import the full history from the meter's installation date.
- Throttling-aware retries, Reconfigure flow, diagnostics, repair issues, Platinum on the quality
  scale.

See the beta entries below for the full detail.

## [2.0.0b5] — 2026-09-17

Fifth beta. Both follow-up bugs from #1 fixed, and the wizard can now import the full history from
your meter's installation date.

### Added
- The setup wizard has an optional last step, *Import history from* (#2). Give it your meter's
  installation date and everything from that day is imported into long-term statistics in the
  background once setup completes, so `sew_water.import_from_date` is no longer needed for a full
  history. The import is retried if the portal is down or busy, raises a repair issue if it still
  fails, and runs again on the next load until the history is there.

### Fixed
- *Daily usage* used state class `measurement`, which Home Assistant rejects for a volume sensor
  and logged a warning at startup (#1). It is now `total` with `last_reset` at the start of the
  reading day, so its long-term statistics add each day's figure instead of the day-to-day change.
- The config flow tried to close its private HTTP session with `close()`, which Home Assistant
  turns into a warning ("closes the Home Assistant aiohttp session") without closing anything, so
  the session leaked (#1). The flow now detaches the session; entry unload leaves the session to
  Home Assistant, which detaches it itself.

## [2.0.0b4] — 2026-09-17

Fourth beta. Fixes the login failing at the portal's redirect step, found on the first live run of b3.

### Fixed
- Login failed with "MFA form not found on page" on every account. The portal's `frontdoor.jsp`
  step answers with an HTML page whose script performs the redirect to the one-time-code page, not
  with an HTTP redirect; the client took that page for the code page. It now follows the scripted
  redirect. This was the first live run of the pure-HTTP login; the browser-based probes had hidden it.

## [2.0.0b3] — 2026-09-16

Third beta. Stops an unexplained portal login response from being reported as bad
credentials (#1), checks the email address before contacting the portal, and records the
measured session idle timeout.

### Fixed
- Setup reported "The email address or password was not accepted" when the portal's login call
  returned nothing at all (no redirect and no rejection text), which is not a credentials failure
  (#1). That case now shows its own message asking for a debug log, the full portal response is
  logged at debug level with session IDs masked, and a login redirect delivered as an Aura event
  rather than a return value is followed.

### Added
- The email address is checked for a plausible format before the portal is contacted; a typo shows
  an error on the field instead of a round trip and a misleading rejection.

### Changed
- Documentation: the portal's idle timeout has been measured at between 2 and 4 hours (alive after
  2 h idle, dead after 4 h). The 30-minute keep-alive is unchanged; the README and design document
  now give the measured figure instead of "about a day".

## [2.0.0b2] — 2026-09-15

Second beta. Fixes account discovery against the live portal, keeps the session alive between polls,
and stores statistics hourly. Reaches Platinum on the integration quality scale.

### Added
- Integration quality scale declared as **Platinum** (`quality_scale.yaml`, `manifest.json`); every
  Bronze–Platinum rule is recorded as done or exempt with a reason.
- **Reconfigure** flow: change the portal password or force a fresh login from the entry's menu
  without deleting it.
- Repair issue for version 1 config entries explaining that they must be removed and re-added.
- Translated icons (`icons.json`) for the sensors and services, and translated messages for every
  error the coordinator and services raise.
- README sections on supported meters, use cases, automation examples, known limitations and
  troubleshooting.
- Session keep-alive: the portal home page is loaded every 30 minutes between polls so the stored
  session does not hit the portal's idle timeout (measured at 24 hours, shorter than the daily poll
  gap). A dead session now triggers re-authentication immediately instead of at the next poll.
- Integration-level test suite (`tests/ha/`, `pytest-homeassistant-custom-component`) covering the
  config flow, setup/unload, services, coordinator, sensors and diagnostics. Coverage is 99 % and
  CI fails below 95 %.
- `data_description` help text on every setup, reauth and options field.
- `PARALLEL_UPDATES` declared on the sensor platform.

### Changed
- Long-term statistics are now **hourly** (24 rows per day) instead of one row per day, so the
  Energy dashboard's hourly view shows real usage. Days imported by earlier versions keep their single
  11:00 row until they are re-imported (automatically within the 30-day window, or via
  `sew_water.import_from_date`); the running total is unaffected.
- *Last reading date* is now a diagnostic entity and disabled by default; the same date remains the
  `reading_date` attribute of *Daily usage*.

### Fixed
- Account discovery now mirrors the portal's own calls (`retrieveBillingAccounts` with a field list,
  then meters by property with the digital-meter filter) and decodes the JSON-string return values;
  the previous guess returned no billing account against the live portal.
- Running total could omit the first day of a re-imported window: the lookup for the last statistic
  before the window used day buckets, which swallowed that day's row. It now uses hourly buckets.

## [2.0.0b1] — 2026-09-14

First beta of the pure-HTTP rewrite. Live-verified against the portal for login, MFA, session reuse
and usage; billing-account/meter discovery is verified on the author's account only.

### Changed
- Rewritten on a pure-`aiohttp` client; Browserless / headless Chrome are no longer needed.
- Setup walks through the portal's one-time code (email or SMS). The session is stored in the config
  entry, re-used on every poll and survives restarts.
- Re-authentication uses Home Assistant's standard reauth flow and needs only a new code.
- Daily poll pinned to 02:00 local time; every poll re-imports the last 30 days so late-published
  readings are filled in. First poll imports 90 days.
- Config entry version 2. Entries from 1.x are refused; remove and re-add the integration.
  Existing `sew_water:water_usage_mains` statistics are kept.
- Minimum Home Assistant 2025.8.

### Added
- `total_usage` sensor (running total, `total_increasing`).
- Throttling handling: Salesforce's concurrent-request limit (and any HTTP 429/503 with `Retry-After`)
  triggers a short retry instead of waiting for the next daily poll; a stale Aura context after a
  Salesforce release is refreshed automatically instead of demanding a new code.
- The daily poll carries up to 10 minutes of random jitter so installations do not all hit the portal at once.
- Config-entry diagnostics with credentials, cookies and record IDs redacted.
- Offline test suite for the portal client (`tests/`).

### Removed
- Yarra Valley Water portal option (untestable; same backend, could be re-added).
- Recycled-water statistic and sensor (untestable).
- Browserless URL/token, billing-account and meter-ID configuration fields (IDs are discovered).
- Billing-account and meter-ID sensors: account identifiers are no longer exposed as entities.

## [1.0.1] — 2026-09-13

### Fixed
- Login button selector for the SEW portal.
- Puppeteer script loaded off the event loop.

## [1.0.0]

Initial Browserless-based release: single batched Aura call per polling run, SEW and YVW portals,
mains and recycled statistics.
