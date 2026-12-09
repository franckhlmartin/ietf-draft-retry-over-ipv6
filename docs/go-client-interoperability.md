# Independent Go client and December 2026 interoperability observations

An independent experimental Go client implements the client-side Retry-over-IPv6 request flow described in [draft-martin-retry-over-ipv6](../draft-martin-retry-over-ipv6.md). It uses separate IPv4-only (`tcp4`) and native IPv6-only (`tcp6`) HTTPS transports, detects `503` responses carrying `Retry-Over-IPv6: ?1`, and sends an IPv6 retry with `Retry-Over-IPv6-Recovery`.

- [Go implementation and tests](https://github.com/sulabhpsoneji/retry-over-ipv6-go)
- [December 6, 2026 interoperability report](https://github.com/sulabhpsoneji/retry-over-ipv6-go/blob/main/experiments/REPORT-2026-12-06.md)
- [Five-site experiment collector](https://github.com/sulabhpsoneji/retry-over-ipv6-go/blob/main/experiments/collect-drill.sh)

## Observed results

During the December 6, 2026 coordinated planned IPv4-unavailability drill:

- Two active-drill observation rounds produced **10 successful native-IPv6 HTTP recoveries in 10 client attempts** across five publicly participating authorities. Each successful attempt began with IPv4 HTTP `503` plus `Retry-Over-IPv6: ?1` and ended with IPv6 HTTP `200`.
- Baseline and post-drill rounds produced **10 `NO_RETRY_SIGNAL` classifications** with initial IPv4 HTTP `200`, and no IPv6 retry.
- An earlier active-drill round produced **five `NO_IPV6_ROUTE` classifications** when the test machine had no usable native IPv6 path. These were client-network limitations, not evidence that all five servers lacked IPv6 reachability.
- A diagnostic `curl -6` request initially connected to an IPv4-mapped address; the experiment therefore checked the actual connected peer and used an explicit native IPv6 transport for recovery.
- One authority returned an unquoted `Retry-Over-IPv6-Token` response value, whereas Section 4.3.1 specifies HTTP `quoted-string`. The client rejected that value as a token; any effect on server-side correlation remains unverified.

These are **limited observational results**, not a conformance test or general success-rate estimate. Tests used sequential HTTPS GET requests; no server-side token-correlation logs were available. The report documents methodology, exact collection timestamps, and additional limitations. Raw logs and correlation tokens are not published.

## Reproducing the experiment

From the Go client repository root:

```sh
go test ./...
./experiments/collect-drill.sh
```

The collector sends live requests to public services, and results depend on whether the servers are participating in a scheduled drill. Successful native-IPv6 recovery also requires a working native IPv6 path from the client.
