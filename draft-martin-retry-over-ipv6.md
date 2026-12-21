%%%
title = "HTTP Signaling of Planned IPv4 Unavailability"
abbrev = "retry-over-ipv6"
ipr = "trust200902"
area = "art"
workgroup = "HTTP Working Group"
keyword = ["IPv6", "IPv4", "HTTP", "retry", "dual-stack", "Happy Eyeballs"]
consensus = true

date = 2026-12-14

[seriesInfo]
name = "Internet-Draft"
value = "draft-martin-retry-over-ipv6-07"
# Intended RFC category (mmark → rfc@category="std"). Do not set stream here:
# seriesInfo@stream is deprecated, and Datatracker has no stream yet for this
# individual I-D (fix-mmark-xml strips rfc@submissionType for the same reason).
status = "standard"

[[author]]
initials = "F."
surname = "Martin"
fullname = "Franck Martin"
organization = "Peachymango.org"
  [author.address]
  email = "franck@peachymango.org"
%%%

.# Abstract

As operators transition services to IPv6-only, planned IPv4 outages help identify
remaining dependencies before permanent decommission. Such outages must be
measurable, reversible, and understandable to end users. This document defines
HTTP signaling for an intentional, often time-bounded IPv4 outage: the existing
`503 Service Unavailable` status code together with the mandatory
`Retry-Over-IPv6` response header field (and optional related fields) that
instruct aware clients to retry over IPv6 after closing the IPv4 connection, and
allow clients to mark the IPv6 retry (with an optional correlation token) so
operators can join that attempt with the resulting status and distinguish soft
failures from hard failures in centralized logs. Machine-readable response bodies MAY use Problem Details
(RFC 9457) with a registered problem type URI. The mechanism supports staged
enterprise rollouts, internal HTTP services, and permanent IPv6-only migration;
coordinated public events (for example, 6/6 drills) remain possible with advance
notice. The primary intended deployment is operator-controlled environments
where provider and users share operational responsibility. Legacy clients that
do not implement this specification treat the response as ordinary service
unavailability and MAY use the response body for human-readable guidance.

.# About This Document

This note is to be removed before publishing as an RFC.

The latest revision of this draft can be found at
https://github.com/franckhlmartin/ietf-draft-retry-over-ipv6/.
An HTML editor's copy is at
https://franckhlmartin.github.io/ietf-draft-retry-over-ipv6/draft-martin-retry-over-ipv6.html.
Status information for this document may be found at
https://datatracker.ietf.org/doc/draft-martin-retry-over-ipv6/.

Discussion of this document takes place primarily on the v6ops Working Group
mailing list (mailto:v6ops@ietf.org), which is archived at
https://mailarchive.ietf.org/arch/browse/v6ops/. Subscribe at
https://www.ietf.org/mailman/listinfo/v6ops/. Expert input is also sought from 
the HTTP Working Group (httpbis).

Source for this draft and an issue tracker can be found at
https://github.com/franckhlmartin/ietf-draft-retry-over-ipv6.

Since `-06`, this document no longer proposes a new HTTP status code. Planned
IPv4 unavailability is signaled with `503 Service Unavailable` and
`Retry-Over-IPv6: ?1`. Earlier revisions used a provisional `5NN` / `566`
stand-in; that approach is discussed only as a design alternative.

{mainmatter}

# Introduction

## Why Planned IPv4 Outages

IPv6 deployment has been validated through coordinated industry events. On
World IPv6 Day (8 June 2011), major content providers enabled IPv6 for 24 hours
to measure brokenness in clients, networks, and middleboxes
[@?WORLD-IPV6-DAY]. World IPv6 Launch (6 June 2012) moved many of those sites
to permanently enabled IPv6 [@?WORLD-IPV6-LAUNCH]. Some participants retained
IPv6; others reverted toward IPv4-only operation until a later 6/6 commitment.
These events tested enabling IPv6; the inverse problem --- identifying what still
breaks when IPv4 is intentionally unavailable --- remains under-specified at the
application layer.

Operators have adopted time-bounded **planned IPv4 outages** as a complement:
deliberately making IPv4 service unavailable for minutes, hours, or days to
expose software, protocol, and operational gaps before irreversible
decommissioning. The IETF meeting network ran an early example at IETF 71
(Philadelphia, March 2008): an IPv6-only wireless network was available
throughout the week, and IPv4 on the main meeting network was disabled for
roughly one hour during the Wednesday plenary on 12 March 2008 so attendees
could use IPv6-only Internet access and surface client stacks, applications,
and services that still depended on IPv4 [@?IETF71-IPV4-OUTAGE].

Governments are publishing IPv6 transition policies with varying specificity.
The Czech Republic approved a plan for state administration services to stop
providing IPv4 on **6 June 2032** (6/6/2032) [@?KONEC-IPV4-CZ] --- one of the
few published fixed IPv4 end dates. Other governments set phased milestones or
adoption requirements rather than a single shutdown date. The United States
Office of Management and Budget Memorandum M-21-07 [@?OMB-M-21-07] requires
federal agencies to operate at least 20%, 50%, and 80% of IP-enabled assets in
IPv6-only environments by the end of fiscal years 2023, 2024, and 2025
respectively, with strategic intent to phase out IPv4. The Netherlands places
IPv6 on the mandatory "use-or-explain" list for public-sector procurement
[@?NL-FS-IPV6]. Washington State policy EA-04 [@?WA-EA-04] requires state
agencies to migrate infrastructure and applications to IPv6 as IPv4 becomes
unsupported. Such mandates are frequently declared yet only partially met; a
contributing factor may be the absence of standardized, reversible transition
mechanisms at the application layer, which this document aims to address.
Operators facing such deadlines need staged transition mechanisms
--- including time-bounded planned outages, clear user messaging, and measurable
HTTP-layer signals --- long before the final cutover date.

Network-layer IPv4 removal is a poor fit for staged drills:

* Rollback is hard --- routing, ACL, and DNS changes propagate slowly and are
  error-prone under pressure.
* Blast radius is all-or-nothing --- withdrawing A records (or equivalent DNS
  changes) typically affects every client that resolves the name, or none; there
  is no fine-grained way to limit exposure to a canary cohort, percentage of
  traffic, or single application while leaving others on IPv4.
* End users lack context --- a silent timeout looks like a site outage, not an
  IPv4-path policy.
* Impact is unmeasured --- without an HTTP-visible signal, operators cannot count
  affected clients or quantify business loss (even a small percentage of
  requests can be material).

HTTP-layer IPv4 outages address these gaps:

* **Easy rollback** --- disable the IPv4-unavailability policy at the load
  balancer or origin without waiting for DNS TTL expiry.
* **Controlled blast radius** --- enable the signal per virtual host, path,
  method, or traffic slice at the edge without changing DNS for the whole
  authority.
* **Advance communication** --- site banners, email, and status pages can
  reference the same window as `IPv4-Unavailable-Until`.
* **Clear user messaging** --- a response body explains that IPv4 is
  intentionally unavailable, when service may resume, and what the reader can
  try next (including an IPv6-only link when published).
* **Operator metrics** --- count responses that carry `Retry-Over-IPv6: ?1`
  and join them with `Retry-Over-IPv6-Recovery` (and optional tokens) in
  centralized logs to estimate soft versus hard failure rates.

## Scope

HTTP is not the only application protocol on the Internet. This document
addresses HTTP first because it is widely deployed, visible to end users (for
example in browsers), and pervasive in enterprise environments for web
applications, APIs, and microservices behind load balancers. Container
networking, prefix delegation, and CNI configuration are out of scope; this
document defines HTTP signaling only on paths where it is deployed. Operators
**MAY** apply the same signaling on internal HTTP load balancers, API gateways,
or service-mesh ingress when IPv4 is intentionally unavailable on that hop.
Other protocols might adopt analogous techniques for planned IPv4 outages;
defining those signals is out of scope for this document.

## Intended Deployment {#intended-deployment}

Operators deploying planned IPv4 outages with this signaling on the **public
Internet** SHOULD do so with care. Public use can annoy users: legacy clients
treat `503 Service Unavailable` as a general outage (and may wait and retry on
IPv4 if `Retry-After` is present), aware clients must close the IPv4 connection
and retry over IPv6, and users on IPv4-only paths see an error even when the
service remains available over IPv6 on other paths. Unannounced
or frequent public drills can increase support load and reputational risk.
Operators SHOULD weigh those effects against the operational value of the
signal, prefer advance notice, and limit duration and frequency where impact on
unrelated users is likely. Public deployments **SHOULD** also consider limiting
the signal to human-facing HTML documents rather than images, scripts, fonts,
and similar subresources (see (#content-type-and-subresources)).

When an operator is **obliged** to run a planned IPv4 outage --- for example, a
fixed government cutover deadline, a coordinated industry drill with advance
notice, or an irreversible network-layer change --- HTTP-layer signaling is a
viable **interim** step compared with silent timeouts or DNS-only withdrawal: it
is reversible, measurable, and gives aware clients an explicit retry path.

This mechanism is **primarily intended** for **closed or operator-controlled
environments** where the service provider and the user population are the same
entity or share operational responsibility --- for example, enterprise
intranets, government administration networks, internal API gateways, staging
environments, and microservice deployments where clients are operated by the
same organization. In those settings, operators can communicate maintenance
windows and interpret soft versus hard failure metrics without imposing
unexplained errors on unrelated Internet users. Even so, operators typically
**do not control every application, client, or coding library** deployed in
the environment: vendor software, open-source dependencies, partner
integrations, and third-party SDKs may still prefer IPv4 or lack a shared
retry convention. This document provides a common HTTP signal so those
diverse code bases can coordinate recovery toward IPv6 for the benefit of
adopters of IPv6-only environments.

Public Internet use **MAY** remain appropriate for time-bounded, widely
communicated events (for example, 6/6 drills) when advance user communication is
proportional to expected impact.

This specification is HTTP-version-agnostic: the status code usage, header
fields, and client behavior apply equally to HTTP/1.1 [@!RFC9112], HTTP/2
[@!RFC9113], and HTTP/3 [@!RFC9114], as they are defined in terms of HTTP
semantics [@!RFC9110]. Wire-format examples use HTTP/1.1 message syntax for
readability.
Implementations MUST determine whether a request was received over IPv4 at the
transport layer (TCP for HTTP/1.1 and HTTP/2, QUIC for HTTP/3), not from the
HTTP version alone.

## Technical Motivation

Some operators plan to remove or disable IPv4 while retaining IPv6 service.
During migration, maintenance, or decommissioning, a client that connects over
IPv4 may observe connection failures or HTTP errors even though the same origin
remains available over IPv6.

IPv4-only clients cannot switch address families; they need a clear, loggable
explanation that the service no longer supports IPv4 (optionally until a stated
time). Dual-stack clients on networks where Happy Eyeballs [@!RFC8305] selects
IPv4 may treat the failure as a general outage unless the server explicitly
signals that IPv4 is intentionally unavailable and IPv6 should be used instead.

Application-to-application traffic carried over HTTP (for example REST-style
APIs, gRPC, GraphQL, or JSON-RPC) benefits from a machine-readable signal
distinct from connectivity failures on other addresses. For example, a gRPC
client that tries multiple
resolved addresses may surface an error from the first failing attempt, masking
the fact that the meaningful signal was returned on an IPv4 connection.

HTTP APIs behind ingress are a common place to **start** IPv6 transition drills,
especially in operator-controlled environments (see (#intended-deployment)).
Some application architectures exhibit **asymmetric dual-stack**: dual-stack or
IPv6-capable **north-south** paths (clients to ingress) alongside IPv4-only
**east-west** paths (ingress to pods, service-to-service calls, or background
workers). Planned IPv4 outages at the HTTP layer help find client and partner
dependencies; they may **miss** internal-only IPv4 unless the same policy is
also applied on internal HTTP entry points (see (#split-stack-deployments)).

## Requirements Language

The key words "**MUST**", "**MUST NOT**", "**REQUIRED**", "**SHALL**",
"**SHALL NOT**", "**SHOULD**", "**SHOULD NOT**", "**RECOMMENDED**",
"**NOT RECOMMENDED**", "**MAY**", and "**OPTIONAL**" in this document are to be
interpreted as described in BCP 14 [@!RFC2119] [@!RFC8174] when, and only when,
they appear in all capitals, as shown here.

## Terminology

This document uses terms from [@!RFC9110]. Additional terms:

**Authority**: The host and port derived from the target URI (see Section 3.2
of [@!RFC9110]). In this document, **authority-wide** means applying to later
requests to that same host and port, not only to the path or URI that returned
a given response.

**Planned IPv4 outage**: An operator-initiated period during which IPv4 HTTP
service for an authority is intentionally unavailable while IPv6 service is
expected to remain available.

**Aware client**: A client implementation that supports the mechanisms defined
in this document.

**Legacy client**: A client that does not implement this document.

**Soft failure**: A client receives `503 Service Unavailable` with
`Retry-Over-IPv6: ?1` over IPv4 and subsequently completes the same request
successfully over IPv6. Soft and hard failure classification is **per aware
client and per signaling hop** (the entity that returned the signal), not
end-to-end application success. A soft failure does not guarantee that
downstream processing (for example, origin work reached over an IPv4-only pod
network) succeeded.

**Hard failure**: A client receives `503` with `Retry-Over-IPv6: ?1` over IPv4
but cannot successfully complete the request over IPv6.

**IPv4-unavailability signal**: A `503 Service Unavailable` response that
includes `Retry-Over-IPv6: ?1`, sent only on an IPv4 client-facing connection
when IPv6 service for the authority is expected to remain available.

# Overview

When IPv4 service is intentionally unavailable for an authority, the responding
entity that receives a request over IPv4 sends:

1. **`503 Service Unavailable`** --- the IPv4 path is unavailable; this is not
   a general outage if IPv6 is expected to work. The status alone is ambiguous
   with overload or maintenance that affects all address families; the header
   fields below distinguish planned IPv4 unavailability.
2. **`Retry-Over-IPv6: ?1`** (**mandatory** on this signal) --- the client
   should retry the same request over IPv6. This field is the primary
   machine-readable trigger for aware clients.
3. **`IPv4-Unavailable-Until`** (optional) --- when IPv4 service may be restored.
4. **`Retry-Over-IPv6-Token`** (optional, on the IPv4-unavailability response)
   and **`Retry-Over-IPv6-Recovery`** (on the IPv6 retry request) --- optional
   telemetry so operators can correlate the IPv4 signal with the IPv6 attempt
   and its outcome across load-balanced backends.
5. A **response body** (RECOMMENDED) --- human-readable guidance and/or
   Problem Details [@!RFC9457] with the registered problem type for IPv4
   unavailability (see (#response-body)).

The responding entity **MUST** send this signal only when the request was
received over an IPv4 transport connection on the client-facing path (see
(#server-and-operational-considerations)).

Clients that do not implement this specification treat the response as ordinary
`503 Service Unavailable` (Section 15.6.4 of [@!RFC9110]). Operators SHOULD
include a response body explaining the IPv4 outage for human readers and for
logging by generic HTTP clients. Aware clients MUST key retry behavior on
`Retry-Over-IPv6: ?1`, not on the `503` status alone (see (#retry-over-ipv6)
and (#client-requirements)).

# Using 503 for Planned IPv4 Unavailability {#using-503}

A planned IPv4-unavailability response uses the `503 Service Unavailable`
status code (Section 15.6.4 of [@!RFC9110]) together with
`Retry-Over-IPv6: ?1`. The combination indicates that the responding entity is
intentionally not offering the requested service over IPv4 for this authority,
while service over IPv6 is expected to be available. The client SHOULD retry
the same request to the same target URI using IPv6 if IPv6 connectivity is
available.

This signal applies when the responding entity received the request over IPv4.
It MUST NOT be used to indicate general server overload or maintenance that
affects all address families unless `Retry-Over-IPv6: ?1` is also appropriate
--- in the ordinary overload case, omit `Retry-Over-IPv6` so aware clients do
not force an IPv6 retry for an address-family-independent outage. The signal is
generally inappropriate on the IPv4 loopback interface (see
(#when-to-send-signal)).

By default, the **HTTP meaning** of the signal applies only to the request
corresponding to the response in which it occurs. It does not by itself
invalidate other in-flight or future requests to the authority, and it does not
redefine HTTP/2 or HTTP/3 multiplexing as connection-scoped failure. Closing or
abandoning the IPv4 connection so the client can retry over IPv6 is
**connection management** (see (#connection-lifecycle) and (#http-versions)),
not a change to that request-scoped meaning: unrelated in-flight streams on the
same connection MAY complete or be cancelled according to client policy, while
the client SHOULD avoid starting new work on that IPv4 connection. Aware clients SHOULD prefer IPv6 for subsequent connections to the **authority**
as described in (#client-requirements); that sticky preference is intentional
for planned-outage drills and is broader than the request-scoped HTTP meaning
of a single response (see (#selective-emission-and-client-preference)).

## Relationship to Retry-After

`Retry-After` on a `503` response suggests how long the client ought to wait
before a follow-up request (Section 10.2.3 of [@!RFC9110]). That is the wrong
primary control for planned IPv4 unavailability: aware clients SHOULD retry
over IPv6 promptly, not wait for IPv4 to return.

`IPv4-Unavailable-Until` marks the end of the planned IPv4 window (see
(#ipv4-unavailable-until)). Operators MAY also send `Retry-After` so legacy
clients that only understand `503` delay before retrying on IPv4; aware clients
MUST prefer `Retry-Over-IPv6` and `IPv4-Unavailable-Until` over inferring
address-family retry from `Retry-After`.

## Cacheability and Intermediaries

Intermediaries and caches MUST NOT transform an IPv4-unavailability response
into a successful response. Caching is governed by normal HTTP cache rules
[@?RFC9111]; operators SHOULD send `Cache-Control: private, no-store` when
responses are generated dynamically based on the client-facing address family
(see (#security-considerations)). How intermediaries relate to IPv6 retry is
described in (#client-idempotent-methods) and (#cdn-and-reverse-proxy).

A `503` response MUST NOT disallow content. The response MAY include a
representation and SHOULD include one for human guidance (see (#response-body)).
Any representation explains the IPv4 outage; an optional IPv6-only-reachable
alternate URI in the body is informational and does not redefine the identity
of the original target resource (Section 6.4.2 of [@!RFC9110]).

An IPv4-unavailability response MUST include `Retry-Over-IPv6` with value
`?1`. It MAY include `IPv4-Unavailable-Until`, a response body, and
`Retry-Over-IPv6-Token`.

## Example

~~~ http
HTTP/1.1 503 Service Unavailable
Retry-Over-IPv6: ?1
IPv4-Unavailable-Until: Sun, 07 Jun 2026 00:00:00 GMT
Retry-Over-IPv6-Token: "a1b2c3d4e5f6"
Content-Type: application/problem+json
Cache-Control: private, no-store

~~~

# Response Header Fields

## Retry-Over-IPv6 {#retry-over-ipv6}

The `Retry-Over-IPv6` response header field indicates that the client should
retry the same request over IPv6.

### Syntax

~~~ abnf
Retry-Over-IPv6 = sf-boolean parameters
~~~

`sf-boolean` and `parameters` are defined in [@!RFC9651]. The production is a
Structured Fields **Item** ([@!RFC9651], Section 3.3) whose **bare item** is
constrained to Boolean ([@!RFC9651], Section 3.3.6); it is not a bare Boolean
field type. This document defines no parameters for the Item. Senders conforming
to this document serialize Boolean true with empty parameters (wire form `?1`).

Recipients parse the field with a Structured Fields parser as an Item; they
MUST NOT treat the field as present for the purposes of this specification based
on exact string matching against `?1` alone (for example, `?1;ext=1` is a valid
Item whose bare item is Boolean true).

On IPv4-unavailability responses defined by this document, senders MUST serialize
an Item whose bare item is Boolean true (`?1`). Ordinary `503` responses that
indicate overload or maintenance affecting all address families MUST NOT include
`Retry-Over-IPv6` with a bare item of Boolean true.

If parsing fails, or the bare item is not a Boolean, recipients ignore the field
for the purposes of this specification (see Section 4.2 of [@!RFC9651]). If the
bare item is Boolean true, recipients MUST ignore unrecognized parameters
(Section 3.1.2 of [@!RFC9651]) and MUST NOT treat their presence as an error.
If the bare item is Boolean false (`?0`), recipients MUST NOT treat the response
as an IPv4-unavailability signal under this document.

Wire examples in this document use the HTTP field form `Retry-Over-IPv6: ?1`.

### Semantics

When a client receives `Retry-Over-IPv6` whose bare item is Boolean true, it
SHOULD retry the same request to the same target URI using IPv6 transport if
IPv6 connectivity is available, but only if the response was received on an IPv4
connection. If the client already used IPv6 for that attempt, it MUST NOT retry
solely because of this header field.

The header field conveys intent only. It does not guarantee that a retry over
IPv6 will succeed.

This header field is a response header field as defined in Section 6.3 of
[@!RFC9110].

## IPv4-Unavailable-Until {#ipv4-unavailable-until}

The `IPv4-Unavailable-Until` response header field indicates the time after
which IPv4 service for this authority may be restored.

### Syntax

~~~ abnf
IPv4-Unavailable-Until = "IPv4-Unavailable-Until" OWS ":"
                          OWS HTTP-date
~~~

`HTTP-date` is defined in Section 5.6.7 of [@!RFC9110].

### Semantics

For a permanent IPv6-only transition, this field MAY be omitted; permanence
SHOULD be stated in the response body instead.

This field is informational for logging and client caching. It does not mean
the client should wait until that time before retrying over IPv6 --- the IPv6
retry SHOULD happen promptly (subject to the client algorithm in
(#client-requirements)).

`IPv4-Unavailable-Until` differs from `Retry-After` [@!RFC9110]: `Retry-After`
indicates how long to wait before a follow-up request in overload or rate-limit
scenarios, while `IPv4-Unavailable-Until` marks the end of a planned IPv4
unavailability window.

Operators MAY also send `Retry-After` for legacy clients that do not understand
this signal or `IPv4-Unavailable-Until`.

## Retry-Over-IPv6-Token

The `Retry-Over-IPv6-Token` response header field carries an opaque token that
a client MAY echo on a subsequent successful IPv6 retry so operators can
correlate an IPv4-unavailability response with a recovery in centralized logs.

### Syntax

~~~ abnf
Retry-Over-IPv6-Token = "Retry-Over-IPv6-Token" OWS ":"
                        OWS quoted-string
~~~

`quoted-string` is defined in Section 5.6.4 of [@!RFC9110].

### Semantics

The token is opaque to the client. The client MUST NOT interpret its internal
structure.

Tokens SHOULD be short-lived (on the order of minutes, and not extending beyond
`IPv4-Unavailable-Until` when that header is present). Deployments SHOULD use
stateless tokens verifiable or loggable by any node in a load-balanced fleet
without session affinity to a particular origin server.

This header is RECOMMENDED on IPv4-unavailability responses when operators want
pairwise signal-to-recovery correlation across backends.

## Legacy Client Compatibility

Legacy clients that do not implement this document might still benefit from:

* `Retry-After` with seconds until the outage ends.
* `Cache-Control: no-store` on dynamically generated outage responses.
* A response body with plain language (see (#response-body)).

Aware clients MUST prefer `Retry-Over-IPv6` and `IPv4-Unavailable-Until` over
inferring outage semantics from the body or from `503` alone.

# Request Header Fields

## Retry-Over-IPv6-Recovery {#retry-over-ipv6-recovery}

The `Retry-Over-IPv6-Recovery` request header field allows an aware client to
indicate that this IPv6 request is the retry following an IPv4-unavailability
signal (`503` with `Retry-Over-IPv6: ?1`) received over IPv4. Because it is a
request header, the client sends it before the IPv6 response is known; whether
recovery succeeded is determined from the HTTP response (and any later
application outcome), not from the header value alone.

### Syntax

~~~ abnf
Retry-Over-IPv6-Recovery = "Retry-Over-IPv6-Recovery" OWS ":"
                           OWS "recovered"
                           *( OWS ";" OWS recovery-param )
recovery-param           = token "=" ( token / quoted-string )
~~~

The only recovery parameter defined by this document is `token`, whose value
SHOULD be copied from `Retry-Over-IPv6-Token` on the prior IPv4-unavailability response.

### Semantics

The field value `recovered` means: the responding entity previously returned
`503` with `Retry-Over-IPv6: ?1` on an IPv4 connection for this
logical request attempt, and this request is the IPv6 retry for that attempt.
It does not assert that the IPv6 request will complete successfully.

The client SHOULD send this header on the first IPv6 retry request that
follows such a response for the same target URI. The client MUST NOT send it on
every subsequent request to the authority.

The client MUST NOT send this header to unrelated origins. The header MUST NOT
contain personally identifiable information.

There is no failure variant defined in this document. If the IPv6 connection
attempt fails before any HTTP request is delivered, the client cannot report that
failure in-band to the origin during a full IPv4 outage. If the IPv6 request
is delivered but the response is unsuccessful (for example `5xx`), operators
still observe the recovery header and classify the outcome from the response
status when correlating by token.

### Connection Lifecycle {#connection-lifecycle}

In typical implementations, a client does not keep the IPv4 connection open while
also retrying the same request over IPv6. Maintaining both connections in
parallel for one logical request increases operational complexity (connection
state, cancellation, and handling of duplicate or late responses) and is
therefore uncommon.

For this reason, `Retry-Over-IPv6-Recovery` is carried on the **IPv6** retry
request. Operators **MUST NOT** expect recovery signaling on the IPv4
connection that received `503` with `Retry-Over-IPv6: ?1`.

A typical sequence is:

1. Receive `503` with `Retry-Over-IPv6: ?1` (and optional `Retry-Over-IPv6-Token`) on IPv4.
2. Close or abandon the IPv4 connection.
3. Open a new connection over IPv6 and retry the same request.
4. Include `Retry-Over-IPv6-Recovery` on that IPv6 retry request (see (#client-requirements)).

### Cross-Backend Logging

In load-balanced deployments, the IPv4-unavailability response and the recovery request often
reach different origin servers. Correlation is an operator responsibility:

* Log IPv4-unavailability events (`503` with `Retry-Over-IPv6: ?1`) with `Retry-Over-IPv6-Token` at the edge, load balancer, or
  origin.
* Log `Retry-Over-IPv6-Recovery` (and echoed `token`) at the same aggregation
  tier when possible.
* Join events off-box by token across all backend logs.

Operators SHOULD NOT assume that the origin server that emitted the signal will
receive the recovery report.

Without tokens, operators MAY compare aggregate IPv4-unavailability counts with aggregate
recovery counts over an outage window; this yields ratio estimates only, not
per-session pairing.

### Interaction with Happy Eyeballs {#interaction-with-happy-eyeballs}

Implementations using the connection establishment algorithm in [@!RFC8305]
MAY attempt IPv4 and IPv6 connections in parallel, with staggered starts.
That specification assumes a destination-address preference that favors IPv6
(Section 2 of [@!RFC8305]): for example, a **Resolution Delay** before acting
on an early `A` response so an `AAAA` response can arrive, and interleaving of
address families when connection attempts begin. Implementations MAY adapt those
delays when local policy differs, and Section 4 of [@!RFC8305] permits
address sorting that reflects measured round-trip times or prior use --- in
practice, some stacks therefore make a **best effort to prefer IPv6**, while
others under some network conditions will **attempt IPv4 earlier or more
often** than a strict IPv6-first policy would suggest.

Happy Eyeballs defines **connection-establishment** success, not
application-layer HTTP success. Section 5 of [@!RFC8305] treats a connection attempt as
successful when the transport handshake completes (generally TCP), then
**SHOULD cancel** other in-flight connection attempts that have not yet
succeeded. Section 9 of [@!RFC8305] states that Happy Eyeballs handles failures
at the TCP/IP layer only; Section 9.2 explicitly notes that the application
(for example, TLS or **HTTP**) may not be operational on every resolved address.
**RFC 8305 does not specify that an HTTP `5xx` response on one connection
counts as failure for all parallel connection attempts.** A `503` with `Retry-Over-IPv6: ?1` is an HTTP response on an already-established
connection; handling it --- including whether to retry over the other address
family --- is **outside** the Happy Eyeballs connection-race algorithm and is
left to the HTTP client or application.

Outside planned IPv4-unavailability windows, operators may apply a modest
server-side IPv4 path delay or similar friction so dual-stack clients are more
likely to complete over IPv6. That technique does not replace `503` with
`Retry-Over-IPv6: ?1`, and it is distinct from the client Happy Eyeballs
connection-attempt delay.

Implications for this document:

* If IPv6 completes the transport handshake and delivers a successful HTTP
  response first, the client MAY cancel the IPv4 attempt before the signal is
  received. No `Retry-Over-IPv6-Recovery` is sent. Signal counts may
  under-represent total exposure --- this is often the desired outcome during an
  outage.
* The client MUST send `Retry-Over-IPv6-Recovery` only if it fully received
  `503` with `Retry-Over-IPv6: ?1` on an IPv4 connection for this
  logical request attempt.
* If IPv6 already succeeded for this logical request attempt at the HTTP
  layer, the client MUST NOT treat a late or abandoned IPv4-unavailability signal as requiring
  another IPv6 retry or recovery signal --- regardless of how Happy Eyeballs
  raced the underlying connections.
* An aware client that receives the signal only on IPv4 and has not yet succeeded
  over IPv6 MUST apply the IPv6 retry requirements in (#ipv6-retry); that
  behavior is an HTTP-layer extension beyond [@!RFC8305].

Happy Eyeballs runs when a client establishes a new connection. Many HTTP
clients then reuse that connection for later requests to the same authority.
Happy Eyeballs does not run again for those reused requests. After a planned
IPv4-unavailability window starts, the next request on a pooled IPv4
connection can receive `503` with `Retry-Over-IPv6: ?1`. Connection
management for that case is specified in (#http-versions).

Section 5.2 of [@!RFC8305] allows caching of a previously successful address
family, and [@?HEV3] allows sorting that prefers addresses the client used
before. A later new connection can therefore try IPv4 first. After an aware
client has observed the signal, the authority-wide IPv6 preference in
(#client-requirements) applies to those later connections until
`IPv4-Unavailable-Until` or the default period.

#### Happy Eyeballs Specification Versions

All published Happy Eyeballs specifications operate at connection establishment
only. [@!RFC8305] (which obsoletes RFC 6555) defines parallel `A` and `AAAA`
queries, address interleaving, a Connection Attempt Delay (recommended 250 ms),
and caching of the successful address family (Section 5.2). Version 3
([@?HEV3]) adds SVCB/HTTPS resource records and QUIC/TCP interleaving, and
states that mechanisms for managing connection pools or switching between
established connections are out of scope. These specifications still do not
define HTTP status handling. None of these specifications treats an HTTP 4xx
or 5xx response on one established connection as failure for other parallel
connection attempts (Section 9.2 of [@!RFC8305]; Section 11.2 of [@?HEV3]).

Typical outcomes when IPv4 returns `503` with `Retry-Over-IPv6: ?1` during a Happy Eyeballs race:

* IPv6 delivers a successful HTTP response first --- the IPv4 attempt may be
  cancelled before the signal is received; no recovery signal is needed.
* IPv4 wins the transport race and returns the signal before IPv6 connects --- other
  attempts are likely already cancelled; an aware client MUST still apply
  (#ipv6-retry).
* Both connections are up --- completion order at the HTTP layer determines
  whether a late IPv4 signal requires further action (see above).

#### Common Client Stack Behavior

This subsection is informative. Major HTTP clients do not automatically retry
over IPv6 on `503` with `Retry-Over-IPv6`, or unknown 4xx/5xx codes
unless they implement this specification or application-specific logic.

**Web browsers.** Chromium and Firefox implement Happy Eyeballs ([@!RFC8305] or
successor algorithms) at the transport layer: the first successful TCP/TLS or
QUIC handshake cancels other in-flight attempts. Neither browser automatically
resends a request over the other address family because of an HTTP `503` response with `Retry-Over-IPv6`. Chromium does automatically resend in some other cases (for
example `421 Misdirected Request`, certain connection errors on reused sockets,
and limited HTTP/2 or QUIC protocol retries); those paths are unrelated to
IPv4-unavailability signaling.

**gRPC.** Name resolution and load balancing (for example `pick_first` or
`round_robin`) select among resolved addresses at connect time. Default gRPC
retry behavior covers only uncommitted transparent retries; configured retry
policies typically list `UNAVAILABLE` as a retryable code
([@?GRPC-HTTP-MAPPING]). That mapping lists `503 Service Unavailable` (and
selected gateway and overload responses) as `UNAVAILABLE` but maps unknown
status codes to `UNKNOWN`. gRPC implementations that support this document
SHOULD honor `Retry-Over-IPv6` before treating multi-address `UNAVAILABLE` errors
as hard failures or blindly retrying the same address list (see (#grpc-and-other-http-apis)).

**Rest.li and similar HTTP API frameworks.** Client-side retry in Rest.li-style
deployments is oriented toward failover to a different host in a cluster (for
example after `503 Service Unavailable` from overload detection), not toward
switching address family on the same hostname. Arbitrary 4xx or 5xx responses
surface as application errors unless the framework or operator configures
explicit retry rules.

Because none of these stacks substitutes for the IPv6 retry behavior in
(#ipv6-retry), operators deploying planned IPv4 outages SHOULD NOT assume that
Happy Eyeballs or generic HTTP client libraries will recover automatically.

Operators interpreting IPv4-unavailability and recovery metrics during planned outages SHOULD
account for Happy Eyeballs transport racing and for the fact that HTTP status
codes are not part of the RFC 8305 success definition.

### Example

~~~ http
GET /api/v1/resource HTTP/1.1
Host: example.com
Retry-Over-IPv6-Recovery: recovered; token="a1b2c3d4e5f6"

~~~

# Response Body {#response-body}

IPv4-unavailability responses SHOULD include a body explaining the planned IPv4 outage
for legacy clients and human readers.

Operators SHOULD make the body as clear as possible for non-technical readers.
The body SHOULD NOT assume that the reader understands IPv4, IPv6, or the
difference between them. The body SHOULD NOT assume that the reader can resolve
the problem themselves (for example, by changing browser or device settings).
The body SHOULD briefly explain, in plain language, that the Internet is
transitioning to a newer protocol generation (IPv6) and that this service may
not be reachable over the older generation (IPv4) on the reader's network path.
When an IPv6-only-reachable alternate URI is published (see
(#ipv6-only-reachable-alternate-site)), the body SHOULD present that link before
suggesting external help: some dual-stack clients keep selecting IPv4 under
Happy Eyeballs [@!RFC8305] even when IPv6 would work (see
(#interaction-with-happy-eyeballs)).
The body SHOULD NOT imply that the Internet service provider (ISP) is
necessarily at fault, and SHOULD NOT urge every reader to open a provider
support ticket: the cause may be the network, the device, or client software
that prefers the older connection. When further help is appropriate, the body
MAY suggest trying another browser or device, contacting organization IT if
available, and contacting the ISP only after those steps if the reader still
needs help checking whether IPv6 works on their connection.
Before suggesting ISP contact, the body MAY invite the reader to check whether
they have working IPv6 connectivity --- for example by visiting a "what is my
IP" service that reports an IPv6 address, or an IPv6 evaluation site such as
[@?TEST-IPV6]. Operators that include a third-party diagnostic URI SHOULD pick
a stable, brand-neutral service they are willing to recommend, and SHOULD NOT
treat that check as proving the ISP is at fault when the result is mixed (for
example IPv6 works on a test site but Happy Eyeballs still selects IPv4 for
the dual-stack name). When `IPv4-Unavailable-Until` is present, the body SHOULD
state when service over the older connection may resume in plain language.

## IPv6-Only-Reachable Alternate Site {#ipv6-only-reachable-alternate-site}

When an operator publishes a **distinct hostname or URI that is
IPv6-only-reachable** --- for example, a name with AAAA records and no usable
A records, or where IPv4 is deliberately not served --- and that name has a
valid certificate for HTTPS, the response body **SHOULD** include a clear
human-readable link to that URI. For example, an IPv4-unavailability response for
`https://www.example.com/` MAY point users to
`https://ipv6.example.com/` when the latter is IPv6-only-reachable.

This link is intended for end users when Happy Eyeballs or other connection
selection keeps preferring IPv4 on the original dual-stack name: refreshing the
same hostname may not establish IPv6, while opening an IPv6-only hostname can
force a native IPv6 path. The alternate URI MUST identify a resource the
operator intends users to visit (same organization or otherwise expected
destination). Operators MUST NOT use this guidance as a license for open
redirects to unrelated third parties.

Aware clients and automated HTTP clients **MUST NOT** be required to follow the
alternate-site link. They continue to apply `Retry-Over-IPv6` on the **same**
target URI and authority as specified in (#ipv6-retry). The link is
presentation for humans; it does not replace machine-readable retry signaling.

The following plain-text examples are suitable for `Content-Type: text/plain` or
as the text content of an HTML page as `Content-Type: text/html`.

### Example with an IPv6-only-reachable alternate URI {#body-example-with-ipv6-only-site}

> This site is not available on your current Internet connection.
>
> The Internet is moving to a newer protocol generation called IPv6. This
> service is not reachable over the older generation (IPv4) on your network.
> You probably cannot fix this yourself.
>
> If you can open this IPv6-only address in your browser, try:
> https://ipv6.example.com/
>
> If that does not work either, the problem may be your network, your device,
> or your browser --- not necessarily your Internet provider. Some software
> prefers the older connection even when a newer one would work. Try another
> browser or device if you can. You can also check whether IPv6 works for you
> on a "what is my IP" site or an IPv6 test such as https://test-ipv6.com/.
> If you still need help, contact your organization's IT help desk, or ask
> your Internet provider to check whether IPv6 works on your connection.
>
> Service over the older connection may resume after 7 June 2026, 00:00 UTC.

### Example without an IPv6-only-reachable alternate URI {#body-example-without-ipv6-only-site}

> This site is not available on your current Internet connection.
>
> The Internet is moving to a newer protocol generation called IPv6. This
> service is not reachable over the older generation (IPv4) on your network.
> You probably cannot fix this yourself.
>
> The problem may be your network, your device, or your browser --- not
> necessarily your Internet provider. Some software prefers the older
> connection even when a newer one would work. Try another browser or device
> if you can. You can also check whether IPv6 works for you on a "what is my
> IP" site or an IPv6 test such as https://test-ipv6.com/. If you still need
> help, contact your organization's IT help desk, or ask your Internet
> provider to check whether IPv6 works on your connection.
>
> Service over the older connection may resume after 7 June 2026, 00:00 UTC.

## Machine-Readable Problem Details

For machine-readable errors, deployments SHOULD use Problem Details
[@!RFC9457] with `Content-Type: application/problem+json` and the problem type
URI registered for IPv4 unavailability (see (#iana-considerations)):

~~~ json
{
  "type":
  "https://iana.org/assignments/http-problem-types#ipv4-unavailable",
  "title": "IPv4 Unavailable",
  "status": 503,
  "detail": "IPv4 unavailable until 2026-06-07T00:00:00Z.",
  "ipv4UnavailableUntil": "2026-06-07T00:00:00Z",
  "ipv6OnlySite": "https://ipv6.example.com/"
}
~~~

The `type` member identifies this problem class. Extension members such as
`ipv4UnavailableUntil` and `ipv6OnlySite` are optional. Omit `ipv6OnlySite`
when no such alternate URI is available. Extension members are for presentation
layers that render Problem Details to users. They are not a substitute for
`Retry-Over-IPv6`. The `detail` field is primarily for developers and aware
clients; deployments SHOULD still provide a separate human-oriented body (plain
text or HTML) with the guidance above when the response may be shown to end
users.

Aware clients MUST NOT require a Problem Details body to perform the IPv6
retry: `Retry-Over-IPv6: ?1` on the response is sufficient. This document does
not define a dedicated media type such as `application/ipv4-unavailable+json`;
see (#design-alternatives).

# Client Requirements {#client-requirements}

## Processing the Signal {#processing-the-signal}

When a client receives `503` with `Retry-Over-IPv6: ?1`:

1. If the client knows the response arrived on an IPv4 connection, it SHOULD
   proceed with an IPv6 retry as below.
2. If the address family is unknown, it MAY retry over IPv6 once.
3. If a successful **HTTP** response for this logical request attempt was
   already delivered over IPv6 (including when Happy Eyeballs [@!RFC8305] raced
   the underlying connections; see (#interaction-with-happy-eyeballs)), the
   client MUST NOT perform another retry or send `Retry-Over-IPv6-Recovery`
   based on a late IPv4 response.

## IPv6 Retry {#ipv6-retry}

The client SHOULD close or abandon the IPv4 connection before retrying over IPv6,
consistent with the lifecycle described in (#retry-over-ipv6-recovery). The
retry MUST use the same method, target URI, and authority. The client SHOULD force address-family selection to IPv6 for this
retry. The client MUST NOT change the host, scheme, or port solely because of `Retry-Over-IPv6`.

## Idempotent Methods {#client-idempotent-methods}

Section 9.2.2 of [@!RFC9110] says clients SHOULD NOT automatically replay
non-idempotent requests unless they know the request is safe to replay, and
that intermediaries MUST NOT automatically retry non-idempotent requests.
When a responding entity sends `503` with `Retry-Over-IPv6: ?1`, it
**asserts for that request** that an address-family retry of the same method,
target URI, and body over IPv6 is acceptable (including any duplicate-processing
risk the operator chose to accept or mitigate; see (#idempotent-methods)).

Aware application clients and user agents that receive the signal SHOULD retry
over IPv6 as in (#ipv6-retry). For safe methods [@!RFC9110], such a retry is
generally acceptable even without that assertion. For non-idempotent methods
such as `POST`, the assertion above is what makes automatic IPv6 retry
consistent with RFC 9110.

This document does **not** define a hop-by-hop signal from an IPv4-only client
to a proxy asking the proxy to retry over IPv6. An IPv4-only client that receives
the signal cannot perform the IPv6 retry itself; see (#cdn-and-reverse-proxy)
when a dual-stack gateway sits in front of such clients. Generic forwarding
proxies remain subject to Section 9.2.2 of [@!RFC9110] and MUST NOT invent
automatic retries of non-idempotent requests merely because this header is
present. Responding entities SHOULD follow (#idempotent-methods) on when not to
send the signal for non-idempotent methods.

## Loop Prevention

The client MUST NOT perform more than one IPv4-to-IPv6 retry per logical
request attempt triggered by `Retry-Over-IPv6`.

After receiving the signal, the client SHOULD prefer IPv6 for subsequent
connections to the **authority** until `IPv4-Unavailable-Until` (if present) or
for a default period (for example, 10 minutes). That preference is
**authority-wide**: it is not limited to the target URI or path that returned
the signal. Request-scoped signaling (see (#using-503)) controls which responses
carry `Retry-Over-IPv6`; once an aware client has observed the signal, sticky
IPv6 preference for the authority keeps a planned outage from being undone by
the next navigation landing on IPv4 again.

Clients MAY apply a narrower preference only when local policy requires it (for
example, a multi-tenant user agent). This document's SHOULD remains
authority-wide for typical aware clients.

If the IPv6 retry fails with connectivity errors, the client SHOULD apply
backoff before further attempts and SHOULD NOT fall back to IPv4 while
`IPv4-Unavailable-Until` is in the future.

## IPv4-Only Clients

Clients without IPv6 connectivity cannot retry over IPv6. They SHOULD surface
`IPv4-Unavailable-Until` (if present) and the response body to the user or
calling application for logging and support tickets.

## Recovery Signaling

On the first IPv6 retry following a fully received IPv4-unavailability signal over IPv4,
the client SHOULD send `Retry-Over-IPv6-Recovery: recovered` on that retry request
and SHOULD echo `Retry-Over-IPv6-Token` in the `token` parameter when a token was
provided. The client sends the header with the request; success or failure of
recovery is not known until the response (if any) is received.

## NAT64 and Translation

Clients on translated IPv4 paths (for example NAT64/464XLAT) might not be able
to initiate a native IPv6 retry even when dual-stack is reported at the API
layer. Implementations SHOULD present the response body explanation to the user;
operators SHOULD NOT assume all "IPv4" clients can switch address families.

## HTTP Versions {#http-versions}

No change to the on-the-wire status code or header field definitions is required
across HTTP versions. The signal remains **request-scoped** as in (#using-503).
What differs by HTTP version is mainly how clients manage the IPv4 connection
when preparing the IPv6 retry:

* **HTTP/1.1** --- An IPv4-unavailability response typically corresponds to one
  request on a single TCP connection. The client closes that IPv4 connection
  before retrying over IPv6, as described in (#connection-lifecycle).
* **HTTP/2** --- The signal still applies to the logical request on the stream
  that received it, not to every stream by HTTP semantics. A client SHOULD
  stop issuing new requests on that IPv4 HTTP/2 connection and SHOULD close or
  abandon the connection before opening an IPv6 connection for the retry;
  closing the connection may affect other streams still in flight, which the
  client MAY allow to drain or MAY cancel per local policy.
* **HTTP/3** --- The same request-scoped meaning and connection-management
  guidance apply on a QUIC connection to the authority. HTTP/3 is a separate
  transport from HTTP/1.1 or HTTP/2 over TCP; a client MAY hold concurrent
  connections of different HTTP versions and address families. A signal
  received on an IPv4 QUIC connection does not automatically invalidate an
  existing IPv6 HTTP/3 connection, but the client MUST still apply
  (#ipv6-retry) when the logical request attempt that received the signal has
  not yet succeeded over IPv6.

Happy Eyeballs applies when a client establishes a new connection (see
(#interaction-with-happy-eyeballs)). A request sent on a reused IPv4
connection can receive `503` with `Retry-Over-IPv6: ?1` after a planned
window starts. An aware client that fully receives that response SHOULD
apply (#ipv6-retry) on that response. HTTP/2 PING ([@!RFC9113], Section 6.7)
and QUIC path validation or idle timeout ([@?RFC9000]) remain the mechanisms
for detecting a dead connection. This document does not set those timeouts.
An aware client SHOULD act on a fully received IPv4-unavailability response
without waiting for those timers.

Clients that discover HTTP/3 via `Alt-Svc` ([@?RFC7838]), HTTPS records, or
similar mechanisms on an IPv4 connection MUST evaluate `Retry-Over-IPv6` on
the IPv4 response before treating the request as a general failure.
`Alt-Svc` nominates a protocol, host, and port. It does not name an address
family, and resolving the alternative host can again select IPv4. Opening a
new HTTP/3 connection to the same origin over IPv4 does not satisfy
(#ipv6-retry). After an aware client has applied the authority-wide IPv6
preference in (#client-requirements), it SHOULD use IPv6 when connecting to
that alternative service if IPv6 connectivity is available.

This document does not require QUIC connection migration ([@?RFC9000],
Section 9). The retry in (#ipv6-retry) is satisfied by opening a new IPv6
connection, as in (#connection-lifecycle). A client MAY already be using
IPv6 on an HTTP/3 connection after migration, including after acting on a
QUIC `preferred_address` transport parameter that advertised an IPv6 server
address ([@?RFC9000], Section 9.6). That connection does not receive the
IPv4-unavailability signal. Operators counting IPv4 `503` responses during a
drill SHOULD expect such clients to be absent from IPv4 signal logs.

If IPv4 packets are lost and the client receives no HTTP response, this
document's signal is not observed. The client then uses existing HTTP/2,
HTTP/3, and QUIC liveness behavior to detect the failure.

## gRPC and Other HTTP APIs {#grpc-and-other-http-apis}

gRPC over HTTP maps response status codes to RPC status when the `grpc-status`
header is absent ([@?GRPC-HTTP-MAPPING]). That table maps `503 Service
Unavailable` (and selected gateway timeouts and overload responses) to
`UNAVAILABLE`. Implementations that support this document SHOULD inspect
`Retry-Over-IPv6` on the HTTP response before aggregating multi-address
connection errors or applying same-path retry, so that an IPv4 policy signal is
not confused with IPv6 connectivity failure or ordinary overload.

Suggested error text for logs: "IPv4 unavailable until \<date\>; retry over
IPv6."

Retry policies SHOULD retry over IPv6 when `Retry-Over-IPv6: ?1` is present,
not blindly retry the same address list.

# Server and Operational Considerations {#server-and-operational-considerations}

## When to Send the Signal {#when-to-send-signal}

The responding entity SHOULD send `503` with `Retry-Over-IPv6: ?1` when:

* IPv4 HTTP service for the authority is intentionally unavailable;
* IPv6 service for the requested resource is expected to be available; and
* The request was received over IPv4 on the client-facing path; and
* For non-idempotent methods, duplicate processing of an IPv6 retry is
  acceptable or prevented (see (#idempotent-methods)).

Servers SHOULD emit the same IPv4-unavailability signaling on every HTTP
version they expose (HTTP/1.1, HTTP/2, and HTTP/3). On HTTP/2 and HTTP/3,
servers SHOULD emit the signal on every IPv4 connection that receives a
request during an outage, not only on the first stream or request on that
connection, so each logical request that needs an IPv6 retry can observe the
header (see (#http-versions)).

On HTTP/2 and HTTP/3, a server MAY send a GOAWAY frame ([@!RFC9113],
[@!RFC9114]) after it begins returning the signal on an IPv4 connection, so
that clients stop opening new streams on that connection. GOAWAY does not
replace `Retry-Over-IPv6` on each response.

The responding entity MAY omit this signal for requests received on the IPv4 loopback interface --- for
example, when the client-facing connection uses addresses in `127.0.0.0/8`
such as `127.0.0.1`. Routable IPv4 service may be disabled during a planned
outage while loopback remains available for local health checks, monitoring, and
administration; those clients do not need a signal to retry over IPv6.

### Content Type and Subresources {#content-type-and-subresources}

On the **public Internet**, operators **SHOULD** prefer emitting this signal
only for requests that would normally produce a human-facing HTML document ---
for example, navigations or requests whose `Accept` header prefers
`text/html` --- and **omit** it for typical subresources such as images
(`image/*`), scripts, stylesheets, fonts, and similar assets. Those URLs are
frequently fetched by **non-interactive** clients (for example, webmail clients
loading images, or feed and preview fetchers). A `503` on such a request often
surfaces as a broken image or missing asset with **no readable explanation**,
whereas an HTML document response can carry the guidance in (#response-body).

In **operator-controlled** environments (see (#intended-deployment)), applying
the signal to all IPv4 requests --- including subresources --- **MAY** still be
appropriate when the goal is complete soft/hard-failure measurement and clients
are under the same operational umbrella. Full-site signaling on the public
Internet remains valid when intentional; selective HTML-document signaling is
advisory policy, not a hard requirement.

Operators MAY run staged rollouts: short canary outages (for example, one
minute), longer windows (hours or a full day aligned with 6/6), and eventually
permanent IPv6-only service. Operators on the open Internet **SHOULD** follow
(#intended-deployment) before enabling IPv4-unavailability policy.

### Selective Emission and Client Preference {#selective-emission-and-client-preference}

Enabling the signal per path, method, or traffic slice (see Introduction)
limits **where the server emits** `503` with `Retry-Over-IPv6: ?1`. It does
**not** shrink an aware client's sticky IPv6 preference after that client has
received the signal: per (#client-requirements), preference remains
authority-wide until `IPv4-Unavailable-Until` (or the default period).

The usual deployment keeps a **single production hostname**. Operators who emit
the signal only on a canary path (for example `/ipv6-canary`) on that hostname
**SHOULD** expect aware clients that hit the canary to prefer IPv6 for later
requests to the rest of the authority as well. That is acceptable when IPv6
service for the authority is ready; selective emission then only controls which
IPv4 requests get an explicit signal and body, not whether sticky preference
stays on one path.

A **separate canary hostname** (a different authority, for example
`canary.example.com` alongside `www.example.com`) is optional when the operator
wants client preference from the experiment **not** to spill onto the main site
--- for example, while IPv6 on production is still unproven and users must keep
reaching the main hostname over IPv4 via ordinary Happy Eyeballs. This document
does **not** recommend renaming production to an `ipv4.` dual-name pattern;
same-authority drills on the real hostname remain the primary model. An
IPv6-only-reachable alternate URI in the response body ((#response-body)) is a
separate, human-facing escape hatch and does not redefine the authority for
machine retry.

HTML-document-only signaling on the public Internet
((#content-type-and-subresources)) is compatible with authority-wide preference:
subresources omitted from the signal can still succeed over IPv6 once the client
prefers that family.

## Idempotent Methods and Duplicate Processing {#idempotent-methods}

As described in (#client-idempotent-methods), sending `Retry-Over-IPv6: ?1`
asserts that an IPv6 replay of that request is acceptable to the responding
entity. Aware clients that receive the signal SHOULD retry after it, including
for non-idempotent methods --- which can cause duplicate processing. Clients
cannot generally determine whether a given application or resource tolerates
duplicate processing absent that assertion. Responding entities MUST NOT assume
that end-user clients will suppress IPv6 retries for non-idempotent methods.

An IPv4-unavailability response does **not** guarantee that the first request had no effect.
Duplicate risk arises when:

* **The signal is generated at an edge or load balancer** while an origin server
  already started or completed processing the request on the IPv4 path.
* **Policy races during rollout** --- IPv4-unavailability policy may be enabled or
  disabled while requests are in flight.
* **Late IPv4 responses versus an IPv6 retry** --- when Happy Eyeballs
  [@!RFC8305] or a prior IPv6 attempt is in play, a client may retry or complete
  work without deduplication at the application layer (see
  (#interaction-with-happy-eyeballs)).

Because of this uncertainty, the responding entity **SHOULD NOT** send `503` with `Retry-Over-IPv6: ?1` for non-idempotent methods such as
`POST` when an IPv6 retry of the same request would cause unacceptable duplicate
side effects, unless the application provides deduplication (for example, an
idempotency key), a request identifier, or another mechanism that makes the
retry safe. Where duplicate processing is unacceptable and no such mechanism
exists, **omitting the signal MAY be preferable** to signaling a retry the client
cannot safely evaluate.

Operators SHOULD prefer applying this signal to idempotent methods during outage
tests. APIs that must remain available for non-idempotent methods through a
planned IPv4 outage SHOULD document and implement application-level
deduplication or other safe-retry semantics explicitly.

## Measuring Outage Impact {#measuring-outage-impact}

Operators SHOULD instrument at the edge or load balancer, aggregating all
backends. Status code `503` alone is insufficient to distinguish planned IPv4
unavailability from overload: operators SHOULD count responses that include
`Retry-Over-IPv6: ?1` (or emit a dedicated metric label) rather than relying on
generic `503` dashboards. Common monitoring stacks such as Prometheus and
Grafana do not automatically parse `application/problem+json` bodies or
response headers into time series; those fields must be logged or exported
explicitly.



Metric | Source
-------|------
Signal count | `503` responses with `Retry-Over-IPv6: ?1` logged with optional token
Observed retry count | IPv6 requests carrying `Retry-Over-IPv6-Recovery` that reach the logging tier
Paired retry count | Distinct IPv4 signals correlated with observed IPv6 retry requests using matching token values
Successful HTTP recovery count | Paired IPv6 retry requests receiving a 2xx HTTP response
Unpaired signal estimate | Signal count minus distinct IPv4 signals with an observed paired IPv6 retry

`Retry-Over-IPv6-Recovery` identifies IPv6 retry attempts that reached the
logging tier, not confirmed HTTP success. Operators can correlate the
recovery header and optional token with the resulting HTTP response status
to distinguish observed retry attempts from successful HTTP recoveries.
A paired retry that receives an unsuccessful HTTP response is not counted
as a successful HTTP recovery.

The unpaired signal estimate counts IPv4 unavailability signals for which
no corresponding IPv6 retry was observed and correlated. It does not
include paired retries that subsequently fail at the HTTP or application
layer. Missing correlation may result from clients without an IPv6 path,
clients that do not implement this mechanism, absent correlation tokens,
or incomplete logging. Hard-failure counts therefore remain estimates,
rather than definitive measurements of client IPv6 reachability.

Interpreting metrics during a drill:

* **High successful HTTP recovery count with low user-visible errors** ---
  the IPv6 retry mechanism is likely functioning at the measured hop.
* **High observed retry count with elevated origin 5xx or latency** ---
  clients may reach the IPv6 ingress while downstream dependencies still
  experience failures, potentially indicating a **split-stack** deployment
  (see (#split-stack-deployments)).
* **Low observed retry count relative to signal count** --- possible
  hard failures, legacy clients, clients without an IPv6 path, or
  incomplete correlation and logging.

Operators **SHOULD** correlate edge signal and recovery metrics with **origin,
worker, and downstream dependency** health during an outage window, not rely on
edge metrics alone.

The responding entity SHOULD log recovery headers but MUST NOT alter the
response based on them.

## CDN and Reverse Proxy Deployment {#cdn-and-reverse-proxy}

When an edge terminates client IPv4 and connects to an origin over IPv6, the
**edge** sends the IPv4-unavailability signal to the client when IPv4 to the edge is disabled --- not
necessarily the origin application. The entity that generates the signal MUST know
the client-facing address family.

When ingress **terminates IPv6** from clients but uses **IPv4 toward
origin servers or pods**, disabling IPv4 **to the edge** exercises client paths;
disabling IPv4 on an **internal HTTP gateway** (ingress-to-origin, API gateway,
or service-mesh ingress) exercises **service-to-service** HTTP that still uses
operator-controlled hostnames. The same signal semantics apply on each hop where
IPv4 is intentionally unavailable.

Some deployments place a **dual-stack reverse proxy or address-family gateway**
in front of IPv4-only clients (for example an enterprise egress proxy or CGNAT
edge). Passing `503` with `Retry-Over-IPv6: ?1` through to those clients does
not enable an IPv6 retry: the client has no IPv6 path. This document does not
define a client-to-proxy message asking the gateway to retry. Instead, an
operator-controlled gateway that understands this specification **MAY** act as
an aware client toward the next hop under the **same** conditions as in
(#client-idempotent-methods): if a response from upstream carries
`Retry-Over-IPv6: ?1` on an IPv4 upstream connection, the gateway MAY retry the
same request to the same authority over IPv6 and return the upstream outcome to
the client, rather than forwarding a signal the client cannot act on. That is
not a blanket exception to Section 9.2.2 of [@!RFC9110] for proxies that invent
retries; it applies only when this signal is present, which asserts that IPv6
replay of that request is acceptable. Because responding entities **SHOULD NOT**
emit the signal for non-idempotent methods when duplicate side effects would be
unacceptable ((#idempotent-methods)), automatic gateway retry of such methods
**SHOULD be rare** in compliant deployments. Generic forwarding proxies that do
not implement this document remain under Section 9.2.2 of [@!RFC9110].

## Split-Stack and Multi-Hop Deployments {#split-stack-deployments}

In some container and cloud deployments, **public ingress** is dual-stack while
**pod or cluster networks remain IPv4-only** (or use IPv6 only for ULA or
translation, not for the paths clients use). Platform IPv6 inside the cluster
often lags public dual-stack at the edge.

The signal is emitted based on the **client-facing transport** at the responding
entity (see (#when-to-send-signal)). It does **not** probe east-west paths,
sidecars, background workers, or callbacks that use cluster-internal IPv4 names
or addresses.

A drill can therefore show **high soft-failure rates** (the client retried over
IPv6 and received success from the load balancer) while **internal HTTP** still
depends on IPv4 and fails or degrades downstream.

Operators **SHOULD** treat edge-only drills as **necessary but not sufficient**
for IPv6-only readiness. Operators **SHOULD** extend staged outages to **internal
HTTP gateways** where policy applies and **SHOULD** correlate edge signal and
recovery metrics with origin and downstream error rates during the window, as
described in (#measuring-outage-impact).

## Token Generation

Token format and validation are deployment-specific. Tokens SHOULD be
unguessable, short-lived, and loggable without affinity to the issuing server.

# Application Protocol Considerations

This section is informative. Normative HTTP-version and gRPC client behavior is
specified in (#http-versions) and (#grpc-and-other-http-apis) under
(#client-requirements). Server emission across HTTP versions is specified in
(#when-to-send-signal).

Across HTTP/1.1, HTTP/2, and HTTP/3, the on-the-wire status code and header
field definitions are unchanged; connection management for the IPv6 retry
differs mainly by multiplexing and transport. Pooled IPv4 connections,
`Alt-Svc` discovery of HTTP/3, and optional QUIC migration are discussed in
(#http-versions). Happy Eyeballs remains a connection-establishment
algorithm (see (#interaction-with-happy-eyeballs)). gRPC and similar HTTP
APIs map `503` to application-level unavailable statuses; implementations
that support this document honor `Retry-Over-IPv6` before treating
multi-address failures as hard errors (see (#grpc-and-other-http-apis)).

# Deployment Models

This section compares HTTP-layer signaling with other transition techniques.

Method | Limitation for staged outages
-------|------------------------------
DNS-only (withdraw A records) | Hard rollback; all-or-nothing blast radius; poor application errors; difficult time-bounded windows
Network ACL or routing | Complex rollback; timeouts instead of policy signals; weak metrics
Happy Eyeballs alone [@!RFC8305] | Implicit; may misattribute IPv4 policy as IPv6 brokenness
Site banner only | Applications and APIs do not see banners; no automatic IPv6 retry
HTTP 503 + Retry-Over-IPv6 (this document) | Reversible at LB; structured retry; measurable soft/hard fail; measures client-to-signaling-entity path only; status alone mixes with overload unless headers or custom metrics are used

HTTP-layer signaling complements DNS and network changes, especially when A
records remain or when the client already connected over IPv4. Internal
back-end address families and east-west paths require separate drills or
metrics (see (#split-stack-deployments)).

# Security Considerations {#security-considerations}

An attacker who can inject or modify HTTP responses could attempt to influence
client connection behavior by adding `Retry-Over-IPv6` or related header
fields. Implementations SHOULD only honor these fields on authenticated
transport connections to the intended authority.

Misuse could cause clients to prefer IPv6 paths that are slower, unavailable, or
subject to different policy than the original IPv4 path. Operators SHOULD
monitor IPv6 reachability before signaling clients to retry over IPv6.

Recovery headers and tokens are operational telemetry, not authentication.
Deployments SHOULD rate-limit and treat forged recovery signals as untrusted
hints.

The token carries no meaning to the client. An operator MAY nonetheless
generate tokens that the operator can validate when processing logs, so that
random or forged recovery reports can be discarded. For example, a deployment
might combine a site identifier (such as the authority's domain name) with a
random nonce and protect the value with a keyed authenticator (such as an HMAC)
using a secret shared across the load-balanced fleet. Such validation is for
operational filtering only; clients MUST NOT interpret token structure, and
token validation does not authenticate the client or the recovery signal.

IPv4-unavailability responses that depend on the client-facing address family SHOULD use
`Cache-Control: private, no-store` when appropriate to avoid cache poisoning.

IPv6-only-reachable alternate site links in the response body (see
(#response-body)) are advisory for human readers. Clients MUST NOT treat such
links as automatic redirects without user action. Operators MUST ensure
alternate URIs use valid certificates for the advertised name and MUST NOT
point users to untrusted third-party destinations.

This mechanism does not by itself provide confidentiality or integrity for
retried requests. Any security properties depend on the underlying transport and
application protocol in use.

# IANA Considerations {#iana-considerations}

IANA is requested to make the following registrations.

## HTTP Field Names

In the "Hypertext Transfer Protocol (HTTP) Field Name Registry"
(<https://www.iana.org/assignments/http-fields/>):

Field Name | Status | Structured Type | Reference
-----------|--------|-----------------|----------
Retry-Over-IPv6 | permanent | Item | This document, (#retry-over-ipv6)
IPv4-Unavailable-Until | permanent | - | This document, (#ipv4-unavailable-until)
Retry-Over-IPv6-Token | permanent | - | This document
Retry-Over-IPv6-Recovery | permanent | - | This document, (#retry-over-ipv6-recovery)

`Retry-Over-IPv6` is registered as a Structured Fields Item containing a
Boolean ([@!RFC9651]). The other fields in this table are not Structured Fields.

## Problem Type

This document registers the following problem type in the "HTTP Problem Types"
registry established by [@!RFC9457]:

Type URI | Title | Recommended HTTP Status Code | Reference
---------|-------|------------------------------|----------
`https://iana.org/assignments/http-problem-types#ipv4-unavailable` | IPv4 Unavailable | 503 | This document, (#response-body)

This Type URI follows the IANA HTTP Problem Types URI convention in
[@!RFC9457] and does not require a separate `urn:ietf:params:problem:`
namespace registration. The registered type indicates planned IPv4
unavailability; aware clients still key retry behavior on
`Retry-Over-IPv6: ?1`, not on the problem type alone.

This document does **not** register a new HTTP status code.

# Examples

This section is informative.

## Dual-Stack Browser

A browser receives:

~~~ http
HTTP/1.1 503 Service Unavailable
Retry-Over-IPv6: ?1
IPv4-Unavailable-Until: Sun, 07 Jun 2026 00:00:00 GMT
Cache-Control: private, no-store
Content-Length: 0

~~~

It closes the IPv4 connection, retries over IPv6, and completes the page load
without displaying an error page.

## Legacy Browser with HTML Body

The following example includes an IPv6-only-reachable alternate URI. When no
such URI is published, omit the corresponding paragraph (see
(#body-example-without-ipv6-only-site)).

~~~ http
HTTP/1.1 503 Service Unavailable
Retry-After: 86400
Content-Type: text/html; charset=utf-8

<html><body><p>This site is not available on your current
Internet connection.</p><p>The Internet is moving to a newer protocol
generation called IPv6. This service is not reachable over the older
generation (IPv4) on your network. You probably cannot fix this
yourself.</p><p>If you can open this IPv6-only address in your
browser, try:</p>
<p><a
href="https://ipv6.example.com/"
>https://ipv6.example.com/</a></p>
<p>If that does not work either, the problem may be your
network, your device, or your browser --- not necessarily
your Internet provider. Some software prefers the older
connection even when a newer one would work. Try another
browser or device if you can. You can also check whether
IPv6 works for you on a &quot;what is my IP&quot; site or an IPv6
test such as <a href="https://test-ipv6.com/"
>https://test-ipv6.com/</a>. If you still need help,
contact your organization's IT help desk, or ask your
Internet provider to check whether IPv6 works on your
connection.</p>
<p>Service over the older connection may
resume after 7 June 2026, 00:00 UTC.</p></body></html>
~~~

## Cross-Backend Recovery

Backend A (IPv4 path) returns:

~~~ http
HTTP/1.1 503 Service Unavailable
Retry-Over-IPv6: ?1
Retry-Over-IPv6-Token: "abc123"
Content-Length: 0

~~~

The client retries over IPv6; backend B receives:

~~~ http
GET /index.html HTTP/1.1
Host: example.com
Retry-Over-IPv6-Recovery: recovered; token="abc123"

~~~

An edge log pipeline joins both events on `token=abc123`.

## Ingress Soft Failure with Internal IPv4 Dependency

This example is informative. It illustrates that **edge soft failure does not
imply stack-wide IPv6 readiness** (see (#split-stack-deployments)).

1. A dual-stack client connects to public ingress over IPv4 and receives `503`
   with `Retry-Over-IPv6: ?1` (and optional `Retry-Over-IPv6-Token`).
2. The client opens an IPv6 connection and retries the same request, including
   `Retry-Over-IPv6-Recovery: recovered` (and the echoed `token` when present)
   on that **request**. Ingress accepting the IPv6 request is a **soft failure**
   at the edge: the client reached the dual-stack front door over IPv6.
3. Ingress forwards the request to a worker pod over cluster IPv4; the pod cannot
   reach a dependency that was only tested over internal IPv4, and the client
   eventually receives `502 Bad Gateway` or `504 Gateway Timeout`.

Operators observing `Retry-Over-IPv6-Recovery` together with a non-success
status SHOULD treat the edge hop as recovered for address-family purposes and
still investigate the application or dependency failure. They SHOULD NOT
conclude IPv6-only migration is complete from edge recovery metrics alone when
internal paths were not exercised.

# Appendix: Design Alternatives Considered {#design-alternatives}

This appendix is informative. It summarizes approaches considered for signaling
planned IPv4 unavailability and explains why this document uses `503 Service
Unavailable` with `Retry-Over-IPv6` and related fields, plus Problem Details
with a registered type URI.

## New Status Code (5NN / 566)

Earlier revisions of this document proposed a new 5xx status code (`5NN`, with
interim tests using `566`) analogous to `505 HTTP Version Not Supported`
(Section 15.6.6 of [@!RFC9110]): refuse to complete the request on the path
characteristic the client used (here, IPv4). A dedicated code would appear as a
distinct bucket in status-only metrics (for example Prometheus label
`status="566"`).

HTTP status codes are a scarce, generic resource (Section 16.2.2 of
[@!RFC9110]). They are potentially applicable to any resource, not one
operational practice. Where the primary deployment is closed or
operator-controlled and only aware clients change behavior, registering a new
code mainly for log or dashboard convenience puts unreasonable pressure on the
status code registry. Unaware clients treat an unrecognized 5xx as `500
Internal Server Error` and still do not switch address family. Aware clients
need the header-defined retry semantics either way. This document therefore
does **not** register a new status code.

## Existing 503 with Retry-After Only

`503 Service Unavailable` with `Retry-After` (Sections 15.6.4 and 10.2.3 of
[@!RFC9110]) tells the client to wait, then make a follow-up request. That
encodes delay-then-retry on the same path, not an immediate switch to IPv6.
Using `Retry-After` as the IPv6-retry or outage-end signal teaches the wrong
behavior. This document uses `IPv4-Unavailable-Until` for the planned IPv4
window and keeps `Retry-After` optional only for legacy clients that wait on
IPv4 (see (#ipv4-unavailable-until)).

## Existing 500 with Descriptive Body Only

`500 Internal Server Error` with a human-readable body does not provide
structured address-family retry semantics. It also misframes an intentional
policy as an unexpected server fault. Bodies alone are a poor machine trigger:
clients often decide retry policy before parsing content, and operators also
need HTML or plain text for browsers.

## Dedicated Media Type without Headers

A media type such as `application/ipv4-unavailable+json` could carry structured
fields in the body. Content-Type identifies the format of the representation; it
does not by itself trigger protocol behavior. Many clients act on status and
header fields before reading a body; bodies may be empty, stripped, or not
buffered. Human-facing `text/html` responses would lose machine signaling unless
JSON were mandatory. Recovery telemetry still needs a request header to echo a
token. This document therefore keeps response headers as the control plane and
uses `application/problem+json` with a registered problem `type` URI for
API-oriented bodies (see (#response-body)), rather than minting a dedicated
media type.

## Redirect (3xx) {#alt-3xx-redirect}

A `3xx` (Redirection) response with a `Location` URI (Section 15.4 of
[@!RFC9110]) is a poor fit. There is no standard URI flag meaning "resolve this
name for IPv6 only" on a dual-stack hostname; redirecting to the same name risks
an infinite loop or repeated IPv4 selection under Happy Eyeballs. Redirecting to
a distinct IPv6-only-reachable hostname requires DNS and certificate operations
that remain optional for human messaging in the body, not a prerequisite for
machine retry of the same target URI. For IPv4-only clients, a redirect to an
IPv6-only name typically becomes a connection or name-resolution failure rather
than a stable HTTP error with a representation.

## Misdirected Request (421) {#alt-421}

`421 Misdirected Request` (Section 15.5.20 of [@!RFC9110]) rejects a request
when connection context is inappropriate and allows retry on a different
connection. It is defined for HTTP origin routing and connection coalescing
(Section 7.4 of [@!RFC9110]), not for intentional IPv4 path withdrawal.
Reusing it risks confusion with existing HTTP/2 deployments and still requires
IPv6-specific header fields.

## Chosen Approach

This document uses:

* **`503 Service Unavailable`** as the status code (already registered;
  maps cleanly in many stacks, including gRPC HTTP-to-RPC mapping);
* **`Retry-Over-IPv6: ?1`** as the mandatory machine trigger for address-family
  retry;
* optional **`IPv4-Unavailable-Until`**, **`Retry-Over-IPv6-Token`**, and
  **`Retry-Over-IPv6-Recovery`** for window and soft/hard failure telemetry; and
* **`application/problem+json`** with a registered problem type URI for
  machine-readable bodies, without a new status code or dedicated media type.

Aware clients key retry behavior on `Retry-Over-IPv6: ?1` on an IPv4
connection (see (#client-requirements)), not on every `503`.

# Acknowledgments {#acknowledgments}

The authors thank the following people who contributed suggestions and
editorial improvements to this document:

* Sulabh Soneji
* Yunpeng Li

<reference anchor="IETF71-IPV4-OUTAGE" target="https://web.archive.org/web/20111016062408/wiki.tools.isoc.org/IETF71_IPv4_Outage">
  <front>
    <title>IETF 71 IPv4 Outage</title>
    <author>
      <organization>Internet Society</organization>
    </author>
    <date year="2008"/>
  </front>
</reference>

<reference anchor="WORLD-IPV6-DAY" target="https://www.worldipv6launch.org/faq/">
  <front>
    <title>World IPv6 Launch FAQ</title>
    <author>
      <organization>Internet Society</organization>
    </author>
  </front>
</reference>

<reference anchor="WORLD-IPV6-LAUNCH" target="https://www.worldipv6launch.org/">
  <front>
    <title>World IPv6 Launch</title>
    <author>
      <organization>Internet Society</organization>
    </author>
  </front>
</reference>

<reference anchor="KONEC-IPV4-CZ" target="https://konecipv4.cz/en/">
  <front>
    <title>Konec IPv4 - Czech Republic IPv4 End Date</title>
    <author>
      <organization>CZ.NIC</organization>
    </author>
  </front>
</reference>

<reference anchor="NL-FS-IPV6" target="https://www.forumstandaardisatie.nl/open-standaarden/ipv6">
  <front>
    <title>Internet Protocol version 6 (IPv6)</title>
    <author>
      <organization>Forum Standaardisatie</organization>
    </author>
  </front>
</reference>

<reference anchor="OMB-M-21-07" target="https://www.whitehouse.gov/wp-content/uploads/2020/11/M-21-07.pdf">
  <front>
    <title>Completing the Transition to Internet Protocol Version 6 (IPv6)</title>
    <author>
      <organization>Office of Management and Budget</organization>
    </author>
    <date year="2020" month="November"/>
  </front>
</reference>

<reference anchor="WA-EA-04" target="https://watech.wa.gov/policies/internet-protocol-version-6-ipv6-implementation-policy">
  <front>
    <title>Internet Protocol Version 6 (IPv6) Implementation Policy</title>
    <author>
      <organization>Washington State Office of the Chief Information Officer</organization>
    </author>
  </front>
</reference>

<reference anchor="TEST-IPV6" target="https://test-ipv6.com/">
  <front>
    <title>Test your IPv6</title>
    <author>
      <organization>test-ipv6.com</organization>
    </author>
  </front>
</reference>

<reference anchor="GRPC-HTTP-MAPPING" target="https://github.com/grpc/grpc/blob/master/doc/http-grpc-status-mapping.md">
  <front>
    <title>HTTP to gRPC Status Code Mapping</title>
    <author>
      <organization>gRPC Authors</organization>
    </author>
  </front>
</reference>

<reference anchor="HEV3" target="https://datatracker.ietf.org/doc/html/draft-ietf-happy-happyeyeballs-v3-06">
  <front>
    <title>Happy Eyeballs Version 3: Better Connectivity Using Concurrency</title>
    <author initials="T." surname="Pauly" fullname="Tommy Pauly">
      <organization>Apple Inc.</organization>
    </author>
    <author initials="D." surname="Schinazi" fullname="David Schinazi">
      <organization>Google LLC</organization>
    </author>
    <author initials="N." surname="Jaju" fullname="Nidhi Jaju">
      <organization>Google LLC</organization>
    </author>
    <author initials="K." surname="Ishibashi" fullname="Kenichi Ishibashi">
      <organization>Google LLC</organization>
    </author>
    <date year="2026" month="November"/>
  </front>
</reference>

{backmatter}
