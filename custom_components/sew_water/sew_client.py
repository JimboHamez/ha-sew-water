"""Pure-aiohttp client for the South East Water customer portal.

The portal (``my.southeastwater.com.au``) is a Salesforce Experience Cloud site. Every step of the
login, multi-factor authentication and usage-data flow is plain HTTP, so no browser is needed:

1. ``GET /s/login/`` - the page embeds the Aura framework context (``fwuid`` and the loaded-app hash).
2. ``POST /s/sfsites/aura`` with the ``cm_LoginAURA.login`` Apex action - a good login returns a
   ``frontdoor.jsp`` URL, a bad one returns an error string.
3. ``GET`` the frontdoor URL - this sets the Salesforce session cookies and redirects to the MFA
   Visualforce page ``/apex/PortalMFALoginFlow``.
4. ``POST /PortalMFALoginFlow`` twice (RichFaces a4j form posts): once to choose the delivery channel
   and send the code, once to verify it. Each response carries a fresh JSF ViewState that must be
   carried into the next post.
5. ``GET /s/`` - every HTML page load issues a fresh Aura CSRF token in a ``__Host-ERIC_PROD-*``
   cookie; the page names that cookie in its ``eikoocnekot`` bootstrap setting.
6. ``POST /s/sfsites/aura`` with ``ApexActionController.execute`` actions to discover the billing
   account and meter record IDs and to fetch usage. Many single-day usage actions batch into one POST.

This module has no Home Assistant imports so it can be unit-tested offline with ``aioresponses``.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date, timedelta
import html
from html.parser import HTMLParser
from http.cookies import SimpleCookie
import json
import logging
import re
from typing import Any, Final, Literal, NotRequired, TypedDict, cast
from urllib.parse import unquote

import aiohttp
from yarl import URL

_LOGGER = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://my.southeastwater.com.au"

# Field lists for the discovery queries. The portal asks for far more; these are the ones we use.
APEX_USAGE_CLASSNAME = "MysewUsageBillingGraphController"
APEX_USAGE_METHOD = "getUsageData"
# The usage page's own discovery call: billing accounts and meters for the logged-in user in one response.
APEX_DISCOVERY_METHOD = "getBillingAccountsAndMetersForUser"
AURA_APP_COMMUNITY = "siteforce:communityApp"
AURA_APP_LOGIN = "siteforce:loginApp2"
APEX_EXECUTE_DESCRIPTOR = "aura://ApexActionController/ACTION$execute"
AURA_PATH = "/s/sfsites/aura"
FRONTDOOR_PATH = "/secur/frontdoor.jsp"
HOME_PATH = "/s/"
LOGIN_DESCRIPTOR = "apex://cm_LoginAURA/ACTION$login"
LOGIN_PATH = "/s/login/"
MFA_FORM_PATH = "/PortalMFALoginFlow"
MFA_PAGE_PATH = "/apex/PortalMFALoginFlow"

# Every request the client may send or follow a redirect to, as (method, path); paths compare
# case-insensitively. A polling client only loads the home page, which issues the Aura token and
# doubles as the keep-alive, and posts Aura actions. Login and the MFA pages are for setup only.
_POLL_REQUESTS = frozenset({("GET", HOME_PATH.casefold()), ("POST", AURA_PATH.casefold())})
_SETUP_REQUESTS = _POLL_REQUESTS | {
    ("GET", FRONTDOOR_PATH.casefold()),
    ("GET", LOGIN_PATH.casefold()),
    ("GET", MFA_PAGE_PATH.casefold()),
    ("POST", MFA_FORM_PATH.casefold()),
}
# Every Aura action the client may send. Polling only fetches usage. Logging in and the account
# lookup, whose response carries the customer's account records, are for setup only.
_POLL_ACTIONS = frozenset({f"{APEX_USAGE_CLASSNAME}.{APEX_USAGE_METHOD}"})
_DISCOVERY_ACTIONS = _POLL_ACTIONS | {f"{APEX_USAGE_CLASSNAME}.{APEX_DISCOVERY_METHOD}"}
_SETUP_ACTIONS = _DISCOVERY_ACTIONS | {LOGIN_DESCRIPTOR}
# Redirects are followed by the client itself so that every hop is checked against the allowlist.
_MAX_REDIRECTS = 10
_REDIRECT_STATUSES = frozenset({301, 302, 303, 307, 308})

# A property can have a potable (mains) meter and a recycled-water meter. The discovery call carries no
# type field; the portal labels them "Potable meter: S..." and "Recycled meter: R...", so the serial's
# first letter is what tells them apart.
type MeterKind = Literal["mains", "recycled"]
METER_KIND_MAINS: Final = "mains"
METER_KIND_RECYCLED: Final = "recycled"
_RECYCLED_SERIAL_PREFIX = "r"

MFA_CHANNEL_EMAIL = "Email"
MFA_CHANNEL_SMS = "SMS"

# One batched POST covers this many single-day usage actions. 120 was verified to work, but a
# request that runs longer than five seconds counts against Salesforce's org-wide concurrent
# long-running Apex limit (shared by every portal user); 30 actions finish comfortably under that.
USAGE_BATCH_SIZE = 30
# The portal reports hourly readings per day; the client sums them into a daily total.
USAGE_RESOLUTION = "hourly"

# Requests default to the browser user agent the portal was verified against.
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"

_AUTH_PATH_RE = re.compile(r"/login|/secur/|PortalMFALoginFlow|loginflow", re.IGNORECASE)
_AURA_CONTEXT_RE = re.compile(r"/s/sfsites/l/(%7B.+?%7D)/[a-z]+\.js", re.IGNORECASE)
_TOKEN_COOKIE_NAME_RE = re.compile(r'"eikoocnekot"\s*:\s*"([^"]+)"')
_VIEWSTATE_PREFIX = "com.salesforce.visualforce.ViewState"
_META_LOCATION_RE = re.compile(r'<meta\s+name="Location"\s+content="([^"]+)"', re.IGNORECASE)
# ``frontdoor.jsp`` answers 200 with a page whose script performs the redirect; the noscript link
# carries the same URL.
_SCRIPT_REDIRECT_RE = re.compile(r'location\.(?:replace\(|href\s*=\s*)"([^"]+)"', re.IGNORECASE)
_MFA_ERROR_RE = re.compile(
    r"(?:incorrect|invalid|expired|try again|locked|too many|unable|failed)[^<]{0,120}",
    re.IGNORECASE,
)
# Salesforce reports throttling as an Apex error message, not as an HTTP status.
_BUSY_RE = re.compile(r"concurrent requests limit|request limit exceeded|too many requests", re.IGNORECASE)
# A session that still loads the home page can lack access to the portal's Apex classes; only a new
# login restores it (issue #10).
_NO_APEX_ACCESS_RE = re.compile(r"do not have access to the Apex class", re.IGNORECASE)
_FRONTDOOR_MARKER = "frontdoor.jsp"
_SID_RE = re.compile(r"(sid=)[^&\"'\s]+", re.IGNORECASE)
# Aura reports some server-side failures as ``*/{"message": ...}/*ERROR*/`` instead of an envelope.
_AURA_ERROR_RE = re.compile(r"^\s*\*/(\{.*\})/\*ERROR\*/\s*$", re.DOTALL)


class SewError(Exception):
    """Base error for the SEW client."""


class SewConnectionError(SewError):
    """The portal could not be reached or returned a server error."""


class SewBusyError(SewConnectionError):
    """The portal is throttling requests; retry later.

    Attributes:
        retry_after: Seconds the portal asked us to wait, when it said.
    """

    def __init__(self, message: str, retry_after: float | None = None) -> None:
        """Create the error with an optional retry hint."""
        super().__init__(message)
        self.retry_after = retry_after


class SewPortalOfflineError(SewConnectionError):
    """The portal answered with its offline page instead of the page asked for."""


class SewAuthError(SewError):
    """Credentials, the MFA code or the stored session were rejected."""


class SewProtocolError(SewError):
    """The portal responded with something the client does not understand."""


class SewLoginUnexplainedError(SewProtocolError):
    """The portal neither accepted the login nor said why.

    The login action succeeded but returned no redirect and no rejection text, so the client cannot
    tell whether the credentials were wrong or the portal wants something else from this account.
    """


class SewRequestRefusedError(SewProtocolError):
    """The client refused to send a request it does not need.

    A polling client only loads the home page and fetches usage; login, MFA and the account lookup
    need a client created with ``setup=True``. A redirect to any other page or site is refused too,
    which to the caller looks like any other unexpected portal response.
    """


@dataclass(frozen=True)
class AuraContext:
    """Aura framework context embedded in a portal page.

    Attributes:
        app: Aura application descriptor, e.g. ``siteforce:communityApp``.
        fwuid: Framework UID the server expects in every Aura request.
        loaded: Map of loaded application descriptors to their hashes.
    """

    app: str
    fwuid: str
    loaded: dict[str, str]

    def as_payload(self) -> dict[str, Any]:
        """Return the ``aura.context`` form field for an Aura request."""
        return {
            "app": self.app,
            "dn": [],
            "fwuid": self.fwuid,
            "globals": {},
            "loaded": self.loaded,
            "mode": "PROD",
            "uad": True,
        }


@dataclass(frozen=True)
class LoginResult:
    """Outcome of ``async_login``.

    Attributes:
        mfa_required: True when the portal wants a one-time code before the session is usable.
        channels: Delivery channels offered for the code (``Email``, ``SMS``); empty when no MFA.
    """

    mfa_required: bool
    channels: tuple[str, ...]


@dataclass(frozen=True)
class AccountIds:
    """Salesforce record IDs needed for usage queries.

    Attributes:
        billing_account_id: ``Billing_Account__c`` record ID (``a08...``).
        meter_id: ``Meter_Details__c`` record ID (``a1K...``).
        meter_serial: Physical meter serial number when the portal reports it.
        kind: Whether the meter measures mains (potable) or recycled water. Defaults to mains, which is
            how every meter was treated before recycled meters were recognised.
    """

    billing_account_id: str
    meter_id: str
    meter_serial: str | None = None
    kind: MeterKind = METER_KIND_MAINS


@dataclass(frozen=True)
class SewProperty:
    """A billing account on the login whose property has at least one digital meter.

    Attributes:
        billing_account_id: ``Billing_Account__c`` record ID (``a08...``).
        meters: The property's digital meters, mains first and otherwise in the portal's order.
        address: The property's street address for the setup flow's picker, or None when the portal gave
            none. It is personal data: shown to the user once and never stored or logged, so it is left
            out of ``repr`` to keep it out of log lines and tracebacks.
    """

    billing_account_id: str
    meters: tuple[AccountIds, ...]
    address: str | None = field(default=None, repr=False)


@dataclass(frozen=True)
class DailyUsage:
    """Water usage for one calendar day.

    Attributes:
        day: The calendar day the readings belong to.
        litres: Total litres for the day (sum of the hourly readings).
        readings: The hourly readings as reported, when present.
        serial: Meter serial the portal attributed the readings to.
        message: Portal status message, ``Ok`` for a normal day.
        available: False when the portal returned no readings for the day yet.
    """

    day: date
    litres: int
    readings: tuple[int, ...]
    serial: str | None
    message: str | None
    available: bool


class SewCookie(TypedDict):
    """One portal cookie as stored by ``export_cookies`` and read by ``import_cookies``.

    ``export_cookies`` always writes every key. Only ``name`` and ``value`` are required on import, so
    a hand-written or older stored cookie still restores.

    Attributes:
        domain: Cookie domain; a leading dot marks a domain cookie.
        expires: ``Expires`` attribute in HTTP-date form, or None for a session cookie.
        httponly: True when the cookie carries the ``HttpOnly`` flag.
        name: Cookie name.
        path: Cookie path.
        secure: True when the cookie carries the ``Secure`` flag.
        value: Cookie value.
    """

    domain: NotRequired[str]
    expires: NotRequired[str | None]
    httponly: NotRequired[bool]
    name: str
    path: NotRequired[str]
    secure: NotRequired[bool]
    value: str


@dataclass
class _MfaForm:
    """Parsed state of the ``PortalMFALoginFlow`` Visualforce form."""

    form_id: str
    hidden: dict[str, str] = field(default_factory=dict)
    submit_buttons: dict[str, str] = field(default_factory=dict)
    channels: list[str] = field(default_factory=list)
    otp_boxes: list[str] = field(default_factory=list)

    @property
    def viewstate(self) -> dict[str, str]:
        """Return only the JSF ViewState fields, which must be echoed on every post."""
        return {k: v for k, v in self.hidden.items() if k.startswith(_VIEWSTATE_PREFIX)}

    def button_named(self, label: str) -> tuple[str, str] | None:
        """Return the ``(name, value)`` of the submit button whose label matches, if any."""
        for name, value in self.submit_buttons.items():
            if label.lower() in value.lower():
                return name, value
        return None


class _FormParser(HTMLParser):
    """Collect ``<form>`` and ``<input>`` elements from a Visualforce page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.forms: list[tuple[str, str]] = []
        self.inputs: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Record form ids/actions and every input's attributes."""
        attributes = {k: (v or "") for k, v in attrs}
        if tag == "form":
            self.forms.append(
                (
                    attributes.get("id") or attributes.get("name") or "",
                    attributes.get("action", ""),
                )
            )
        elif tag == "input":
            self.inputs.append(attributes)


def _parse_mfa_form(page: str) -> _MfaForm:
    """Parse the MFA page into the fields the next form post needs.

    Args:
        page: HTML (or the a4j XML wrapper around it) of ``PortalMFALoginFlow``.

    Returns:
        The parsed form state.

    Raises:
        SewProtocolError: If the page does not contain the MFA form.
    """
    parser = _FormParser()
    parser.feed(page)
    form_id = next((fid for fid, action in parser.forms if MFA_FORM_PATH in action), None)
    if form_id is None:
        raise SewProtocolError("MFA form not found on page")
    form = _MfaForm(form_id=form_id)
    for inp in parser.inputs:
        name, kind, value = (
            inp.get("name", ""),
            inp.get("type", "text"),
            inp.get("value", ""),
        )
        if not name:
            continue
        if kind == "hidden":
            form.hidden[name] = value
        elif kind == "submit":
            form.submit_buttons[name] = value
        elif kind == "radio" and name == "channel":
            form.channels.append(value)
        elif kind == "text" and name.lower().startswith("otpbox"):
            form.otp_boxes.append(name)
    if not form.viewstate:
        raise SewProtocolError("MFA form has no ViewState")
    return form


def _parse_aura_context(page: str, expected_app: str | None = None) -> AuraContext:
    """Extract the Aura context from a portal page.

    The context is URL-encoded inside ``/s/sfsites/l/{...}/bootstrap.js`` style script URLs.

    Args:
        page: HTML of a portal page.
        expected_app: When given, only a context for this app is accepted.

    Returns:
        The parsed context.

    Raises:
        SewProtocolError: If no usable context is present.
    """
    for match in _AURA_CONTEXT_RE.finditer(page):
        try:
            ctx = json.loads(unquote(match.group(1)))
        except ValueError:
            continue
        fwuid, app, loaded = ctx.get("fwuid"), ctx.get("app"), ctx.get("loaded")
        if not (fwuid and app and isinstance(loaded, dict)):
            continue
        if expected_app and app != expected_app:
            continue
        return AuraContext(app=app, fwuid=fwuid, loaded={str(k): str(v) for k, v in loaded.items()})
    raise SewProtocolError("Aura context not found on page")


def _raise_if_offline(resp: aiohttp.ClientResponse) -> None:
    """Raise if a portal page came back with anything but a 200.

    While it is offline, the portal answers every page with a 404 that redirects to a notice on the main site.

    Raises:
        SewPortalOfflineError: If the status is not 200.
    """
    if resp.status != 200:
        raise SewPortalOfflineError(f"Portal is offline (HTTP {resp.status}) for {resp.url.path}")


def _retry_after_seconds(value: str | None) -> float | None:
    """Parse a ``Retry-After`` header given in seconds; dates are ignored."""
    if value is None:
        return None
    try:
        return max(float(value.strip()), 0.0)
    except ValueError:
        return None


def _unwrap(value: Any) -> Any:
    """Return the Apex result inside an ``ApexActionController`` value, which wraps it one level deeper."""
    if isinstance(value, dict) and "returnValue" in value:
        return value["returnValue"]
    return value


def _records(value: Any) -> list[dict[str, Any]]:
    """Return the record list from an Apex return value, which arrives JSON-encoded as a string."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return []
    if isinstance(value, dict):
        value = value.get("records", [value])
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def _find_frontdoor(node: Any) -> str | None:
    """Return the first string in a JSON structure that looks like a frontdoor URL."""
    if isinstance(node, str):
        return node if _FRONTDOOR_MARKER in node else None
    children = node.values() if isinstance(node, dict) else node if isinstance(node, list) else ()
    for child in children:
        if (found := _find_frontdoor(child)) is not None:
            return found
    return None


def _redact(envelope: dict[str, Any]) -> str:
    """Serialise an Aura envelope for a debug log with session IDs masked."""
    return _SID_RE.sub(r"\1<redacted>", json.dumps(envelope, separators=(",", ":"))[:2000])


def _action_name(action: dict[str, Any]) -> str:
    """Name an Aura action for the allowlist: ``Class.method`` when run through ``ApexActionController``."""
    descriptor = str(action.get("descriptor", ""))
    if descriptor != APEX_EXECUTE_DESCRIPTOR:
        return descriptor
    params = action.get("params") or {}
    return f"{params.get('classname')}.{params.get('method')}"


def meter_kind(serial: str | None) -> MeterKind:
    """Classify a meter from its serial.

    The portal lists recycled-water meters with serials that start with ``R`` and potable (mains)
    meters with serials that start with ``S``; nothing else in the discovery response tells them apart.

    Args:
        serial: The meter serial (the meter record's ``Name``), or None when the portal gave none.

    Returns:
        ``recycled`` for a serial starting with ``R`` (any case), otherwise ``mains``.
    """
    if serial and serial.strip().casefold().startswith(_RECYCLED_SERIAL_PREFIX):
        return METER_KIND_RECYCLED
    return METER_KIND_MAINS


_ADDRESS_BREAK_RE = re.compile(r"<br\s*/?>", re.IGNORECASE)
_ADDRESS_TAG_RE = re.compile(r"<[^>]*>")


def _format_address(raw: Any) -> str | None:
    """Turn the portal's ``Property_Address__c`` (lines joined by ``<br>``) into one display line.

    Args:
        raw: The field's value as the portal sent it.

    Returns:
        The address with its lines joined by commas, or None when there is nothing to show.
    """
    if not isinstance(raw, str):
        return None
    text = _ADDRESS_TAG_RE.sub("", _ADDRESS_BREAK_RE.sub("\n", raw))
    lines = [" ".join(html.unescape(line).split()) for line in text.splitlines()]
    return ", ".join(line for line in lines if line) or None


def mask_identifier(value: str | None) -> str:
    """Mask an account identifier for a log line, keeping only its last four characters.

    Debug logs end up in public issue reports, and record IDs and meter serials identify the account.

    Args:
        value: The identifier, or None when the portal did not report one.

    Returns:
        ``***`` followed by the last four characters, ``***`` for a short value, or ``none``.
    """
    if not value:
        return "none"
    return f"***{value[-4:]}" if len(value) > 8 else "***"


class SewClient:
    """Async client for the South East Water portal.

    The client owns no network resources; pass an ``aiohttp.ClientSession`` whose cookie jar will
    hold the portal session. Persist the jar between runs with ``export_cookies`` / ``import_cookies``
    so that MFA is only needed when the session finally expires.

    Every request is checked against an allowlist before it is sent, and so is every redirect the
    portal answers with. A polling client can only load the home page and fetch usage, so the
    integration's day-to-day use of a session never reaches the portal's account or billing pages.
    """

    def __init__(
        self,
        session: aiohttp.ClientSession,
        base_url: str = DEFAULT_BASE_URL,
        *,
        setup: bool = False,
        discovery: bool = False,
    ) -> None:
        """Create a client.

        Args:
            session: HTTP session; its cookie jar carries the portal login.
            base_url: Portal origin, without a trailing slash.
            setup: Also allow the login, MFA and account-lookup requests that setting up or
                re-authenticating needs. A client that only polls leaves this False.
            discovery: Also allow the account lookup, but none of the login or MFA requests. For a
                one-off lookup with an existing session, such as upgrading an older config entry.
        """
        self._session = session
        self._base = URL(base_url.rstrip("/"))
        self._setup = setup
        self._discovery = discovery
        self._context: AuraContext | None = None
        self._token: str | None = None
        self._mfa_form: _MfaForm | None = None

    @property
    def session(self) -> aiohttp.ClientSession:
        """The HTTP session whose cookie jar carries the portal login."""
        return self._session

    # ------------------------------------------------------------------ helpers

    def _url(self, path: str) -> URL:
        """Build an absolute portal URL."""
        return self._base.with_path(path, keep_query=False)

    def _check_request(self, method: str, url: URL, *, redirect: bool = False) -> None:
        """Refuse a request, or a redirect to follow, that is not on this client's allowlist.

        Raises:
            SewAuthError: If the portal redirects to a login page this client does not load, as it
                does for an expired session.
            SewRequestRefusedError: If the request is not one this client needs.
        """
        allowed = _SETUP_REQUESTS if self._setup else _POLL_REQUESTS
        same_site = url.is_absolute() and url.origin() == self._base.origin()
        if same_site and (method, url.path.casefold()) in allowed:
            return
        if redirect and same_site and _AUTH_PATH_RE.search(url.path):
            raise SewAuthError("Portal session is no longer valid")
        # The query is left out because the frontdoor URL carries the session ID.
        kind = "redirect" if redirect else "request"
        raise SewRequestRefusedError(f"Refused {kind} to {method} {url.host}{url.path}")

    def _check_actions(self, actions: list[dict[str, Any]]) -> None:
        """Refuse Aura actions that are not on this client's allowlist.

        Raises:
            SewRequestRefusedError: If any action is not one this client needs.
        """
        if self._setup:
            allowed = _SETUP_ACTIONS
        elif self._discovery:
            allowed = _DISCOVERY_ACTIONS
        else:
            allowed = _POLL_ACTIONS
        for action in actions:
            if (name := _action_name(action)) not in allowed:
                raise SewRequestRefusedError(f"Refused Aura action {name}")

    async def _request(self, method: str, url: URL | str, **kwargs: Any) -> tuple[aiohttp.ClientResponse, str]:
        """Perform a request, following allowed redirects, and return the response with its body text.

        Raises:
            SewAuthError: If a redirect lands on a login page this client does not load.
            SewConnectionError: On network failure, a 5xx response or a redirect loop.
            SewRequestRefusedError: If the request or a redirect is not on the allowlist.
        """
        headers = {"User-Agent": USER_AGENT, **kwargs.pop("headers", {})}
        url = URL(url)
        self._check_request(method, url)
        try:
            for _ in range(_MAX_REDIRECTS + 1):
                async with self._session.request(method, url, headers=headers, allow_redirects=False, **kwargs) as resp:
                    location = resp.headers.get("Location") if resp.status in _REDIRECT_STATUSES else None
                    if location is None:
                        text = await resp.text()
                        if resp.status in (429, 503):
                            raise SewBusyError(
                                f"Portal is busy (HTTP {resp.status}) for {resp.url.path}",
                                retry_after=_retry_after_seconds(resp.headers.get("Retry-After")),
                            )
                        if resp.status >= 500:
                            raise SewConnectionError(f"Portal returned HTTP {resp.status} for {resp.url.path}")
                        return resp, text
                target = url.join(URL(location))
                if resp.status not in (307, 308):
                    # Like a browser, a 301, 302 or 303 is followed with a GET and no body.
                    method = "GET"
                    kwargs.pop("data", None)
                self._check_request(method, target, redirect=True)
                _LOGGER.debug("Following a redirect from %s to %s", url.path, target.path)
                url = target
        except aiohttp.ClientError as err:
            # Some aiohttp errors quote the full URL, and the frontdoor URL carries the session ID.
            detail = _SID_RE.sub(r"\1<redacted>", str(err))
            raise SewConnectionError(f"Request to portal failed: {detail}") from err
        # aiohttp reports a redirect loop as a connection error, so a retry follows rather than a reauth.
        raise SewConnectionError(f"Portal redirected more than {_MAX_REDIRECTS} times")

    async def _aura(
        self,
        actions: list[dict[str, Any]],
        context: AuraContext,
        token: str | None,
        page_uri: str,
        *,
        resync: bool = True,
    ) -> list[dict[str, Any]]:
        """Send one Aura message and return its list of action results.

        See ``_aura_envelope`` for the arguments and errors.
        """
        envelope = await self._aura_envelope(actions, context, token, page_uri, resync=resync)
        return cast(list[dict[str, Any]], envelope["actions"])

    async def _aura_envelope(
        self,
        actions: list[dict[str, Any]],
        context: AuraContext,
        token: str | None,
        page_uri: str,
        *,
        resync: bool = True,
    ) -> dict[str, Any]:
        """Send one Aura message and return the whole response envelope.

        Args:
            actions: Fully formed action objects (``descriptor``, ``params``...). IDs are assigned here.
            context: Aura context to send.
            token: Aura CSRF token; ``None`` for anonymous (login page) calls.
            page_uri: Value for ``aura.pageURI``.
            resync: When the portal reports the framework context is stale (after a Salesforce
                release), reload the home page for a fresh one and retry once.

        Raises:
            SewAuthError: If the session is invalid.
            SewBusyError: If the portal is throttling.
            SewProtocolError: If the response is not an Aura envelope.
            SewRequestRefusedError: If an action is not on this client's allowlist.
        """
        self._check_actions(actions)
        message = {"actions": [{"id": f"{i + 1};a", **action} for i, action in enumerate(actions)]}
        data = {
            "aura.context": json.dumps(context.as_payload(), separators=(",", ":")),
            "aura.pageURI": page_uri,
            "aura.token": token if token is not None else "null",
            "message": json.dumps(message, separators=(",", ":")),
        }
        # The query string only labels the request in server logs; it mirrors what the browser sends.
        labels = {a["descriptor"].rsplit("$", 1)[-1]: "1" for a in actions}
        url = self._url(AURA_PATH).with_query({"r": str(len(actions)), **labels})
        headers = {
            "Origin": str(self._base),
            "Referer": str(self._url(page_uri)),
            "X-SFDC-Page-Scope-Id": "",
        }
        resp, text = await self._request("POST", url, data=data, headers=headers)
        if resp.status == 401 or _AUTH_PATH_RE.search(resp.url.path):
            raise SewAuthError("Portal session is no longer valid")
        try:
            envelope = json.loads(text)
        except ValueError as err:
            raise self._aura_error(text) from err
        if envelope.get("exceptionEvent"):
            descriptor = str(envelope.get("event", {}).get("descriptor", ""))
            detail = str(envelope.get("message") or "")
            if "invalidSession" in descriptor:
                raise SewAuthError(f"Aura rejected the session ({descriptor})")
            if "clientOutOfSync" in descriptor:
                if not resync or token is None:
                    raise SewProtocolError("Aura framework context is out of sync")
                _LOGGER.debug("Aura context out of sync; reloading the home page")
                if not await self._load_home():
                    raise SewAuthError("Portal session is no longer valid")
                assert self._context is not None and self._token is not None
                return await self._aura_envelope(actions, self._context, self._token, page_uri, resync=False)
            if _BUSY_RE.search(detail):
                raise SewBusyError(f"Portal is throttling requests: {detail}")
            raise SewProtocolError(f"Aura exception event: {descriptor or detail}")
        results = envelope.get("actions")
        if not isinstance(results, list) or len(results) != len(actions):
            # The context block is long and would push any events past the redaction's length cap.
            context_block = envelope.get("context")
            _LOGGER.debug(
                "Aura envelope keys=%s actions=%s expected=%d app=%s; body without context: %s",
                sorted(envelope),
                len(results) if isinstance(results, list) else type(results).__name__,
                len(actions),
                context_block.get("app") if isinstance(context_block, dict) else None,
                _redact({k: v for k, v in envelope.items() if k != "context"}),
            )
            if results == []:
                # Aura drops an apex:// action it cannot run (unknown method, no access) without a reason.
                raise SewProtocolError("Aura response has no action results and no error")
            raise SewProtocolError("Aura response has an unexpected number of actions")
        return cast(dict[str, Any], envelope)

    @staticmethod
    def _aura_error(text: str) -> SewError:
        """Build the error for an Aura response body that is not a JSON envelope."""
        match = _AURA_ERROR_RE.match(text)
        if match is None:
            _LOGGER.debug("Aura response is not JSON: %s", _SID_RE.sub(r"\1<redacted>", text[:500]))
            return SewProtocolError("Aura response is not JSON")
        try:
            detail = str(json.loads(match.group(1)).get("message") or "")
        except (AttributeError, ValueError):
            detail = ""
        if _BUSY_RE.search(detail):
            return SewBusyError(f"Portal is throttling requests: {detail}")
        return SewProtocolError(f"Aura error: {detail or 'no message'}")

    @staticmethod
    def _action_value(result: dict[str, Any]) -> Any:
        """Return an action's return value or raise on an error state."""
        if result.get("state") != "SUCCESS":
            errors = result.get("error") or []
            message = errors[0].get("message") if errors and isinstance(errors[0], dict) else result.get("state")
            if _BUSY_RE.search(str(message)):
                raise SewBusyError(f"Portal is throttling requests: {message}")
            if _NO_APEX_ACCESS_RE.search(str(message)):
                raise SewAuthError(f"Portal session lacks access: {message}")
            raise SewProtocolError(f"Aura action failed: {message}")
        return result.get("returnValue")

    async def _load_home(self) -> bool:
        """Load ``/s/`` and refresh the Aura context and token from it.

        Returns:
            True when the page is the logged-in home page, False when it bounced to authentication or
            carries no token.

        Raises:
            SewPortalOfflineError: If the portal serves its offline page.
        """
        try:
            resp, page = await self._request("GET", self._url(HOME_PATH))
        except SewAuthError:
            # A polling client stops at the redirect to the login page instead of loading it.
            self._token = None
            return False
        return self._absorb_home(resp, page)

    def _absorb_home(self, resp: aiohttp.ClientResponse, page: str) -> bool:
        """Take the Aura token and context from a response that should be the home page.

        Returns:
            True when the response is the logged-in home page, False when it is an authentication page or
            carries no token.

        Raises:
            SewPortalOfflineError: If the portal serves its offline page.
            SewProtocolError: If the page issues a token but has no Aura context.
        """
        if _AUTH_PATH_RE.search(resp.url.path):
            self._token = None
            return False
        _raise_if_offline(resp)
        cookie_name = _TOKEN_COOKIE_NAME_RE.search(page)
        token_cookie = resp.cookies.get(cookie_name.group(1)) if cookie_name else None
        source = "named"
        if token_cookie is None:
            # Fall back to any ERIC token cookie issued by this response.
            token_cookie = next((c for n, c in resp.cookies.items() if n.startswith("__Host-ERIC")), None)
            source = "fallback"
        if token_cookie is None:
            # A logged-out session gets a 200 whose script sends a browser on to the login page.
            self._token = None
            return False
        self._token = token_cookie.value
        self._context = _parse_aura_context(page, AURA_APP_COMMUNITY)
        _LOGGER.debug("Home page loaded from %s; the %s cookie supplied the Aura token", resp.url.path, source)
        return True

    async def _ensure_home(self) -> tuple[AuraContext, str]:
        """Return a valid (context, token) pair, loading the home page if needed.

        Raises:
            SewAuthError: If the session is not logged in.
        """
        if self._token is None or self._context is None:
            if not await self._load_home():
                raise SewAuthError("Not logged in")
        assert self._context is not None and self._token is not None
        return self._context, self._token

    # -------------------------------------------------------------------- login

    async def async_login(self, username: str, password: str) -> LoginResult:
        """Submit credentials and advance to the MFA step.

        Args:
            username: Portal login email.
            password: Portal password.

        Returns:
            Whether MFA is required and which channels are offered.

        Raises:
            SewAuthError: If the credentials are rejected.
            SewConnectionError: If the portal is unreachable.
            SewProtocolError: If the portal's responses do not match the known flow.
        """
        self._token = None
        self._context = None
        self._mfa_form = None
        resp, login_page = await self._request("GET", self._url(LOGIN_PATH))
        _raise_if_offline(resp)
        login_ctx = _parse_aura_context(login_page, AURA_APP_LOGIN)
        action = {
            "callingDescriptor": "UNKNOWN",
            "descriptor": LOGIN_DESCRIPTOR,
            "params": {"password": password, "startUrl": "/", "username": username},
        }
        envelope = await self._aura_envelope([action], login_ctx, None, LOGIN_PATH)
        (result,) = envelope["actions"]
        value = self._action_value(result)
        # The controller normally returns the frontdoor URL as the action's value; fall back to a
        # redirect carried elsewhere in the envelope (``aura.redirect`` puts it in an event).
        redirect = value if isinstance(value, str) and _FRONTDOOR_MARKER in value else _find_frontdoor(envelope)
        if redirect is None:
            if isinstance(value, str) and value:
                _LOGGER.debug("Login rejected: %s", value)
                raise SewAuthError(value)
            _LOGGER.debug("Login gave neither a redirect nor a reason; response: %s", _redact(envelope))
            raise SewLoginUnexplainedError("The portal returned no login redirect and no rejection message")
        frontdoor = URL(redirect)
        if not frontdoor.is_absolute():
            frontdoor = self._base.join(frontdoor)
        resp, page = await self._request("GET", frontdoor)
        if (scripted := _SCRIPT_REDIRECT_RE.search(page)) and _FRONTDOOR_MARKER in resp.url.path:
            # The session cookies are set by this response; the page itself only redirects.
            _LOGGER.debug("Following the frontdoor script redirect")
            resp, page = await self._request("GET", self._base.join(URL(scripted.group(1))))
        if MFA_PAGE_PATH.lower() in resp.url.path.lower() or MFA_FORM_PATH in page:
            self._mfa_form = _parse_mfa_form(page)
            return LoginResult(mfa_required=True, channels=tuple(self._mfa_form.channels))
        if resp.url.path == HOME_PATH and self._absorb_home(resp, page):
            return LoginResult(mfa_required=False, channels=())
        raise SewProtocolError(f"Unexpected page after login: {resp.url.path}")

    async def async_request_code(self, channel: str) -> None:
        """Ask the portal to send a one-time code.

        Args:
            channel: One of the channels returned by ``async_login`` (``Email`` or ``SMS``).

        Raises:
            SewProtocolError: If called before ``async_login`` or the portal did not show the code form.
        """
        form = self._mfa_form
        if form is None:
            raise SewProtocolError("Call async_login before requesting a code")
        if channel not in form.channels:
            raise SewProtocolError(f"Unknown MFA channel {channel!r}; portal offers {form.channels}")
        button = form.button_named("send")
        if button is None:
            raise SewProtocolError("Send-code button not found on MFA form")
        data = {
            "AJAXREQUEST": "_viewRoot",
            form.form_id: form.form_id,
            "channel": channel,
            f"{form.form_id}:channelRadio": channel,
            **form.viewstate,
            button[0]: button[1],
        }
        page = await self._post_mfa(data)
        new_form = _parse_mfa_form(page)
        if not new_form.otp_boxes:
            raise SewProtocolError("Portal did not show the code entry form")
        self._mfa_form = new_form

    async def async_submit_code(self, code: str) -> None:
        """Verify the one-time code and complete the login.

        Args:
            code: The digits the user received.

        Raises:
            SewAuthError: If the portal rejects the code.
            SewProtocolError: If called out of order or the portal responds unexpectedly.
        """
        form = self._mfa_form
        if form is None or not form.otp_boxes:
            raise SewProtocolError("Call async_request_code before submitting a code")
        digits = re.sub(r"\D", "", code)
        if len(digits) != len(form.otp_boxes):
            raise SewAuthError(f"Code must be {len(form.otp_boxes)} digits")
        button = form.button_named("verify")
        if button is None:
            raise SewProtocolError("Verify button not found on MFA form")
        data = {
            "AJAXREQUEST": "_viewRoot",
            form.form_id: form.form_id,
            f"{form.form_id}:otpHidden": digits,
            **dict(zip(form.otp_boxes, digits, strict=True)),
            **form.viewstate,
            button[0]: button[1],
        }
        resp, page = await self._request("POST", self._url(MFA_FORM_PATH), data=data, headers=self._mfa_headers())
        meta_location = _META_LOCATION_RE.search(page)
        redirected = resp.headers.get("Location") or (meta_location.group(1) if meta_location else None)
        if not redirected and "otpbox" in page.lower():
            error = _MFA_ERROR_RE.search(re.sub(r"<[^>]+>", " ", page))
            self._mfa_form = _parse_mfa_form(page)
            raise SewAuthError(error.group(0).strip() if error else "Code rejected")
        self._mfa_form = None
        _LOGGER.debug("Code accepted; the portal pointed to %s", URL(redirected).path if redirected else "no page")
        if not await self._load_home():
            raise SewAuthError("Portal did not accept the code")

    def _mfa_headers(self) -> dict[str, str]:
        """Headers the a4j form posts expect."""
        return {
            "Accept": "*/*",
            "Origin": str(self._base),
            "Referer": str(self._url(MFA_PAGE_PATH).with_query(retURL="/")),
        }

    async def _post_mfa(self, data: dict[str, str]) -> str:
        """Post the MFA form and return the page the portal sent back."""
        resp, page = await self._request("POST", self._url(MFA_FORM_PATH), data=data, headers=self._mfa_headers())
        if resp.status != 200:
            raise SewProtocolError(f"MFA form post returned HTTP {resp.status}")
        return page

    # ------------------------------------------------------------------ session

    def export_cookies(self) -> list[SewCookie]:
        """Serialise the portal cookies so the session can be restored later.

        Returns:
            A JSON-serialisable list, one entry per cookie.
        """
        host = self._base.host or ""
        cookies: list[SewCookie] = []
        for morsel in self._session.cookie_jar:
            domain = morsel["domain"] or host
            if not (domain.lstrip(".") == host or host.endswith(domain.lstrip("."))):
                continue
            cookies.append(
                {
                    "domain": domain,
                    "expires": morsel["expires"] or None,
                    "httponly": bool(morsel["httponly"]),
                    "name": morsel.key,
                    "path": morsel["path"] or "/",
                    "secure": bool(morsel["secure"]),
                    "value": morsel.value,
                }
            )
        return cookies

    def import_cookies(self, cookies: list[SewCookie]) -> None:
        """Restore cookies previously produced by ``export_cookies``.

        Args:
            cookies: The serialised cookie list.
        """
        self._token = None
        self._context = None
        for cookie in cookies:
            domain = str(cookie.get("domain") or self._base.host or "")
            origin = URL.build(
                scheme="https",
                host=domain.lstrip("."),
                path=str(cookie.get("path") or "/"),
            )
            morsel: SimpleCookie = SimpleCookie()
            morsel[cookie["name"]] = cookie["value"]
            item = morsel[cookie["name"]]
            item["path"] = str(cookie.get("path") or "/")
            if domain.startswith("."):
                item["domain"] = domain
            if cookie.get("secure"):
                item["secure"] = True
            if cookie.get("httponly"):
                item["httponly"] = True
            if cookie.get("expires"):
                item["expires"] = str(cookie["expires"])
            self._session.cookie_jar.update_cookies(morsel, origin)

    async def async_is_alive(self) -> bool:
        """Check whether the current cookies still represent a logged-in session.

        Returns:
            True if the portal home page loads with a fresh Aura token, False if it bounces to a login page
            or carries no token.

        Raises:
            SewConnectionError: If the portal cannot be reached, is busy or is offline.
            SewProtocolError: If the portal answers with some other page; that says nothing about the
                session, so it must not start a reauth.
        """
        return await self._load_home()

    # --------------------------------------------------------------------- data

    async def async_list_properties(self) -> list[SewProperty]:
        """List the billing accounts on the login whose property has a digital meter.

        Mirrors the usage page's own start-up call, ``getBillingAccountsAndMetersForUser``, which returns
        the user's billing accounts and the meters on their properties. A login can hold several accounts,
        for example a home and an investment property, and the portal's order says nothing about which
        one the user pays usage for. A property can have a mains (potable) meter and a recycled-water
        meter, which the portal may list in either order.

        Returns:
            One entry per account with a digital meter, in the portal's order, each with its meters
            mains first.

        Raises:
            SewAuthError: If not logged in.
            SewProtocolError: If no account with a digital meter can be found.
        """
        context, token = await self._ensure_home()
        action = self._apex_action(APEX_USAGE_CLASSNAME, APEX_DISCOVERY_METHOD)
        (result,) = await self._aura([action], context, token, HOME_PATH)
        value = _unwrap(self._action_value(result))
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except ValueError:
                value = None
        if not isinstance(value, dict):
            raise SewProtocolError(f"Unexpected {APEX_DISCOVERY_METHOD} response: {type(value).__name__}")
        accounts = [a for a in _records(value.get("billingAccounts")) if isinstance(a.get("Id"), str)]
        if not accounts:
            raise SewProtocolError("No billing account found for this login")
        meters = [
            m
            for m in _records(value.get("meters"))
            if isinstance(m.get("Id"), str) and m.get("Is_Digital__c") is True and m.get("Property__c")
        ]
        properties: list[SewProperty] = []
        seen: set[str] = set()
        for account in accounts:
            if account["Id"] in seen:
                continue
            seen.add(account["Id"])
            found = [
                AccountIds(
                    billing_account_id=account["Id"],
                    meter_id=str(meter["Id"]),
                    meter_serial=str(meter["Name"]) if meter.get("Name") else None,
                    kind=meter_kind(meter.get("Name")),
                )
                for meter in meters
                if meter["Property__c"] == account.get("Property__c")
            ]
            if not found:
                continue
            # A stable sort, so meters of the same kind keep the portal's order.
            found.sort(key=lambda ids: ids.kind != METER_KIND_MAINS)
            if len(found) == 1 and found[0].kind != METER_KIND_MAINS:
                # The serial prefix only tells two meters on one property apart. A lone meter stays the mains
                # meter, as every earlier version treated it, so a mains serial that happens to start with R
                # cannot move an existing installation's history to the recycled statistic.
                found[0] = replace(found[0], kind=METER_KIND_MAINS)
            properties.append(
                SewProperty(
                    billing_account_id=account["Id"],
                    meters=tuple(found),
                    address=_format_address(account.get("Property_Address__c")),
                )
            )
        if not properties:
            raise SewProtocolError(f"No digital meter found for the {len(accounts)} billing account(s) on this login")
        # Identifiers stay out of the info line and addresses out of every line; the debug line lists the
        # serials masked so the meters can be checked.
        _LOGGER.debug(
            "Found %d billing account(s) with a digital meter; meter serials: %s",
            len(properties),
            [[f"{mask_identifier(ids.meter_serial)} ({ids.kind})" for ids in prop.meters] for prop in properties],
        )
        return properties

    async def async_discover_meters(self, billing_account_id: str | None = None) -> list[AccountIds]:
        """Find every digital meter on one billing account.

        Args:
            billing_account_id: The account to read, as chosen at setup. None takes the first account
                with a digital meter that the portal lists.

        Returns:
            The IDs of each digital meter on that account, mains meters first and otherwise in the
            portal's order, each with its ``kind``.

        Raises:
            SewAuthError: If not logged in.
            SewProtocolError: If no account with a digital meter can be found, or the given account is
                not on this login or has no digital meter.
        """
        properties = await self.async_list_properties()
        if billing_account_id is None:
            chosen = properties[0]
            if len(properties) > 1:
                _LOGGER.info(
                    "Found %d billing accounts with a digital meter; using the first the portal lists",
                    len(properties),
                )
        else:
            stored = next((p for p in properties if p.billing_account_id == billing_account_id), None)
            if stored is None:
                raise SewProtocolError("The configured billing account has no digital meter on this login")
            chosen = stored
        return list(chosen.meters)

    async def async_discover_ids(self) -> AccountIds:
        """Find the billing account and mains meter record IDs for the logged-in customer.

        Uses ``async_discover_meters`` and returns its first meter: the mains meter when the property has
        one, otherwise the first digital meter the portal lists.

        Returns:
            The IDs required by ``async_fetch_usage``.

        Raises:
            SewAuthError: If not logged in.
            SewProtocolError: If the IDs cannot be found.
        """
        meters = await self.async_discover_meters()
        ids = meters[0]
        if ids.kind != METER_KIND_MAINS:
            _LOGGER.info("No mains meter found on the billing account; using the %s meter", ids.kind)
        return ids

    @staticmethod
    def _apex_action(classname: str, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """Build an ``ApexActionController`` action the way the portal's Lightning components send it."""
        action_params: dict[str, Any] = {
            "cacheable": False,
            "classname": classname,
            "isContinuation": False,
            "method": method,
            "namespace": "",
        }
        if params is not None:
            action_params["params"] = params
        return {
            "callingDescriptor": "UNKNOWN",
            "descriptor": APEX_EXECUTE_DESCRIPTOR,
            "params": action_params,
        }

    async def async_fetch_usage(self, ids: AccountIds, date_from: date, date_to: date) -> list[DailyUsage]:
        """Fetch daily water usage for an inclusive date range.

        One Aura action per day is batched into POSTs of ``USAGE_BATCH_SIZE`` actions.

        Args:
            ids: Record IDs from ``async_discover_ids``.
            date_from: First day, inclusive.
            date_to: Last day, inclusive.

        Returns:
            One entry per day in the range, in chronological order.

        Raises:
            SewAuthError: If the session is invalid.
            SewProtocolError: If the portal returns malformed data.
        """
        if date_to < date_from:
            raise ValueError("date_to must not be before date_from")
        context, token = await self._ensure_home()
        days = [date_from + timedelta(days=n) for n in range((date_to - date_from).days + 1)]
        usage: list[DailyUsage] = []
        for start in range(0, len(days), USAGE_BATCH_SIZE):
            chunk = days[start : start + USAGE_BATCH_SIZE]
            actions = [self._usage_action(ids, day) for day in chunk]
            results = await self._aura(actions, context, token, HOME_PATH)
            for day, result in zip(chunk, results, strict=True):
                usage.append(self._parse_usage(day, self._action_value(result)))
        return usage

    @classmethod
    def _usage_action(cls, ids: AccountIds, day: date) -> dict[str, Any]:
        """Build the ``getUsageData`` action for one day."""
        return cls._apex_action(
            APEX_USAGE_CLASSNAME,
            APEX_USAGE_METHOD,
            {
                "baId": ids.billing_account_id,
                "dateFrom": day.isoformat(),
                "dateTo": day.isoformat(),
                "meterId": ids.meter_id,
                "resolution": USAGE_RESOLUTION,
            },
        )

    @staticmethod
    def _parse_usage(day: date, value: Any) -> DailyUsage:
        """Turn one ``getUsageData`` return value into a ``DailyUsage``."""
        value = _unwrap(value)
        entry: dict[str, Any] | None = None
        if isinstance(value, list):
            entry = next((e for e in value if isinstance(e, dict)), None)
        elif isinstance(value, dict):
            entry = value
        if entry is None:
            return DailyUsage(
                day=day,
                litres=0,
                readings=(),
                serial=None,
                message=None,
                available=False,
            )
        raw_readings = entry.get("readings") or []
        if not isinstance(raw_readings, list):
            raise SewProtocolError(f"Unexpected readings for {day}: {raw_readings!r}")
        readings = tuple(int(round(float(r or 0))) for r in raw_readings)
        return DailyUsage(
            day=day,
            litres=sum(readings),
            readings=readings,
            serial=entry.get("serialNo"),
            message=entry.get("message"),
            available=bool(readings) and entry.get("status", 200) == 200,
        )
