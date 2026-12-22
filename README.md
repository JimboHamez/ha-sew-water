# South East Water

[![marketplace_badge](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg?style=for-the-badge)](#marketplace-recommended-home-assistant-202611-or-newer)
![GitHub Release](https://img.shields.io/github/v/release/JimboHamez/ha-sew-water?style=for-the-badge)
[![downloads](https://img.shields.io/github/downloads/JimboHamez/ha-sew-water/latest/total?style=for-the-badge)](https://github.com/JimboHamez/ha-sew-water/releases/latest)
![GitHub License](https://img.shields.io/github/license/JimboHamez/ha-sew-water?style=for-the-badge)
![GitHub commit activity](https://img.shields.io/github/commit-activity/y/JimboHamez/ha-sew-water?style=for-the-badge)
![Maintenance](https://img.shields.io/maintenance/yes/2026?style=for-the-badge)
[![HA quality scale](https://img.shields.io/badge/HA%20quality%20scale-no%20tier%20claimed-lightgrey?style=for-the-badge)](#home-assistant-quality-scale)

[![Tests](https://github.com/JimboHamez/ha-sew-water/actions/workflows/test.yml/badge.svg)](https://github.com/JimboHamez/ha-sew-water/actions/workflows/test.yml)
[![Validate](https://github.com/JimboHamez/ha-sew-water/actions/workflows/validate.yaml/badge.svg)](https://github.com/JimboHamez/ha-sew-water/actions/workflows/validate.yaml)
[![hassfest](https://github.com/JimboHamez/ha-sew-water/actions/workflows/hassfest.yaml/badge.svg)](https://github.com/JimboHamez/ha-sew-water/actions/workflows/hassfest.yaml)
[![Security](https://github.com/JimboHamez/ha-sew-water/actions/workflows/security.yml/badge.svg)](https://github.com/JimboHamez/ha-sew-water/actions/workflows/security.yml)

Daily mains water usage from the [South East Water](https://my.southeastwater.com.au) customer portal, straight into Home Assistant.

It gives you:

- **Energy dashboard water** — one long-term statistic, `sew_water:water_usage_mains`, with a row for every **hour**, so the dashboard's hourly, daily, weekly and monthly views are all real. A property with a recycled-water meter gets a second one, `sew_water:water_usage_recycled`.
- **Water cost** — a matching cost statistic, `sew_water:water_cost_mains` (and `sew_water:water_cost_recycled`), worked out every hour from South East Water's published usage prices or your own, for the Energy dashboard's water card.
- **Sensors** — yesterday's litres (with the 24 hourly readings as attributes), a running total and the reading date.
- **One login** — sign in once with your portal email, password and a one-time code; the session is kept and re-used, and survives restarts.
- **Late data handled** — the portal publishes readings a day or two late and sometimes corrects them, so every poll re-imports the last 30 days.
- **Painless re-login** — when the portal finally expires the session, Home Assistant's standard *Reauthentication required* card asks only for a new code.

**Nothing else to install** — the integration talks to the portal directly over HTTPS; no add-ons, no browser automation, no extra Python packages.

---

## Why this exists

South East Water's digital meters report hourly usage to the customer portal, but the portal only shows it in a web page — there is no API, no export and no way to see it next to your other utilities in Home Assistant.

This integration maps the portal's login, one-time code and usage requests to plain HTTP. Setup asks for the code once, the resulting session is kept and refreshed on every poll, and each day's usage lands in Home Assistant's long-term statistics where the Energy dashboard can use it.

---

## 🆕 What's new in v2.4.1

- **No re-login prompt while the portal is offline** ([#21](https://github.com/JimboHamez/ha-sew-water/issues/21), thanks [@BJReplay](https://github.com/BJReplay) for the report and [@olliemaller](https://github.com/olliemaller) for the fix in [#23](https://github.com/JimboHamez/ha-sew-water/pull/23)). Earlier versions took South East Water's offline page for an expired session and asked you to log in again, which then failed. The integration now says *The South East Water portal is offline. Try again later* and keeps retrying on its own.
- **When the portal is back:** if your session expired while it was down, the *Reauthentication required* card asks for a new code. The next poll re-imports the last 30 days, so the missed days fill in.
- **Portal online? Nothing changes.**

From v2.4.0:

- **Water cost in the Energy dashboard** ([#9](https://github.com/JimboHamez/ha-sew-water/discussions/9), thanks [@Tronadorau](https://github.com/Tronadorau) and [@vincentq](https://github.com/vincentq)). New statistics `sew_water:water_cost_mains` (and `sew_water:water_cost_recycled`) cost every hour's usage at South East Water's published prices, or at your own. In the water source dialog choose *Use an entity tracking the total costs* and pick the cost statistic ([how](#water-cost)). Past cost is imported once after updating.
- **Billing-period sensors.** Set your last meter read date under the new **Billing period** options to see this bill's usage and cost so far, the litres left at the step 1 price, a daily allowance to stay within it, and the projected usage and cost for the whole bill ([details](#entities)).
- **Usage charges only.** Fixed service charges and concessions aren't included. The cost statistic applies step 2 to each day, so it can read a little higher than the bill when usage is uneven.

From v2.3.1:

- **Choose your property** ([#16](https://github.com/JimboHamez/ha-sew-water/issues/16), thanks [@Oscar2024](https://github.com/Oscar2024)). If your login holds more than one property with a digital meter, such as your home and an investment property, setup now asks which one to read, with a drop-down of the addresses. Earlier versions took the first one the portal listed, which could be a property with no usage, leaving the sensors at *Unknown* / 0.00 L. Re-authentication and Reconfigure keep your choice.
- **Affected?** Remove the integration, delete `sew_water:water_usage_mains` in *Developer tools → Statistics* (it holds the wrong property's 0 L days), then add it again and pick your property.
- **One property? Nothing changes.** The addresses are shown only during setup; they are not stored, logged or included in diagnostics.

From v2.3.0:

- **Recycled-water meters** ([#15](https://github.com/JimboHamez/ha-sew-water/pull/15), thanks [@businesssuccess](https://github.com/businesssuccess)). A property with a recycled-water meter now gets a second statistic, `sew_water:water_usage_recycled`, to add as another water source in the Energy dashboard, plus *Recycled daily usage* and *Recycled total usage* sensors.
- **Fix for properties with both meters:** earlier versions could pick the recycled meter and import it as mains water. The integration now tells them apart by serial (recycled serials start with `R`); on the first start after updating it switches to the mains meter and, if needed, rebuilds `sew_water:water_usage_mains`. No new login code is needed.
- **One meter? Nothing changes.** A property with a single digital meter keeps working exactly as before.

From v2.2.4:

- **Ready for Home Assistant 2026.11** (tested on its beta; no changes were needed). HACS is now the built-in Marketplace. New installs use **Settings → Marketplace → Add from link** ([steps](#marketplace-recommended-home-assistant-202611-or-newer)); installs made through HACS move across on their own.
- **General privacy and hardening improvements.**
- **The integration entry is now titled *South East Water*.** Existing entries are renamed on update unless you've given yours a different name.

From v2.2.3:

- **Re-login instead of a setup loop** ([#10](https://github.com/JimboHamez/ha-sew-water/issues/10)). When the portal stops letting a stored session read usage data, the *Reauthentication required* card now asks for a new one-time code. Before, setup retried indefinitely with *You do not have access to the Apex class named 'MysewUsageBillingGraphController'* until the integration was removed and added again.

From v2.2.2:

- **Tested with Home Assistant 2026.10** on Python 3.14. The integration needed no changes for 2026.10. If re-authentication fails after the one-time code with *The portal responded unexpectedly*, you're on v2.2.0 or older; update ([#7](https://github.com/JimboHamez/ha-sew-water/issues/7)).
- **Logins with more than one digital meter** now log how many were found and that the first one was used. Which meter is picked has not changed.

From v2.2.1:

- **Setup works again** ([#5](https://github.com/JimboHamez/ha-sew-water/issues/5)). South East Water removed the portal call used to find your billing account, so setup, Reconfigure and re-authentication all stopped after the one-time code with *The portal responded unexpectedly*. The integration now uses the call the portal's own usage page makes. Installs that were already set up kept polling throughout; update before you next need to sign in again.
- **Logins with more than one billing account** now get the account whose property has the digital meter.

From v2.2.0:

- **Update now button.** Poll the portal from the device page or any dashboard instead of running `sew_water.force_import` from *Developer tools*. It stays pressable after a failed poll, so you can retry.
- **Errors are reported.** `sew_water.force_import` and the button now show an error when the poll fails, instead of reporting success.
- **One account per Home Assistant.** A second entry would have overwritten the first one's statistics, so it can no longer be added.
- **Minimum Home Assistant is now 2025.12.**
- **No quality-scale tier claimed.** The portal client is bundled rather than published as a library; see [Home Assistant quality scale](#home-assistant-quality-scale).

From v2.1.0: the time of the daily poll is an option ([#3](https://github.com/JimboHamez/ha-sew-water/issues/3)).

From v2.0.0: the pure-HTTP rewrite — nothing to install, one-time code at setup then never again, hourly statistics for the Energy dashboard, 30-day re-import on every poll, full-history import from the meter's installation date, Reconfigure flow, diagnostics, repair issues and a rule-by-rule [quality scale](#home-assistant-quality-scale) audit. **Upgrading from 1.x:** remove the old integration and add it again; your statistics are kept.

Full history in the [CHANGELOG](CHANGELOG.md) · [release notes](https://github.com/JimboHamez/ha-sew-water/releases/tag/v2.4.1).

---

## Prerequisites

### 1. Portal account and a digital meter

A working login for [my.southeastwater.com.au](https://my.southeastwater.com.au). During setup the portal will send a one-time code to the email address or mobile number on the account, so have that to hand.

**Supported:** South East Water residential and business accounts with a **digital (smart) water meter** — the ones whose usage appears on the portal's *Usage* page as an hourly graph. One config entry covers one portal login and one property; if the login holds several properties with a digital meter (a home and an investment property, say), setup asks which one to read. A property with both a potable (mains) and a **recycled-water** digital meter has both read: mains into `sew_water:water_usage_mains`, recycled into `sew_water:water_usage_recycled`.

**Not supported:** conventional (manually read) meters, which have no daily data in the portal; other Victorian retailers, including Yarra Valley Water, even though they run the same portal software.

### 2. Recorder

Long-term statistics are stored by Home Assistant's [recorder](https://www.home-assistant.io/integrations/recorder/), which is on by default. History lives in the recorder database, not in this integration — removing and re-adding the integration keeps it.

### 3. Energy dashboard (optional)

Only needed if you want the water card on the Energy dashboard. Nothing to set up in advance; see [How it works → Energy dashboard](#energy-dashboard).

---

## Installation

![South East Water sensors in Home Assistant](images/dashboard.png)
<!-- placeholder: capture the device page showing the three sensors -->

### Marketplace (recommended, Home Assistant 2026.11 or newer)

Home Assistant 2026.11 replaces HACS with the built-in Marketplace. South East Water isn't in the Marketplace catalog, so add it from its link:

1. **Settings → Marketplace** → **Add from link**. The first time, accept the Marketplace's warning.
2. Under **GitHub link**, enter `JimboHamez/ha-sew-water` and select **Add**. If you haven't connected GitHub yet, the Marketplace asks you to; the connection only reads public information.
3. Install **South East Water**. Setup starts straight away, without a restart.

Repositories added from a link are checked for updates every 48 hours, so a new release can take up to two days to appear under **Settings → Updates**.

**Already installed through HACS?** Nothing to do. Updating Home Assistant to 2026.11 moves it to the Marketplace, and it keeps getting updates.

### HACS (Home Assistant 2026.10 or older)

1. HACS → Integrations → ⋮ → **Custom repositories**.
2. Add `https://github.com/JimboHamez/ha-sew-water` as type **Integration**.
3. Install **South East Water**.
4. Restart Home Assistant.

### Manual

1. Copy `custom_components/sew_water/` into your HA `config/custom_components/` directory.
2. Restart Home Assistant.

### Removing the integration

1. **Settings → Devices & Services → South East Water** → ⋮ → **Delete**. This removes the config entry, the stored session and every entity it created.
2. Remove the files. Marketplace: **Settings → Marketplace** → **South East Water** → remove it. HACS: HACS → **South East Water** → ⋮ → **Remove**. Manual install: delete `config/custom_components/sew_water/`.
3. Restart Home Assistant.

One thing is deliberately left behind: the **`sew_water:water_usage_mains` statistic** (and `sew_water:water_usage_recycled`, if you have a recycled meter, plus the matching `sew_water:water_cost_…` statistics) and its history stay in the recorder database, so reinstalling picks up where you left off. To delete it, use *Settings → Developer tools → Statistics* and remove the orphaned entry.

The integration uses only `aiohttp`, which ships with Home Assistant — nothing else to install.

---

## Configuration

**Settings → Devices & Services → Add Integration → South East Water**

The wizard has five steps. Steps 2 and 3 only appear when the portal asks for a one-time code (it always does today), and step 4 only when your login holds more than one property with a digital meter.

### Step 1 — Sign in
![Step 1 — Sign in](images/config-step1-signin.png)
<!-- placeholder: capture the credentials page -->

| Field | Description |
|---|---|
| Email address | The email you log in to the portal with |
| Password | Your portal password |

### Step 2 — Send code by (only if the portal asks for a code)
![Step 2 — Send code by](images/config-step2-channel.png)
<!-- placeholder: capture the Email / SMS chooser -->

| Field | Default | Description |
|---|---|---|
| Send code by | Email | Where the portal sends the one-time code: **Email** or **Text message (SMS)** |

### Step 3 — One-time code (only if the portal asks for a code)
![Step 3 — One-time code](images/config-step3-code.png)
<!-- placeholder: capture the code entry page -->

| Field | Description |
|---|---|
| One-time code | The 6-digit code the portal just sent. Spaces and dashes are ignored. |

The billing account and meter are discovered automatically once the code is accepted.

### Step 4 — Choose the property (only if your login holds more than one property)
![Step 4 — Choose the property](images/config-step4-property.png)
<!-- placeholder: capture the property drop-down (a login with two properties); blur the addresses -->

| Field | Description |
|---|---|
| Property | The property's address, as the portal lists it. Pick the one whose water usage you want, usually the one you pay usage charges for. An investment property whose tenant pays for water shows no readings. |

A login can hold several properties, such as your home and an investment property, and the portal's order doesn't say which is yours, so setup asks. The addresses are shown only in this step; they are not stored, logged or included in diagnostics. To switch property later, see [Known limitations](#known-limitations).

### Step 5 — Import history (optional)
![Step 5 — Import history](images/config-step5-history.png)
<!-- placeholder: capture the installation-date page -->

| Field | Description |
|---|---|
| Import history from | The date your digital meter was installed, or any earlier day you want statistics from. Leave blank to import the last 90 days only. |

Setup finishes straight away with the last 90 days; the rest is imported in the background, in one pass from the date you gave up to yesterday. If that pass fails (portal down or busy), it is retried a couple of times, then a **Repairs** issue tells you so — it runs again the next time the integration loads, or you can call `sew_water.import_from_date` yourself. Nothing is fetched twice: if the history back to that date is already in the recorder, the task exits immediately.

### Options

⚙ on the integration entry.

| Field | Default | Description |
|---|---|---|
| Poll interval | 1440 min | Minutes between polls. At the default the poll is pinned to the **poll time** below every day; any other value (minimum 60) is used as a plain interval. |
| Poll time | 02:00 | Local time of the daily poll. Only used at the default interval. The portal publishes the previous day's readings during the morning; if *Daily usage* is still a day behind after the poll, move this later (10:00 has been reported to work). |
| Prices for water cost | South East Water: water and sewage | The usage prices behind the [cost statistics](#water-cost). *Water and sewage* suits most homes connected to sewerage; your bill says which you pay. *Water only* is the other published tariff. *Custom prices* opens a second page. |

**Custom prices** (only when chosen above), in dollars per kilolitre as printed on your bill:

| Field | Default | Description |
|---|---|---|
| Step 1 price | today's published price | Price for usage up to the daily allowance, or for all usage if there is no step 2 price. |
| Step 2 price | today's published price | Price for usage above the daily allowance. Leave blank for one flat price. |
| Step 1 allowance per day | 440 L | Litres a day charged at the step 1 price. |
| Recycled water price | today's published price | Only used with a recycled-water meter. Leave blank to keep South East Water's published price. |

**Billing period** (a folded section; optional):

| Field | Default | Description |
|---|---|---|
| Last meter read date | blank | The *Meter read date* shown in the portal (or the last date on your latest bill's *For period* line). The current bill starts the day after it. Setting it adds the [billing-period sensors](#entities); clearing it turns them off. |
| Days between meter reads | 91 | Days from that read to the next; the portal shows the next read date. Quarterly reads are 90 to 92 days apart. Later reads are assumed to follow at this interval, so after each read, update the date above. |

A bill runs from the day after one read to the day of the next, and counts its days as the difference between those dates, one fewer than the days between reads: reads on 14 Jul and 14 Oct give *15/07/26 to 14/10/26 (91 days)*. The step 1 allowance uses the bill's count.

Saving the options reloads the integration, which re-costs the last 30 days straight away. To re-cost older days with new prices, run `sew_water.import_from_date`.

### Re-authentication

When the portal expires the stored session, Home Assistant shows a **Reauthentication required** card. Click **Reconfigure**, then:

1. **Sign in again** — press *Request code* (your saved credentials are re-used).
2. **Send code by** — Email or SMS.
3. **One-time code** — enter the code.

If the portal rejects the saved password, an extra **Update password** step appears before the code is requested.

> **Heads up:** the portal requires a one-time code for *every* new login and offers no "remember this device". The integration avoids that by keeping the session alive between polls, so re-authentication should be rare.

### Reconfigure

To change your portal password, or to force a fresh login without waiting for the session to expire: **Settings → Devices & Services → South East Water** → ⋮ → **Reconfigure**. Enter the credentials (the email is pre-filled and must stay the same — a different email is a different account, so add it as a new entry instead), choose where to send the code and enter it. The stored session and password are replaced in place; entities, history and the property chosen at setup are untouched.

---

## How it works

- **Session reuse** — the cookies from the one login you did at setup are stored in the config entry and re-sent on every poll. Each successful poll writes the refreshed cookies back, so the session survives Home Assistant restarts.
- **Keep-alive** — the portal drops a session that sits idle for more than about two hours (measured: still alive after 2 hours idle, gone after 4), far less than the gap between daily polls. So between polls the integration loads the portal home page once every 30 minutes (a single request, no data fetched) to keep the session alive. If that check finds the session gone, the *Reauthentication required* card appears straight away rather than at the next poll.
- **Trailing re-import** — every poll fetches the last 30 days in one batched request and re-imports them as hourly statistics (24 rows per day). Rows are keyed by their start hour, so re-importing overwrites in place: late-published days get filled in and corrections are applied without duplicates. The first poll after setup imports 90 days.
- **Statistics and sensors, not one or the other** — a sensor cannot carry retroactive history and a statistic cannot drive a card or an automation, so the integration keeps both. The statistic is the source of truth; the *Total usage* sensor mirrors its running total.
- **Daily poll at a fixed local time** — 02:00 by default, changeable in the options. The next poll is always scheduled as "next poll time" (plus a few random minutes so every installation doesn't hit the portal at the same second), so it never drifts. If the portal reports it is busy, the poll retries after 15 minutes rather than waiting a day.
- **Zero days** — the portal returns 24 zeros both for an unpublished day and for a genuinely empty one. The *Daily usage* / *Last reading date* sensors skip zero days; statistics import them as 0 L and a later poll corrects them if data appears.

The protocol, the statistics rules and every design decision are in [DESIGN_DOCUMENT.md](DESIGN_DOCUMENT.md).

### Energy dashboard

*Settings → Dashboards → Energy → Water consumption → Add water source* and pick **`sew_water:water_usage_mains`**. If you have a recycled-water meter, add **`sew_water:water_usage_recycled`** as a second water source.

> ⚠️ Use the statistic, not the `Total usage` sensor. The statistic has one row per hour with the correct timestamp, including back-filled and corrected days. The sensor only changes once per poll, so the dashboard would attribute a whole day's usage to the minute the poll ran.

### Water cost

In the same water source dialog, choose **Use an entity tracking the total costs** and pick **`sew_water:water_cost_mains`** (or **`sew_water:water_cost_recycled`** for the recycled source). Home Assistant doesn't accept a static or entity price for a water source that comes from a statistic, so this is the way to get cost on the water card.

How each hour is costed:

- **Usage charges only.** Fixed quarterly service charges (water, sewerage, Parks, Waterways and Drainage) and concessions are not included.
- **Prices by financial year.** South East Water's published residential prices are built in for each financial year from 2025-26, and every day uses the prices of its own year. Days before 1 July 2025 use the 2025-26 prices. When a new financial year starts before this integration has its prices, a **Repairs** issue says so and the newest known prices are used until you update (or switch to custom prices).
- **Step 2 per day.** South East Water charges step 2 on usage above 440 L a day *averaged over the billing period*. The cost statistic is written hour by hour, before the bill's total is known, so it applies the 440 L to each day instead (the [billing-period sensors](#entities) use the bill's own rule). Over a bill this matches exactly when every day is on the same side of 440 L, and otherwise reads a little high, never low: a day of heavy garden watering counts as step 2 even if quiet days elsewhere in the bill would have averaged it out.

---

## Entities

All entities sit on one device, **South East Water**.

| Sensor | Unit | Description |
|---|---|---|
| `sensor.south_east_water_daily_usage` | L | Most recent published day's usage. Attributes: `reading_date`, `hourly_readings` (24 values). |
| `sensor.south_east_water_total_usage` | L | Running total of every day imported (`total_increasing`). |
| `sensor.south_east_water_last_reading_date` | date | Day the *Daily usage* value belongs to. Diagnostic; **disabled by default** — enable it from the entity's settings if you want it on a card (the same date is the `reading_date` attribute of *Daily usage*). |
| `sensor.south_east_water_recycled_daily_usage` | L | Only with a recycled-water meter. The same as *Daily usage*, for the recycled meter. |
| `sensor.south_east_water_recycled_total_usage` | L | Only with a recycled-water meter. The same as *Total usage*, for the recycled meter. |
| `sensor.south_east_water_recycled_last_reading_date` | date | Only with a recycled-water meter. The same as *Last reading date*, for the recycled meter; **disabled by default**. |

The *Daily usage*, *Total usage* and *Last reading date* sensors are always the mains (potable) meter.

**Billing-period sensors** are added for the mains meter when a [billing period](#options) is set. They cover the period containing yesterday and use South East Water's own step rule: step 1 for the first 440 L × the bill's day count, however they were spread. So the usage cost here can be lower than the [cost statistic](#water-cost) for the same days, which applies the 440 L to each day.

| Sensor | Unit | Description |
|---|---|---|
| `sensor.south_east_water_billing_period_usage` | L | Usage from the start of the period to the newest reading. Attributes: `period_start`, `period_end` (the next meter read day), `billed_days` (the day count the bill will show), `days_with_data`, `step1_allowance`. |
| `sensor.south_east_water_billing_period_usage_cost` | currency | Usage charge for that usage. |
| `sensor.south_east_water_step_1_litres_left` | L | Litres left at the step 1 price this period. |
| `sensor.south_east_water_step_1_daily_allowance` | L | Litres a day you can use for the rest of the period and stay within step 1. |
| `sensor.south_east_water_projected_billing_period_usage` | L | Usage by the end of the period, if the rest of it goes at the average of the last 14 days. |
| `sensor.south_east_water_projected_billing_period_usage_cost` | currency | Usage charge for the projected usage. |

The step 1 sensors are *Unknown* with a single flat custom price. Service charges and concessions are not included, and a period that spans 1 July is costed at the newer year's prices. Usage is read in whole days, so the read days at each end, which the bill splits at the time of the read, can put the figures out by part of a day's usage; a day the meter didn't report (missing from the portal's graph too) is missing here, though the bill still includes it.

| Button | Description |
|---|---|
| `button.south_east_water_update_now` | **Update now** — polls the portal straight away, the same as `sew_water.force_import`. It is on the device page and can be added to any dashboard. It stays pressable after a failed poll so you can retry, and shows an error if the poll fails again. |

Account identifiers (billing account, meter record ID, meter serial) are deliberately **not** exposed as entities — they identify your account and would otherwise be kept in the recorder. They live only in the config entry, are redacted from diagnostics, and are written once to the log at debug level on startup if you need to check them.

---

## Services

| Service | Description |
|---|---|
| `sew_water.force_import` | Poll the portal now instead of waiting for the next scheduled poll. The **Update now** button does the same from a dashboard. |
| `sew_water.import_from_date` | Import every day from `start_date` up to yesterday — for example, back to the day your digital meter was installed. |

```yaml
action: sew_water.import_from_date
data:
  start_date: "2026-01-01"
```

---

## Use cases

- **Water on the Energy dashboard** — the main reason this exists: daily water next to electricity and gas, with the dashboard's day/week/month/year views.
- **Leak and unusual-use alerts** — yesterday's total is a single number that is easy to compare against a threshold or a moving average; overnight hours in `hourly_readings` should be near zero on a healthy property.
- **Consumption targets** — track a running total against a budget for the billing quarter using the `Total usage` sensor and a utility meter helper with a quarterly cycle.
- **Long-term records** — the statistic is kept by the recorder for as long as your other long-term statistics, and `sew_water.import_from_date` can pull in everything since your digital meter was installed.

---

## Automation examples

**Alert when yesterday's usage was unusually high.** The sensor updates once a day after the daily poll, so a state trigger fires at most once per day.

```yaml
alias: High water use yesterday
triggers:
  - trigger: numeric_state
    entity_id: sensor.south_east_water_daily_usage
    above: 1000
actions:
  - action: notify.notify
    data:
      title: High water use
      message: >-
        {{ states('sensor.south_east_water_daily_usage') }} L used on
        {{ state_attr('sensor.south_east_water_daily_usage', 'reading_date') }}.
```

**Possible leak: water flowing every hour overnight.** A property with no leak normally shows several zero hours between midnight and 5 am.

If you *Test* the condition in the automation editor it will normally show ✗ — that means at least one overnight hour was dry on the latest reading day, i.e. no leak. It only shows ✓ on a day when water flowed in every hour from midnight to 5 am. Note that *Run actions* in the automation's menu skips the condition and sends the notification regardless; to test the whole automation call `automation.trigger` with `skip_condition: false`.

```yaml
alias: Possible water leak
triggers:
  - trigger: state
    entity_id: sensor.south_east_water_daily_usage
    attribute: reading_date
conditions:
  - condition: template
    value_template: >-
      {% set hours = state_attr('sensor.south_east_water_daily_usage', 'hourly_readings') or [] %}
      {{ hours | length == 24 and hours[0:5] | min > 0 }}
actions:
  - action: notify.notify
    data:
      title: Possible water leak
      message: >-
        Water was used in every hour between midnight and 5 am on
        {{ state_attr('sensor.south_east_water_daily_usage', 'reading_date') }}.
```

**Quarterly water budget.** Create a [utility meter](https://www.home-assistant.io/integrations/utility_meter/) helper with source `sensor.south_east_water_total_usage` and a *quarterly* cycle; its value is the litres used so far this quarter and works as a gauge or a threshold for an automation.

**Catch late readings.** The portal publishes each day's readings at unpredictable times, especially on weekends, so the daily poll can run before yesterday is available. This presses **Update now** every three hours during the day until *Daily usage* shows yesterday's date, then stops until the next day. `continue_on_error` keeps a failed poll (portal busy or down) from marking the run as errored; the next time slot retries anyway.

```yaml
alias: Fetch late water readings
triggers:
  - trigger: time
    at:
      - "07:00:00"
      - "10:00:00"
      - "13:00:00"
      - "16:00:00"
      - "19:00:00"
      - "22:00:00"
conditions:
  - condition: template
    value_template: >-
      {{ state_attr('sensor.south_east_water_daily_usage', 'reading_date')
         != (now() - timedelta(days=1)).date() | string }}
actions:
  - action: button.press
    continue_on_error: true
    target:
      entity_id: button.south_east_water_update_now
```

*Daily usage* shows the most recent day with water used, so a day with no use at all (for example while you are away) never matches and the automation presses at every time slot that day. That is at most six extra polls, each fetching the last 30 days in one batched request.

---

## Known limitations

- **Data is a day or more behind.** The portal publishes a day's readings during the following day, sometimes later, and occasionally revises them. The integration polls once a day (02:00 by default) and re-imports the last 30 days so gaps and corrections are filled in, but you will never see today's usage, and yesterday's may be zero until the following poll. If yesterday is *consistently* missing after the poll, set a later **Poll time** in the options.
- **Hourly is the finest resolution.** The portal publishes hourly readings, so that is what the statistic stores; there is no finer data. On the day daylight saving starts (23 hours), the portal's 24th reading is folded into the last hour of that day.
- **History imported by earlier versions is daily.** Days imported before hourly statistics were introduced have a single row at 11:00; they are converted to hourly rows automatically as they fall inside the 30-day re-import window, or all at once with `sew_water.import_from_date`.
- **One-time code on every login.** The portal offers no "remember this device". Setup, re-authentication and reconfigure each need a code; the integration keeps the session alive with a small request every 30 minutes so this is rare, but it cannot be avoided when the portal ends the session (for example after a portal release or a password change).
- **One account per Home Assistant.** A second South East Water entry cannot be added, because every entry would write to the same `sew_water:water_usage_mains` statistic.
- **One login, one property.** If a portal login holds several properties with a digital meter, setup asks which one to read, and only that one is read. To switch, remove the integration, delete its statistics (see [Removing the integration](#removing-the-integration)) so the two properties' readings don't mix, and add it again. On that property the mains (potable) meter and a recycled-water meter are both read; the portal does not say which is which, so the integration goes by the serial, as the portal's own *Usage* page labels them (recycled serials start with `R`). A property with only one digital meter is always treated as mains. If a property has more than one meter of the same kind, only the first is read.
- **Upgrading from 2.2 or earlier with a recycled meter.** Earlier versions read whichever digital meter the portal listed first, which on some properties was the recycled one, so `sew_water:water_usage_mains` held recycled water. On the first start after the update the integration lists the meters, switches to the mains meter and, if the old one was recycled, clears `sew_water:water_usage_mains` and imports it again (from the installation date given at setup, or the last 90 days). The recycled meter's history goes into `sew_water:water_usage_recycled`.
- **Backfill on first setup is 90 days** unless you give an installation date in the wizard. `sew_water.import_from_date` covers anything else.
- **Sensor totals versus statistics.** The *Total usage* sensor changes once per poll, so its history attributes the whole day to the minute the poll ran. Use the statistic for the Energy dashboard.
- **Water cost is an estimate of usage charges.** Step 2 is worked out per day rather than over the billing period, so it can read a little higher than the bill on uneven usage, and service charges and concessions are left out. See [Water cost](#water-cost).
- **The portal is not an API.** The integration speaks the portal's own web protocol; a change on South East Water's side can stop it working until the integration is updated. The client is isolated in one module to keep such fixes small.

---

## Troubleshooting

| Symptom | What it means | What to do |
|---|---|---|
| **Reauthentication required** card | The portal ended the stored session. | Click *Reconfigure* on the card and enter a new one-time code. Your saved credentials are re-used; only if the password was rejected will it ask for a new one. |
| Setup shows *Could not reach the South East Water portal* | Home Assistant could not connect, or the portal returned a server error. | Check internet access from the HA host and whether [my.southeastwater.com.au](https://my.southeastwater.com.au) loads in a browser. The portal has maintenance windows. |
| Setup, the integration card or a failed poll shows *The South East Water portal is offline. Try again later* | The portal is serving South East Water's offline notice instead of its pages. | Nothing to do: the integration keeps retrying and doesn't ask for a new code while the portal is down. Check [my.southeastwater.com.au](https://my.southeastwater.com.au) in a browser. If the session expired in the meantime, the *Reauthentication required* card appears once the portal is back. |
| Setup shows *The portal did not accept the sign-in but gave no reason* | The portal's login call returned neither a session nor a rejection message. This is not the normal wrong-password response. | Confirm the same details work at my.southeastwater.com.au. Then enable debug logging (below), retry, and open an issue with the `Login gave neither a redirect nor a reason` log line — session IDs in it are masked. |
| Setup shows *Enter a valid email address* | The address is missing an `@` or a domain. | Check for typos or stray characters; the check is deliberately loose. |
| Setup shows *The code was not accepted* | Wrong or expired code. | Codes are six digits and short-lived. Request a new one by going back a step. |
| *Failed setup, will retry* with *You do not have access to the Apex class named 'MysewUsageBillingGraphController'* | The stored session still exists but the portal no longer lets it read usage data. Only a new login fixes this. | Update to v2.2.3 or later, which shows the *Reauthentication required* card for this instead. On older versions, remove the integration and add it again; statistics are kept. |
| Setup shows *The portal responded unexpectedly* | The portal's pages or responses did not match what the integration expects. | Enable debug logging (below), retry, and open an issue with the log excerpt. It usually means the portal changed. |
| Repair issue *needs to be set up again* | A config entry from an earlier integration version was found; it holds no portal session and cannot be migrated. | Delete that entry and add the integration again. Existing statistics are kept. |
| *Daily usage* is `unknown` or the last reading date is several days old | The portal has not published recent days yet, or is returning zeros for them. | Check the portal's *Usage* page for the same days. The next daily poll re-imports the last 30 days automatically; press **Update now** (or call `sew_water.force_import`) to do it now. If this happens every day, set a later **Poll time** in the options. |
| Entities are *unavailable* | The last poll failed (portal down, busy or unreachable). | The coordinator logs the cause once and retries — after 15 minutes if the portal reported it was busy, otherwise at the next scheduled poll. Press **Update now** (or call `sew_water.force_import`) to retry immediately. |
| Energy dashboard shows a big spike on one day | The `Total usage` *sensor* was chosen as the water source instead of the statistic. | Change the water source to `sew_water:water_usage_mains`. |
| History is missing before a certain date | Only 90 days are imported on first setup unless you gave an installation date. | Call `sew_water.import_from_date` with the date you want to start from. |
| **South East Water history import did not finish** repair issue | The background import from your installation date failed after its retries. | It runs again on the next reload or restart; or call `sew_water.import_from_date` with the same date to do it now. |

**Debug logging** — add to `configuration.yaml` and restart, or use *Settings → Devices & Services → South East Water → ⋮ → Enable debug logging*:

```yaml
logger:
  logs:
    custom_components.sew_water: debug
```

Debug output never includes your email, password, cookies or one-time codes. Account identifiers (billing account, meter record ID, meter serial) appear once at startup, masked to their last four characters, so you can verify the right meter was picked. **Diagnostics** (⋮ → *Download diagnostics* on the entry) has the same redactions and is safe to attach to an issue.

---

## Roadmap

- **Yarra Valley Water** — runs on the same Salesforce Experience Cloud backend and the client could be adapted, but it is untested and not included.

Full list in [DESIGN_DOCUMENT.md → Open items](DESIGN_DOCUMENT.md#9-open-items).

---

## Compatibility

| Component | Version |
|---|---|
| Home Assistant | 2025.12 or newer (2026.3 or newer to show the integration's own icon) |
| Python | 3.13 or 3.14 (as shipped with Home Assistant) |
| Runtime dependencies | `aiohttp` (ships with Home Assistant) |
| Utility | South East Water only (mains water) |
| Quality scale | No tier claimed: the portal client is bundled rather than published as a library — see [Home Assistant quality scale](#home-assistant-quality-scale) |

Credentials are stored in the config entry — Home Assistant's private `.storage`, the same place every integration keeps its secrets. They are never logged and are redacted from diagnostics. Because the portal demands a one-time code on every login, the stored password alone cannot open a new session; it only saves you retyping it during re-authentication. Home Assistant backups include this storage, so keep them encrypted.

---

## Home Assistant quality scale

This integration is measured against Home Assistant's [Integration Quality Scale](https://developers.home-assistant.io/docs/core/integration-quality-scale/checklist) — the checklist core integrations are held to, covering setup, entity naming, documentation, typing and test coverage. The rule-by-rule record is in [`quality_scale.yaml`](custom_components/sew_water/quality_scale.yaml).

**This is a self-assessment, not an awarded tier.** The quality scale is a programme for integrations that ship inside Home Assistant Core; a custom integration like this one is not eligible for an official rating. We audit against the published rules anyway, so you can see what has and hasn't been done rather than take "custom integration" on trust.

> [!NOTE]
> **No tier is claimed.** One Bronze rule, `dependency-transparency`, is not met. Home Assistant expects the code that talks to a service to live in a **separate library, published to PyPI** from a public CI pipeline and declared in `manifest.json` `requirements`. Here the portal client is bundled in the integration as [`sew_client.py`](custom_components/sew_water/sew_client.py). Every tier includes Bronze, so with this rule open no tier can be claimed. The same choice leaves the Platinum rule `async-dependency` open; every other applicable rule passes.
>
> Bundling the client is deliberate. The rule exists so Home Assistant Core can version a dependency independently of the integration that uses it; this integration ships as one unit through the Marketplace or HACS, and the client exists for exactly one portal with no other consumer. Splitting it would add a second repository, a second release cadence and a compatibility surface between them, with nothing a user would notice. The client has no Home Assistant imports and its own test suite, so it can be split out later if that changes.

**Bronze — 16 of 17 applicable rules pass; `dependency-transparency` is open (see above).** Setup runs entirely through the UI, `config_flow.py` is fully covered by tests, entities carry unique IDs and take their names from translations, the coordinator lives on `entry.runtime_data`, both actions (`force_import` and `import_from_date`) are registered at startup, and the portal login is exercised before an entry is created and again before setup completes. Three Bronze rules don't apply: `docs-triggers` and `docs-conditions` (this integration provides neither), and `entity-event-setup` (entities read the coordinator and subscribe to nothing else).

**Silver — all 10 rules pass.** The config entry unloads cleanly, every entity goes *unavailable* when a poll fails and comes back when the next one succeeds, the coordinator logs an outage once rather than every cycle, both actions raise a translated error instead of failing silently, `PARALLEL_UPDATES` is declared, and an expired portal session raises `ConfigEntryAuthFailed` so Home Assistant's standard *Reauthentication required* card asks for a new one-time code. Test coverage sits at 99% against the required 95%, which CI enforces.

**Gold — all 18 applicable rules pass.** The meter is a device with a translated name, a diagnostics download (credentials, session cookies and account identifiers, including the meter serial, redacted) is available from the integration page, the wizard can be re-run against an existing entry via **Reconfigure**, entity names, icons and error messages come from translations, the reading-date sensor is a disabled-by-default diagnostic entity, a repair issue is raised for a version 1 entry that cannot be migrated, and the docs carry use cases, examples, troubleshooting and a known-limitations list.

Four Gold rules don't apply, all for the same reason: only one config entry is allowed and it has one meter. `discovery` and `discovery-update-info` assume something on the local network to find, and this is a cloud service; `dynamic-devices` and `stale-devices` assume devices can appear or disappear after setup, and here the only device is created with the entry and removed with it.

**Platinum — two of three rules pass; `async-dependency` is open for the same reason as `dependency-transparency`.** `strict-typing`: `mypy --strict` is clean across the package (checked in CI) and a `py.typed` marker ships with it. `inject-websession`: the client owns no network resources — the config flow and the coordinator each hand it a session created through Home Assistant's `async_create_clientsession`, with a dedicated cookie jar so the portal's session cookies never mix with other integrations'. The bundled client is `aiohttp` throughout with no blocking I/O, which is what `async-dependency` is after, but it is not a separate dependency.

---

## License

Apache License 2.0 — see [LICENSE](LICENSE). Based on the original pyscript implementation by [BJReplay](https://github.com/BJReplay/ha-sew-water).
