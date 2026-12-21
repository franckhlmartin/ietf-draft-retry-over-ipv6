#!/usr/bin/env python3
"""Portable TCP Happy Eyeballs probing tool (measurement, not a client stack).

Measures per-endpoint TCP connection establishment times for dual-stack hosts,
similar to the C tool https://github.com/vbajpai/happy (Schoenwälder / Bajpai).
DNS resolution time is displayed separately and is never included in connect
timings. This script does not implement RFC 8305 / Happy Eyeballs v3; it only
measures inputs to that race and prints informative Connection Attempt Delay
(CAD) projections.

Clean-room reimplementation of the metric and CLI shape; not a copy of happy.c.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import errno
import selectors
import socket
import sys
import time
from dataclasses import dataclass, field
from typing import Iterable, Sequence

DEFAULT_PORT = 80
DEFAULT_QUERIES = 3
DEFAULT_TIMEOUT_MS = 2000
DEFAULT_DELAY_MS = 25
DEFAULT_CAD_MS = (0, 200, 250)  # no head-start; curl; RFC 8305 recommendation


@dataclass
class EndpointResult:
    host: str
    port: int
    family: int
    addr: str
    sockaddr: tuple
    canonname: str = ""
    reverse: str = ""
    times_us: list[int | None] = field(default_factory=list)

    @property
    def family_label(self) -> str:
        return "IPv6" if self.family == socket.AF_INET6 else "IPv4"

    def successful_times(self) -> list[int]:
        return [t for t in self.times_us if t is not None and t >= 0]

    def average_us(self) -> float | None:
        ok = self.successful_times()
        if not ok:
            return None
        return sum(ok) / len(ok)


def now_us() -> int:
    return time.perf_counter_ns() // 1000


def format_ms(us: int | float | None) -> str:
    if us is None:
        return "-"
    return f"{us / 1000.0:.3f}"


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    epilog = """\
Manual
------
This tool resolves each hostname with getaddrinfo(3), then measures TCP
connection establishment time to every returned address using staggered
non-blocking connect() calls. Each sample is timed from that connect()
start until the handshake finishes, including while later SYNs are still
being staggered. DNS duration is shown separately and is NOT included in
connect timings (same metric boundary as vbajpai/happy).

It is a measurement aid for dual-stack / Happy Eyeballs diagnosis, not an
RFC 8305 or Happy Eyeballs v3 client. After timings it prints informative
projections for Connection Attempt Delay (CAD) values (default: 0 ms for
a simultaneous start, 200 ms as used by curl, 250 ms as recommended by
RFC 8305). OS address order may differ from browsers.

Machine-readable format (-m)
----------------------------
Semicolon-separated fields. Lines starting with '#' are comments (a field
legend is printed once at the start of -m output).

  RESOLVE.0;timestamp;status;hostname;port;dns_us
    timestamp  Unix time (seconds since 1970-01-01 UTC) when this run started
               (same value on every line of one invocation, by design)
    status     OK or FAIL (name resolution)
    dns_us     AF_UNSPEC getaddrinfo duration in microseconds
               (app-visible resolve; not part of connect time)

  RESOLVE.4;timestamp;status;hostname;port;dns_us   (--dns-detail)
  RESOLVE.6;timestamp;status;hostname;port;dns_us   (--dns-detail)
    Separate AF_INET / AF_INET6 getaddrinfo timings (run in parallel).
    Useful when the stub issues A and AAAA as distinct work; still NSS-based
    (not raw wire DNS / CNAME RTT).

  DNS.0;timestamp;status;hostname;address;canonname;reverse
    (emitted with -a) canonname / reverse may be empty

  HAPPY.0;timestamp;status;hostname;port;address;t1_us;t2_us;...
    status     OK if at least one sample was attempted; FAIL otherwise
    tN_us      connect establishment time in microseconds for query N
               (DNS excluded). Negative value = timeout (-timeout_us).
               Empty field = hard failure (no timing).

Examples
--------
  # Human-readable connect times + DNS detail, sorted by average:
  python3 scripts/happy.py -acs www.ietf.org

  # Split A/AAAA-style resolve timings (RESOLVE.4 / RESOLVE.6 with -m):
  python3 scripts/happy.py -acs --dns-detail -p 443 ipv6forum.com

  # Compare why one host may lose IPv6 under curl HE (~200 ms CAD):
  python3 scripts/happy.py -acs -p 443 ipv6forum.com whynoipv6.com

  # Machine-readable output (HAPPY.0 / RESOLVE.0 / DNS.0 lines):
  python3 scripts/happy.py -m -q 5 -p 443 example.com

  # Targets from a file (one hostname per line) or stdin:
  python3 scripts/happy.py -acs -f hosts.txt
  printf 'www.ietf.org\\nexample.com\\n' | python3 scripts/happy.py -acs -f -

See also: docs/README.md (Verification), https://github.com/vbajpai/happy
"""
    parser = argparse.ArgumentParser(
        prog="happy.py",
        description=(
            "TCP Happy Eyeballs probing tool: measure per-endpoint connect "
            "times (DNS shown separately; not an RFC 8305 client)."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=epilog,
    )
    parser.add_argument(
        "-a",
        action="store_true",
        help="show DNS detail (canonical name and reverse mapping per endpoint)",
    )
    parser.add_argument(
        "-c",
        action="store_true",
        help="measure TCP connect time per endpoint (default if no mode selected)",
    )
    parser.add_argument(
        "-s",
        action="store_true",
        help="sort endpoints by average successful connect time",
    )
    parser.add_argument(
        "-m",
        action="store_true",
        help="machine-readable semicolon output (HAPPY.0 / RESOLVE.0 / DNS.0)",
    )
    parser.add_argument(
        "-p",
        dest="ports",
        type=int,
        action="append",
        metavar="port",
        help=f"TCP port to probe (default: {DEFAULT_PORT}; repeatable)",
    )
    parser.add_argument(
        "-q",
        dest="nqueries",
        type=int,
        default=DEFAULT_QUERIES,
        metavar="nqueries",
        help=f"connect attempts per endpoint (default: {DEFAULT_QUERIES})",
    )
    parser.add_argument(
        "-t",
        dest="timeout_ms",
        type=int,
        default=DEFAULT_TIMEOUT_MS,
        metavar="timeout",
        help=f"connect timeout in milliseconds (default: {DEFAULT_TIMEOUT_MS})",
    )
    parser.add_argument(
        "-d",
        dest="delay_ms",
        type=int,
        default=DEFAULT_DELAY_MS,
        metavar="delay",
        help=f"stagger between SYN starts in milliseconds (default: {DEFAULT_DELAY_MS})",
    )
    parser.add_argument(
        "-f",
        dest="file",
        metavar="file",
        help="read target hostnames from file, or '-' for stdin",
    )
    parser.add_argument(
        "--cad",
        dest="cad_ms",
        type=int,
        action="append",
        metavar="ms",
        help=(
            "Connection Attempt Delay(s) for HE projections in ms "
            f"(default: {', '.join(str(c) for c in DEFAULT_CAD_MS)}; "
            "0 = simultaneous start; repeatable)"
        ),
    )
    parser.add_argument(
        "--dns-detail",
        action="store_true",
        help=(
            "also time AF_INET and AF_INET6 getaddrinfo separately (parallel); "
            "with -m emit RESOLVE.4 and RESOLVE.6"
        ),
    )
    parser.add_argument(
        "hosts",
        nargs="*",
        metavar="hostname",
        help="target hostname(s)",
    )
    args = parser.parse_args(argv)

    if not args.c and not args.a:
        args.c = True

    if args.ports is None:
        args.ports = [DEFAULT_PORT]
    if args.nqueries < 1:
        parser.error("-q nqueries must be >= 1")
    if args.timeout_ms < 1:
        parser.error("-t timeout must be >= 1")
    if args.delay_ms < 0:
        parser.error("-d delay must be >= 0")
    if args.cad_ms is None:
        args.cad_ms = list(DEFAULT_CAD_MS)
    if any(cad < 0 for cad in args.cad_ms):
        parser.error("--cad must be >= 0")

    return args


def load_hosts(args: argparse.Namespace) -> list[str]:
    hosts: list[str] = list(args.hosts)
    if args.file is not None:
        if args.file == "-":
            lines = sys.stdin.read().splitlines()
        else:
            with open(args.file, encoding="utf-8") as fh:
                lines = fh.read().splitlines()
        for line in lines:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            hosts.append(line)
    if not hosts:
        print("happy.py: no targets specified (hostname... or -f file)", file=sys.stderr)
        sys.exit(2)
    return hosts


def reverse_lookup(addr: str) -> str:
    try:
        name, _aliases, _addrs = socket.gethostbyaddr(addr)
        return name
    except OSError:
        return ""


@dataclass
class FamilyResolve:
    """Timed getaddrinfo for one address family."""

    family: int
    dns_us: int
    ok: bool
    error: str | None = None

    @property
    def tag(self) -> str:
        return "6" if self.family == socket.AF_INET6 else "4"


@dataclass
class ResolveResult:
    endpoints: list[EndpointResult]
    dns_us: int | None
    error: str | None
    family: list[FamilyResolve] = field(default_factory=list)


def _getaddrinfo_timed(
    host: str, port: int, family: int
) -> tuple[list, int, str | None]:
    """Return (addrinfo list, elapsed_us, error_or_None)."""
    t0 = now_us()
    try:
        infos = socket.getaddrinfo(
            host,
            port,
            family=family,
            type=socket.SOCK_STREAM,
            proto=socket.IPPROTO_TCP,
            flags=socket.AI_ADDRCONFIG,
        )
    except socket.gaierror as exc:
        return [], now_us() - t0, str(exc)
    return infos, now_us() - t0, None


def resolve_family(host: str, port: int, family: int) -> FamilyResolve:
    _infos, dns_us, err = _getaddrinfo_timed(host, port, family)
    return FamilyResolve(
        family=family,
        dns_us=dns_us,
        ok=err is None,
        error=err,
    )


def resolve_host(
    host: str,
    port: int,
    want_reverse: bool,
    dns_detail: bool,
) -> ResolveResult:
    """AF_UNSPEC resolve for endpoints; optional parallel AF_INET/AF_INET6 timings."""
    infos, dns_us, err = _getaddrinfo_timed(host, port, socket.AF_UNSPEC)
    if err is not None:
        result = ResolveResult(endpoints=[], dns_us=dns_us, error=err)
    else:
        seen: set[tuple[int, str, int]] = set()
        endpoints: list[EndpointResult] = []
        for family, _socktype, _proto, canonname, sockaddr in infos:
            if family not in (socket.AF_INET, socket.AF_INET6):
                continue
            addr = sockaddr[0]
            key = (family, addr, sockaddr[1])
            if key in seen:
                continue
            seen.add(key)
            ep = EndpointResult(
                host=host,
                port=port,
                family=family,
                addr=addr,
                sockaddr=sockaddr,
                canonname=canonname or "",
            )
            if want_reverse:
                ep.reverse = reverse_lookup(addr)
            endpoints.append(ep)
        result = ResolveResult(endpoints=endpoints, dns_us=dns_us, error=None)

    if dns_detail:
        # Parallel family resolves approximate HE dual-query; still NSS/stub.
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            fut4 = pool.submit(resolve_family, host, port, socket.AF_INET)
            fut6 = pool.submit(resolve_family, host, port, socket.AF_INET6)
            result.family = [fut4.result(), fut6.result()]

    return result


@dataclass
class _PendingConnect:
    ep: EndpointResult
    sock: socket.socket
    t0: int
    done: bool = False
    result: int | None = None


def _start_connect(ep: EndpointResult) -> _PendingConnect | None:
    try:
        sock = socket.socket(ep.family, socket.SOCK_STREAM)
    except OSError:
        return None
    sock.setblocking(False)
    t0 = now_us()
    try:
        err = sock.connect_ex(ep.sockaddr)
    except OSError:
        sock.close()
        return None
    pending = _PendingConnect(ep=ep, sock=sock, t0=t0)
    if err in (0, errno.EISCONN):
        pending.done = True
        pending.result = now_us() - t0
        sock.close()
    elif err not in (errno.EINPROGRESS, errno.EWOULDBLOCK, errno.EAGAIN):
        pending.done = True
        pending.result = None
        sock.close()
    return pending


def _drop_pending(
    sel: selectors.BaseSelector,
    sock_map: dict[int, _PendingConnect],
    pending: _PendingConnect,
) -> None:
    fd = pending.sock.fileno()
    try:
        sel.unregister(pending.sock)
    except Exception:
        pass
    try:
        pending.sock.close()
    except OSError:
        pass
    sock_map.pop(fd, None)


def _complete_pending(pending: _PendingConnect) -> bool:
    """Stamp a finished connect. Return True when the socket is done."""
    if pending.done:
        return True
    try:
        so_err = pending.sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
    except OSError:
        pending.result = None
        pending.done = True
        return True
    if so_err == 0:
        pending.result = now_us() - pending.t0
        pending.done = True
        return True
    if so_err not in (errno.EINPROGRESS, errno.EWOULDBLOCK, errno.EAGAIN):
        pending.result = None
        pending.done = True
        return True
    return False


def _expire_pending(
    sel: selectors.BaseSelector,
    sock_map: dict[int, _PendingConnect],
    timeout_us: int,
) -> None:
    now = now_us()
    for pending in list(sock_map.values()):
        if pending.done:
            _drop_pending(sel, sock_map, pending)
            continue
        if now - pending.t0 >= timeout_us:
            pending.result = -timeout_us
            pending.done = True
            _drop_pending(sel, sock_map, pending)


def _harvest_pending(
    sel: selectors.BaseSelector,
    sock_map: dict[int, _PendingConnect],
    timeout_s: float,
) -> None:
    if not sock_map:
        return
    for key, _events in sel.select(timeout=max(0.0, timeout_s)):
        pending = sock_map.get(key.fd)
        if pending is None or pending.done:
            continue
        if _complete_pending(pending):
            _drop_pending(sel, sock_map, pending)


def _seconds_until_timeout(
    sock_map: dict[int, _PendingConnect], timeout_us: int
) -> float:
    now = now_us()
    remaining_us = min(
        (pending.t0 + timeout_us) - now for pending in sock_map.values()
    )
    return max(0.0, remaining_us / 1_000_000.0)


def _poll_pending(
    sel: selectors.BaseSelector,
    sock_map: dict[int, _PendingConnect],
    timeout_us: int,
    wait_s: float | None,
) -> None:
    """Harvest completions until wait_s elapses, or until every socket finishes.

    wait_s is None after the last SYN of a round: keep polling until each
    connect succeeds, fails, or reaches its own timeout.
    """
    deadline = None if wait_s is None else time.perf_counter() + max(0.0, wait_s)
    while True:
        _expire_pending(sel, sock_map, timeout_us)
        if wait_s is None:
            if not sock_map:
                return
            _harvest_pending(
                sel, sock_map, _seconds_until_timeout(sock_map, timeout_us)
            )
            continue
        remaining = deadline - time.perf_counter()
        if remaining <= 0:
            if sock_map:
                _harvest_pending(sel, sock_map, 0.0)
                _expire_pending(sel, sock_map, timeout_us)
            return
        if not sock_map:
            time.sleep(remaining)
            return
        wait = min(remaining, _seconds_until_timeout(sock_map, timeout_us))
        _harvest_pending(sel, sock_map, wait)


def measure_endpoints(
    endpoints: list[EndpointResult],
    nqueries: int,
    timeout_ms: int,
    delay_ms: int,
) -> None:
    """Stagger SYN starts across endpoints; collect nqueries samples each.

    Within each round, start non-blocking connects with a short delay between
    SYN starts (original happy behaviour). Completions are harvested during
    those delays, so each sample is the time from that connect() start until
    the handshake finishes (DNS excluded).
    """
    timeout_us = timeout_ms * 1000
    delay_s = delay_ms / 1000.0
    for round_i in range(nqueries):
        pending: list[_PendingConnect] = []
        sel = selectors.DefaultSelector()
        sock_map: dict[int, _PendingConnect] = {}
        try:
            for i, ep in enumerate(endpoints):
                if delay_ms and (i > 0 or round_i > 0):
                    _poll_pending(sel, sock_map, timeout_us, delay_s)
                started = _start_connect(ep)
                if started is None:
                    ep.times_us.append(None)
                    continue
                pending.append(started)
                if started.done:
                    continue
                sel.register(started.sock, selectors.EVENT_WRITE)
                sock_map[started.sock.fileno()] = started
                _harvest_pending(sel, sock_map, 0.0)
            _poll_pending(sel, sock_map, timeout_us, None)
        finally:
            for leftover in list(sock_map.values()):
                if not leftover.done:
                    leftover.result = -timeout_us
                    leftover.done = True
                _drop_pending(sel, sock_map, leftover)
            sel.close()

        for started in pending:
            started.ep.times_us.append(started.result)


def he_projection(
    endpoints: Sequence[EndpointResult], cad_ms: int
) -> str:
    """Heuristic: IPv6 gets a CAD head-start; report which family would win."""
    v6 = [e.average_us() for e in endpoints if e.family == socket.AF_INET6]
    v4 = [e.average_us() for e in endpoints if e.family == socket.AF_INET]
    v6_ok = [t for t in v6 if t is not None]
    v4_ok = [t for t in v4 if t is not None]
    if not v6_ok and not v4_ok:
        return f"CAD={cad_ms} ms: no successful connects"
    if not v6_ok:
        return f"CAD={cad_ms} ms: IPv4 would win (no successful IPv6)"
    if not v4_ok:
        return f"CAD={cad_ms} ms: IPv6 would win (no successful IPv4)"
    best_v6 = min(v6_ok)
    best_v4 = min(v4_ok)
    # IPv6 attempt starts at t=0; IPv4 at t=CAD. Winner is earliest completion.
    # CAD=0 is a simultaneous start: the faster handshake wins.
    v6_done = best_v6
    v4_done = cad_ms * 1000 + best_v4
    v4_label = (
        f"v4={format_ms(best_v4)} ms"
        if cad_ms == 0
        else f"v4+CAD={format_ms(v4_done)} ms"
    )
    if v6_done <= v4_done:
        margin_ms = (v4_done - v6_done) / 1000.0
        return (
            f"CAD={cad_ms} ms: IPv6 would typically win "
            f"(v6={format_ms(best_v6)} ms vs {v4_label}; "
            f"margin {margin_ms:.3f} ms)"
        )
    margin_ms = (v6_done - v4_done) / 1000.0
    return (
        f"CAD={cad_ms} ms: IPv4 would typically win "
        f"(v6={format_ms(best_v6)} ms vs {v4_label}; "
        f"IPv4 ahead by {margin_ms:.3f} ms)"
    )


def emit_machine_legend(dns_detail: bool) -> None:
    """Print -m field descriptions once (comment lines; safe for parsers)."""
    print("# Machine-readable fields (see also: python3 scripts/happy.py -h)")
    print("# RESOLVE.0;timestamp;status;hostname;port;dns_us")
    print("#   timestamp = Unix seconds when this run started (same on all lines)")
    print("#   dns_us    = AF_UNSPEC getaddrinfo duration in microseconds")
    if dns_detail:
        print("# RESOLVE.4;timestamp;status;hostname;port;dns_us  (AF_INET, --dns-detail)")
        print("# RESOLVE.6;timestamp;status;hostname;port;dns_us  (AF_INET6, --dns-detail)")
    print("# DNS.0;timestamp;status;hostname;address;canonname;reverse  (-a)")
    print("# HAPPY.0;timestamp;status;hostname;port;address;t1_us;t2_us;...")
    print("#   tN_us     = connect time in microseconds; negative = timeout")


def emit_machine_resolve(
    ts: int,
    host: str,
    port: int,
    dns_us: int | None,
    ok: bool,
    tag: str = "0",
) -> None:
    status = "OK" if ok else "FAIL"
    dns_field = dns_us if dns_us is not None else ""
    print(f"RESOLVE.{tag};{ts};{status};{host};{port};{dns_field}")


def emit_machine_family_resolves(
    ts: int, host: str, port: int, families: Sequence[FamilyResolve]
) -> None:
    for fr in families:
        emit_machine_resolve(ts, host, port, fr.dns_us, fr.ok, tag=fr.tag)


def emit_machine_dns(ts: int, ep: EndpointResult) -> None:
    print(
        f"DNS.0;{ts};OK;{ep.host};{ep.addr};{ep.canonname};{ep.reverse}"
    )


def emit_machine_happy(ts: int, ep: EndpointResult) -> None:
    # One line per endpoint with all sample times (us); negative = timeout.
    parts = [
        "HAPPY.0",
        str(ts),
        "OK" if any(t is not None for t in ep.times_us) else "FAIL",
        ep.host,
        str(ep.port),
        ep.addr,
    ]
    for t in ep.times_us:
        if t is None:
            parts.append("")
        else:
            parts.append(str(t))
    print(";".join(parts))


def format_family_dns_lines(families: Sequence[FamilyResolve]) -> list[str]:
    lines: list[str] = []
    for fr in families:
        label = "dns_v6" if fr.family == socket.AF_INET6 else "dns_v4"
        if fr.ok:
            lines.append(f"  {label} {format_ms(fr.dns_us)} ms")
        else:
            lines.append(
                f"  {label} {format_ms(fr.dns_us)} ms (FAIL: {fr.error})"
            )
    return lines


def emit_human_dns_block(
    host: str,
    port: int,
    dns_us: int | None,
    families: Sequence[FamilyResolve],
    endpoints: Sequence[EndpointResult],
) -> None:
    print(f"{host}:{port}")
    if dns_us is not None:
        print(f"  dns {format_ms(dns_us)} ms")
    for line in format_family_dns_lines(families):
        print(line)
    for ep in endpoints:
        bits = [ep.canonname or host, ">", ep.addr]
        if ep.reverse:
            bits.extend([">", ep.reverse])
        print("  " + " ".join(bits))
    print()


def emit_human_connect_block(
    host: str,
    port: int,
    dns_us: int | None,
    families: Sequence[FamilyResolve],
    endpoints: Sequence[EndpointResult],
    sort_results: bool,
    cad_ms_list: Iterable[int],
) -> None:
    print(f"{host}:{port}")
    if dns_us is not None:
        print(f"  dns {format_ms(dns_us)} ms")
    for line in format_family_dns_lines(families):
        print(line)

    ordered = list(endpoints)
    if sort_results:
        ordered.sort(
            key=lambda e: (e.average_us() is None, e.average_us() or 0)
        )

    for ep in ordered:
        samples: list[str] = []
        for t in ep.times_us:
            if t is None:
                samples.append("FAIL")
            elif t < 0:
                samples.append(f"TIMEOUT({format_ms(-t)})")
            else:
                samples.append(format_ms(t))
        print(f"  {ep.addr}  {' '.join(samples)}")

    for cad in cad_ms_list:
        print(f"  # {he_projection(endpoints, cad)}")
    print()


def run_target(
    host: str,
    port: int,
    args: argparse.Namespace,
    ts: int,
) -> int:
    """Probe one host:port. Return 0 on success, 1 on resolve/connect issues."""
    resolved = resolve_host(
        host,
        port,
        want_reverse=args.a,
        dns_detail=args.dns_detail,
    )
    endpoints = resolved.endpoints
    dns_us = resolved.dns_us
    families = resolved.family

    if resolved.error is not None:
        if args.m:
            emit_machine_resolve(ts, host, port, dns_us, ok=False)
            if args.dns_detail:
                emit_machine_family_resolves(ts, host, port, families)
        else:
            print(f"{host}:{port}")
            print(f"  dns {format_ms(dns_us)} ms (FAIL: {resolved.error})")
            for line in format_family_dns_lines(families):
                print(line)
            print()
        return 1

    if args.m:
        emit_machine_resolve(ts, host, port, dns_us, ok=True)
        if args.dns_detail:
            emit_machine_family_resolves(ts, host, port, families)
        if args.a:
            for ep in endpoints:
                emit_machine_dns(ts, ep)
    elif args.a:
        emit_human_dns_block(host, port, dns_us, families, endpoints)

    if not endpoints:
        if not args.m and not args.a:
            print(f"{host}:{port}")
            print(f"  dns {format_ms(dns_us)} ms")
            for line in format_family_dns_lines(families):
                print(line)
            print("  no addresses")
            print()
        return 1

    if args.c:
        measure_endpoints(endpoints, args.nqueries, args.timeout_ms, args.delay_ms)
        if args.m:
            for ep in endpoints:
                emit_machine_happy(ts, ep)
        else:
            # When -a already printed a DNS detail block, omit repeating dns lines.
            show_dns = None if args.a else dns_us
            show_families: Sequence[FamilyResolve] = () if args.a else families
            emit_human_connect_block(
                host,
                port,
                show_dns,
                show_families,
                endpoints,
                args.s,
                args.cad_ms,
            )

    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    hosts = load_hosts(args)
    # One run-start timestamp for all lines (matches vbajpai/happy).
    ts = int(time.time())
    if args.m:
        emit_machine_legend(args.dns_detail)
    rc = 0
    for host in hosts:
        for port in args.ports:
            if run_target(host, port, args, ts) != 0:
                rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
