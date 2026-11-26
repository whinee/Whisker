"""Network fence management, port flood protection, VPS abuse guards, and idle session key expiration."""

from __future__ import annotations

import ipaddress
import re
import socket
import threading
import time
from collections import OrderedDict
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

LAN_SUBNET = ipaddress.IPv4Network("10.0.0.0/24")
NETBIRD_SUBNET = ipaddress.IPv4Network("100.86.0.0/16")
DEFAULT_GATEWAY_IP = "10.0.0.1"
DEFAULT_SESSION_IDLE_TIMEOUT_SECONDS = 3600.0


class SecurityFenceError(RuntimeError):
    """Base exception for network fence violations."""


class RemoteScanBlockedError(SecurityFenceError):
    """Raised when automated penetration scan is blocked against unauthorized remote IPs (VPS abuse protection)."""


class PortFloodDetectedError(SecurityFenceError):
    """Raised when port flood threshold is exceeded against local gateway (10.0.0.1)."""


class SessionKeyExpiredError(SecurityFenceError):
    """Raised when cached session key has expired due to idle timeout."""


class TargetZone(StrEnum):
    """Classified network target zone."""

    LAN = "LAN"
    NETBIRD = "NETBIRD"
    VPS = "VPS"
    GATEWAY = "GATEWAY"
    OTHER = "OTHER"


@dataclass
class NetworkFenceConfig:
    """Configuration for network fences, rate limiting, and abuse guards."""

    lan_rate_limit_per_second: float = 10.0
    netbird_rate_limit_per_second: float = 10.0
    gateway_rate_limit_per_second: float = 2.0
    gateway_ip: str = DEFAULT_GATEWAY_IP
    gateway_max_ports_per_scan: int = 10
    vps_max_concurrency: int = 2
    vps_request_delay_seconds: float = 0.2
    vps_hosts: tuple[str, ...] = ("015", "45.114.119.98", "lyra-on.top")
    block_remote_scans: bool = False
    allowed_remote_ips: tuple[str, ...] = ("45.114.119.98",)


class NetworkFenceManager:
    """
    Enforces network fences across scanning targets.

    Applies rate-limiting on LAN (10.0.0.0/24) and NetBird (100.86.0.0/16),
    enforces strict gateway rate-limiting and port flood protection on 10.0.0.1,
    and enforces VPS abuse guards (concurrency limits, pacing delays, and remote IP blocking).
    """

    def __init__(self, config: NetworkFenceConfig | None = None) -> None:
        self.config = config or NetworkFenceConfig()
        self._vps_semaphore = threading.Semaphore(self.config.vps_max_concurrency)
        self._lock = threading.Lock()
        self._last_request_times: dict[TargetZone, float] = {}
        self.throttled_calls: dict[TargetZone, int] = {
            TargetZone.LAN: 0,
            TargetZone.NETBIRD: 0,
            TargetZone.VPS: 0,
            TargetZone.GATEWAY: 0,
            TargetZone.OTHER: 0,
        }
        self.total_throttle_delay_seconds: float = 0.0

    def classify_target(self, target: str) -> TargetZone:
        """Classify a scan target into a network zone."""
        cleaned = re.sub(r"^https?://", "", target).split("/")[0].split(":")[0]

        canonical_ip: str | None = None
        try:
            raw = socket.inet_aton(cleaned)
            canonical_ip = str(ipaddress.IPv4Address(raw))
        except (OSError, ValueError):
            pass

        if cleaned == self.config.gateway_ip or canonical_ip == self.config.gateway_ip:
            return TargetZone.GATEWAY

        for vps_id in self.config.vps_hosts:
            if vps_id in cleaned or cleaned == vps_id:
                return TargetZone.VPS

        try:
            addr = ipaddress.IPv4Address(canonical_ip or cleaned)
            if str(addr) == self.config.gateway_ip:
                return TargetZone.GATEWAY
            if addr in LAN_SUBNET:
                return TargetZone.LAN
            if addr in NETBIRD_SUBNET:
                return TargetZone.NETBIRD
            if addr.is_loopback:
                return TargetZone.LAN
            rfc1918 = (
                ipaddress.IPv4Network("10.0.0.0/8"),
                ipaddress.IPv4Network("172.16.0.0/12"),
                ipaddress.IPv4Network("192.168.0.0/16"),
            )
            if any(addr in net for net in rfc1918):
                return TargetZone.LAN
            return TargetZone.VPS
        except ValueError:
            pass

        return TargetZone.VPS

    def acquire_permission(
        self,
        target: str,
        ports: Sequence[int] | int | None = None,
        tokens: int = 1,
    ) -> tuple[TargetZone, float]:
        """
        Enforce rate limits, port flood checks, and concurrency guards prior to scanning target.

        Returns:
        `tuple[TargetZone, float]`: Classified zone and delay applied.

        Raises:
        `RemoteScanBlockedError`: If automated scan against remote IP is blocked under VPS abuse protection.
        `PortFloodDetectedError`: If port count exceeds flood threshold against local gateway.
        `TypeError`: If tokens is not an integer.
        `ValueError`: If tokens is <= 0 (prevents negative burst token evasion).
        """
        if not isinstance(tokens, int) or isinstance(tokens, bool):
            raise TypeError(f"Tokens must be an integer, got {type(tokens).__name__}")
        if tokens <= 0:
            raise ValueError(f"Tokens must be greater than 0, got {tokens}")
        zone = self.classify_target(target)
        cleaned = re.sub(r"^https?://", "", target).split("/")[0].split(":")[0]
        delay_applied = 0.0

        if zone == TargetZone.GATEWAY:
            if ports is not None:
                port_count = len(ports) if isinstance(ports, Sequence) else int(ports)
                if port_count > self.config.gateway_max_ports_per_scan:
                    raise PortFloodDetectedError(
                        f"Port flood detected against local gateway {self.config.gateway_ip} ({port_count} ports > threshold {self.config.gateway_max_ports_per_scan}). Scan blocked to protect gateway integrity."
                    )

            rate_limit = self.config.gateway_rate_limit_per_second
            min_interval = 1.0 / max(rate_limit, 0.001)

            with self._lock:
                now = time.monotonic()
                last = self._last_request_times.get(zone, 0.0)
                elapsed = now - last
                if elapsed < min_interval:
                    sleep_time = min_interval - elapsed
                    time.sleep(sleep_time)
                    delay_applied += sleep_time
                self._last_request_times[zone] = time.monotonic()
                self.throttled_calls[zone] += 1
                self.total_throttle_delay_seconds += delay_applied

            return zone, delay_applied

        if zone == TargetZone.VPS:
            if self.config.block_remote_scans:
                is_authorized = (
                    cleaned in self.config.vps_hosts
                    or cleaned in self.config.allowed_remote_ips
                )
                if not is_authorized:
                    raise RemoteScanBlockedError(
                        f"VPS abuse protection: automated penetration scans against remote IP '{cleaned}' are strictly blocked to prevent provider abuse flags."
                    )

            self._vps_semaphore.acquire()
            try:
                with self._lock:
                    now = time.monotonic()
                    last = self._last_request_times.get(zone, 0.0)
                    elapsed = now - last
                    required = self.config.vps_request_delay_seconds
                    if elapsed < required:
                        sleep_time = required - elapsed
                        time.sleep(sleep_time)
                        delay_applied += sleep_time
                    self._last_request_times[zone] = time.monotonic()
                    self.throttled_calls[zone] += 1
                    self.total_throttle_delay_seconds += delay_applied
            finally:
                self._vps_semaphore.release()
            return zone, delay_applied

        if zone in (TargetZone.LAN, TargetZone.NETBIRD):
            rate_limit = (
                self.config.lan_rate_limit_per_second
                if zone == TargetZone.LAN
                else self.config.netbird_rate_limit_per_second
            )
            min_interval = 1.0 / max(rate_limit, 0.001)

            with self._lock:
                now = time.monotonic()
                last = self._last_request_times.get(zone, 0.0)
                elapsed = now - last
                if elapsed < min_interval:
                    sleep_time = min_interval - elapsed
                    time.sleep(sleep_time)
                    delay_applied += sleep_time
                self._last_request_times[zone] = time.monotonic()
                self.throttled_calls[zone] += 1
                self.total_throttle_delay_seconds += delay_applied

            return zone, delay_applied

        with self._lock:
            self.throttled_calls[zone] += 1
        return zone, 0.0


class SessionKeyManager:
    """
    Manages cached session keys with automatic token expiration after 1 hour idle
    and an LRU capacity bound to prevent memory exhaustion.

    Wipes cached session keys when idle duration exceeds idle_timeout_seconds (default 3600.0s).
    Evicts least recently used keys when capacity reaches max_capacity (default 1000).
    Any valid read or write refreshes the idle activity timer.
    """

    DEFAULT_MAX_CAPACITY: int = 1000

    def __init__(
        self,
        idle_timeout_seconds: float = DEFAULT_SESSION_IDLE_TIMEOUT_SECONDS,
        max_capacity: int = DEFAULT_MAX_CAPACITY,
    ) -> None:
        self.idle_timeout_seconds = idle_timeout_seconds
        self.max_capacity = max_capacity
        self._keys: OrderedDict[str, str] = OrderedDict()
        self._last_active_time: float = time.monotonic()
        self._lock = threading.Lock()

    def store_key(self, key_id: str, key_value: str) -> None:
        """Store or update a session key in memory and refresh the activity timer, evicting LRU if full."""
        with self._lock:
            self._check_idle_locked()
            if key_id in self._keys:
                self._keys.move_to_end(key_id)
            elif len(self._keys) >= self.max_capacity:
                self._keys.popitem(last=False)
            self._keys[key_id] = key_value
            self._last_active_time = time.monotonic()

    def get_key(self, key_id: str) -> str | None:
        """
        Retrieve a cached session key and update its LRU status.

        Returns:
        `str | None`: Key value if active and not expired, else None.
        """
        with self._lock:
            if self._check_idle_locked():
                return None
            val = self._keys.get(key_id)
            if val is not None:
                self._keys.move_to_end(key_id)
                self._last_active_time = time.monotonic()
            return val

    def is_expired(self) -> bool:
        """Check whether session has exceeded idle timeout without wiping."""
        with self._lock:
            elapsed = time.monotonic() - self._last_active_time
            return elapsed >= self.idle_timeout_seconds

    def check_and_wipe_idle(self) -> bool:
        """
        Check idle elapsed time and wipe cached keys if 1 hour (or configured timeout) idle reached.

        Returns:
        `bool`: True if keys were wiped due to idle expiration, False otherwise.
        """
        with self._lock:
            return self._check_idle_locked()

    def _check_idle_locked(self) -> bool:
        """Internal helper running under lock to wipe expired keys."""
        elapsed = time.monotonic() - self._last_active_time
        if elapsed >= self.idle_timeout_seconds and self._keys:
            self._keys.clear()
            return True
        return False

    def clear(self) -> None:
        """Explicitly wipe all cached session keys."""
        with self._lock:
            self._keys.clear()
            self._last_active_time = time.monotonic()

    @property
    def active_key_count(self) -> int:
        """Number of currently cached session keys."""
        with self._lock:
            self._check_idle_locked()
            return len(self._keys)
