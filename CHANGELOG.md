# Changelog

Significant content changes to `draft-martin-retry-over-ipv6.md` are recorded here.
Formatting-only edits are omitted unless they affect published semantics.

**Submitted to IETF:** `draft-martin-retry-over-ipv6-00` (2026-06-06) and
`draft-martin-retry-over-ipv6-01` (2026-06-11) are on the
[IETF Datatracker](https://datatracker.ietf.org/doc/draft-martin-retry-over-ipv6/).

## [Unreleased]

- **Happy Eyeballs and HTTP versions (#24):** Document that a reused IPv4
  connection can deliver `503` + `Retry-Over-IPv6` after a planned window
  starts, without a new Happy Eyeballs race. Require evaluation of the signal
  before treating Alt-Svc HTTP/3 discovery as recovery. Note that QUIC
  migration and `preferred_address` are optional and can hide IPv4 signal
  counts. Do not define HTTP/2 PING or QUIC probe timeouts. Update the HEV3
  reference to `draft-ietf-happy-happyeyeballs-v3-06`.
- **Acknowledgments:** Add Yunpeng Li.

## [draft-martin-retry-over-ipv6-07] - 2026-12-14

- **Docs:** Independent Go client interoperability observations from the
  December 2026 planned IPv4-unavailability drill
  (`docs/go-client-interoperability.md`).
- **Acknowledgments:** Keep Sulabh Soneji in Acknowledgments (not a document
  co-author).
- **Build:** document date 2026-12-14.
- Version bump to `-07`.

## [draft-martin-retry-over-ipv6-06] - 2026-12-02

- **Happy Eyeballs:** Informative note that modest server-side IPv4 path
  friction outside planned outage windows is optional dual-stack practice; it
  does not replace `503` + `Retry-Over-IPv6` and is not the client HE delay.
- **Recovery header (#2):** `Retry-Over-IPv6-Recovery` marks the IPv6 retry
  attempt (request header sent before the response); success is inferred from
  the response/status join. Align MUST/SHOULD; fix soft-failure example that
  treated recovery as a response header.
- **HTTP scope (#3):** Keep signal request-scoped; treat IPv4 connection close
  on HTTP/2 and HTTP/3 as connection management (drain/cancel other streams per
  client policy), not connection-scoped HTTP invalidation.
- **Client preference (#4):** Keep authority-wide IPv6 preference after the
  signal (drill stickiness); clarify that selective/canary **emission** does
  not limit that preference --- use a separate host or IPv6-ready authority.
- **Idempotent retry (#5):** `Retry-Over-IPv6: ?1` asserts IPv6 replay is
  acceptable for that request (RFC 9110 §9.2.2); no client-to-proxy "retry
  over IPv6" hop; operator dual-stack gateways MAY act as aware clients
  upstream under the same rules as UAs; server SHOULD NOT on unsafe
  non-idempotent methods makes gateway POST retry rare.
- **IANA (#6):** Register `Retry-Over-IPv6` as Structured Fields Item
  (Boolean); fix Problem Type table to RFC 9457 fields; use
  `https://iana.org/assignments/http-problem-types#ipv4-unavailable` instead
  of a `urn:ietf:params:problem:` URI. Clarify Item vs bare `sf-boolean`:
  parse as Item, ignore unrecognized parameters, do not string-match `?1`.
- **Structure (#7):** Move normative HTTP/2, HTTP/3, and gRPC requirements into
  Client/Server Requirements; leave Application Protocol Considerations
  informative; move Design Alternatives to an appendix after Examples.
- **Acknowledgments:** Add Sulabh Soneji.
- **Docs (#10):** NGINX/Apache examples default to HTML `Accept` gating on the
  public Internet; controlled environments may still signal all IPv4 requests.
- **Docs (#9):** Verification notes for `curl -6` IPv4-mapped peers, HE race
  diagnosis (`--trace-time` / `time_connect`), and `scripts/happy.py`.
- **Build:** document date 2026-12-02.
- Version bump to `-06`.

## [draft-martin-retry-over-ipv6-05] - 2026-10-05

- **When to send (§):** on the public Internet, operators **SHOULD** prefer
  emitting `503` + `Retry-Over-IPv6` only for human-facing HTML documents and
  omit typical subresources (images, scripts, stylesheets, fonts); non-interactive
  clients (e.g. webmail image loads) otherwise see a broken asset with no
  explanation. Operator-controlled environments **MAY** still signal all IPv4
  requests for fuller measurement. Cross-reference from Intended Deployment.
- **Docs:** operational checklist notes HTML-document-only signaling on the
  public Internet.
- **Build:** document date 2026-10-05.
- Version bump to `-05`.

## [draft-martin-retry-over-ipv6-04] - 2026-07-28

- **Introduction:** note DNS/network IPv4 withdrawal is all-or-nothing for blast
  radius; HTTP-layer signaling can limit exposure per host/path/slice.
- **Semantic pivot:** drop the proposed `5NN` / `566` status code. Planned IPv4
  unavailability is signaled with existing **`503 Service Unavailable`** plus
  **mandatory** `Retry-Over-IPv6: ?1`.
- **Design alternatives (§):** informative discussion of new status code,
  `503`+`Retry-After` only, `500`+body, dedicated media type without headers,
  `3xx`, and `421`; document why headers + `503` + Problem Details `type` wins.
- **Problem Details:** register `urn:ietf:params:problem:ipv4-unavailable`;
  prefer `application/problem+json` (no new media type). Headers remain the
  primary machine trigger for address-family retry.
- **IANA:** remove HTTP status code registration; keep field names; add problem
  type registration. Cite RFC 9457 as normative for the problem type.
- **Ops/metrics:** note that `503` alone mixes with overload; count the header
  (or a custom metric). Prometheus/Grafana do not auto-parse problem+json.
- **gRPC:** rely on existing `503`→`UNAVAILABLE` mapping; honor
  `Retry-Over-IPv6` before same-path retry.
- **Docs:** server examples (`docs/`) updated from `566` to `503`+headers.
- Version bump to `-04`.

## [draft-martin-retry-over-ipv6-03] - 2026-07-19

- **Intended deployment (§1.3):** soften public-Internet guidance from
  **SHOULD NOT** to use-with-care (annoyance, support load, advance notice);
  note that even controlled environments need a shared signal because operators
  do not control all software and libraries.
- **About This Document:** removable note with GitHub source, Datatracker,
  v6ops discussion, httpbis expert input; tests use `566`, prose uses `5NN`.
- **Status code:** normative `5NN` placeholder per RFC 9110 §16.2.2; soft-request
  IANA assign **566**; 505 analogy; expanded new-status-code checklist (scope,
  content, cacheability); why not 3xx (no IPv6-only URI flag, loop risk,
  DNS/cert cost, IPv4-only clients get connection failures not logged HTTP errors).
- **Response body:** optional IPv6-only-reachable alternate site link for humans
  (examples use `example.com` / `ipv6.example.com` per RFC 2606); separate
  example bodies with and without that link; moderate ISP-help wording so
  Happy Eyeballs / client preference is not blamed on the provider; MAY
  suggest a "what is my IP" or IPv6 evaluation check (e.g. test-ipv6.com);
  machines keep same-authority `Retry-Over-IPv6`.
- **IANA / Security:** soft-request wording; advisory-link security notes.
- **Build:** set `consensus = true` in the Markdown title block (mmark);
  wrap long HTML example URL in the draft text.
- Version bump to `-03`.

## [draft-martin-retry-over-ipv6-02] - 2026-06-30

- **Status code selection (§3.1):** informative rationale for 5xx class vs
  hypothetical 466 (4xx); legacy x00 fallback per RFC 9110 §15; why not 421;
  caching note.
- **Happy Eyeballs (§5.1.5):** RFC 6555/8305/HEv3 scope; typical 566 race
  outcomes; informative browser/gRPC/Rest.li retry behavior (no automatic
  IPv6 retry without this spec).
- **gRPC (§10):** cite HTTP-to-gRPC status mapping; 566 → UNAVAILABLE vs
  default UNKNOWN for unregistered codes.
- **Anchors:** {#grpc-and-other-http-apis}, {#transitional-fallback},
  {#security-considerations}.
- **References:** GRPC-HTTP-MAPPING, HEV3 (informative).
- Version bump to `-02`.

## [draft-martin-retry-over-ipv6-01] - 2026-06-11 (submitted)

Submitted to the IETF; see
<https://datatracker.ietf.org/doc/draft-martin-retry-over-ipv6/>.

- **Introduction (§1.1):** note that government IPv6 mandates are often only
  partially met, possibly for lack of application-layer transition mechanisms
  this document addresses; additional examples (US OMB M-21-07, Netherlands,
  Washington State EA-04); Czech Republic as rare fixed IPv4 end date; IETF 71
  (March 2008) meeting-network IPv4 outage as early precedent
  ([@?IETF71-IPV4-OUTAGE]).
- **Intended deployment (§1.3):** primary use in operator-controlled /
  closed environments; **SHOULD NOT** routine public-Internet deployment;
  viable interim step when an IPv4 outage is obligatory; public 6/6 drills
  with notice remain **MAY**.
- **Split-stack (§8.5):** container/cloud north-south vs east-west; edge soft
  failure vs internal IPv4; multi-hop drills and metrics correlation.
- **Terminology (§1.5):** soft/hard failure scoped per signaling hop, not
  end-to-end.
- **Measuring outage impact (§8.3):** interpret edge metrics with origin/downstream
  health; split-stack pitfall table.
- **Scope (§1.2):** HTTP-first focus (enterprise APIs, microservices); CNI/prefix
  delegation out of scope; internal HTTP gateways **MAY** use same signaling;
  HTTP-version-agnostic signaling (HTTP/1.1, HTTP/2, HTTP/3) with
  transport-layer IPv4 detection.
- **Technical motivation (§1.4):** asymmetric dual-stack, internal HTTP entry
  points; clarify examples as HTTP-carried APIs (REST, gRPC, GraphQL, JSON-RPC).
- **CDN/proxy (§8.4):** internal gateway variant; **Deployment models (§10):**
  client-to-signaling-entity limitation.
- **Examples (§13.4):** ingress soft failure with internal IPv4 dependency.
- **Abstract:** intended deployment audience; enterprise/internal focus; no
  section references (idnits); no normative references (idnits).
- **README / CHANGELOG:** note that `-00` is submitted and link to IETF Datatracker.
- **Submission hygiene:** Unicode em/en dashes replaced with ASCII (`---`, `-`)
  for Datatracker XML checks.
- **Build:** `scripts/fix-mmark-xml.py` removes mmark's invalid outer
  `References` wrapper; title-block `date` moved above `[seriesInfo]` (TOML
  scoping).
- **HTTP versions (informative):** deployment notes for HTTP/1.1, HTTP/2
  (connection-level `566`), HTTP/3 (QUIC, concurrent connections), and Alt-Svc;
  gRPC subsection retitled.
- **Security considerations (§11):** optional operator-validatable tokens (e.g.
  site identifier + nonce + HMAC) for log filtering; not client authentication.
- **Happy Eyeballs (§5.1.5):** RFC 8305 scope (transport vs HTTP); IPv6-first
  vs RTT-driven IPv4 preference; `5xx` not defined as race-wide failure per
  RFC 8305 §9.2.
- **Idempotent methods:** brief client retry note restored in §7.3; server and
  operator guidance remains in §8.2 ({#idempotent-methods}).
- **Response body (§6):** guidance for non-technical readers (IPv6 transition
  context, relay text for ISP/IT, no self-service assumptions); standard
  example plain-text and HTML wording.
- Server guidance: operators **MAY** omit `566` on the IPv4 loopback interface
  (`127.0.0.0/8`), since loopback often stays up during planned routable IPv4
  outages (health checks, local admin).

## [draft-martin-retry-over-ipv6-00] - 2026-06-06 (submitted)

Initial Internet-Draft: **HTTP Signaling of Planned IPv4 Unavailability**.
Submitted to the IETF; see
<https://datatracker.ietf.org/doc/draft-martin-retry-over-ipv6/>.

- Motivation for planned IPv4 outages (World IPv6 Day/Launch context, HTTP-layer
  vs network/DNS-only approaches).
- **`566` (IPv4 Unavailable)** status code with rationale for the 6/6 mnemonic;
  transitional **`503`** fallback with **`Retry-Over-IPv6: ?1`**.
- Response header fields: **`Retry-Over-IPv6`**, **`IPv4-Unavailable-Until`**,
  **`Retry-Over-IPv6-Token`** (ABNF and semantics).
- Request header **`Retry-Over-IPv6-Recovery`**, connection lifecycle guidance,
  cross-backend logging, and Happy Eyeballs interaction.
- Client requirements (IPv6 retry, loop prevention, recovery signaling,
  idempotent methods, NAT64 notes).
- Server and operational considerations (when to send 566, metrics, CDN/proxy,
  token generation, transitional fallback).
- Informative application-protocol notes (gRPC), deployment model comparison,
  security considerations, IANA registrations, and worked examples.
