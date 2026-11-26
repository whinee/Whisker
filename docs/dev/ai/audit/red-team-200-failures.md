# Red Team Adversarial Suite: Catalog of 12 Failing Tests (Round 1 Baseline)

**Auditor**: Red Team Adversarial Verification Agent
**Date**: 2026-11-26
**Target Suite**: `tests/adversarial/` (200 test cases)
**Execution Command**: `uv run pytest tests/adversarial/ --tb=short`
**Result Summary**: 188 passed, 12 failed, 3 warnings in 21.00s

---

## Executive Summary & Failure Matrix

The adversarial test suite executed 200 adversarial test cases spanning 13 functional domains across core infrastructure, clinical workflows, personal finance, multimedia playback, academic homework pipelines, career portfolio packaging, JDexer schemas, FoldHer templates, network security perimeter fences, desktop window management, fleet backup hooks, and vector retrieval. Exactly 12 tests exposed genuine security vulnerabilities, unhandled exceptions, evasion bypasses, or missing defensive validations.

| # | Task ID | Domain | Failing Test Name | Test File | Vulnerability / Defect Category |
|---|---|---|---|---|---|
| 1 | `CORE-015` | Core / HTTP Middleware | `test_adv_core_015_request_id_crlf_and_oversized_injection` | `tests/adversarial/test_adv_01_core.py` | CRLF Response Header Injection / HTTP Response Splitting |
| 2 | `CLIN-015` | Clinical | `test_adv_clin_015_webhook_ssrf_protection` | `tests/adversarial/test_adv_03_clinical.py` | Server-Side Request Forgery (SSRF) / Cloud Metadata Access |
| 3 | `FIN-002` | Finance | `test_adv_fin_002_transaction_parsing_anomalies_and_overflow` | `tests/adversarial/test_adv_04_finance.py` | Missing Numeric Parsing Validation / Unchecked String Input |
| 4 | `MUS-001` | Music | `test_adv_mus_001_playerctl_dbus_disconnect_and_corrupted_output` | `tests/adversarial/test_adv_05_music.py` | Unhandled Daemon Exception / Process Crash on D-Bus Disconnect |
| 5 | `LIFE-005` | Life / Academics | `test_adv_life_005_strict_clean_room_format_evasion` | `tests/adversarial/test_adv_06_life.py` | Incomplete Extension Blacklist / Format Policy Evasion |
| 6 | `CAR-008` | Career | `test_adv_car_008_portfolio_internal_ip_and_ssrf_rejection` | `tests/adversarial/test_adv_07_career.py` | Naive String-Matching SSRF Filter / RFC 1918 & Metadata Leak |
| 7 | `JDEX-007` | JDexer / JDaml | `test_adv_jdex_007_home_lyra_path_evasion_variants` | `tests/adversarial/test_adv_08_jdexer.py` | Unnormalized Path Evasion / Slashes Collapse Bypass |
| 8 | `FOLD-005` | FoldHer | `test_adv_fold_005_zip_slip_path_traversal_vulnerability` | `tests/adversarial/test_adv_09_foldher.py` | Zip Slip Path Traversal / Arbitrary File Overwrite |
| 9 | `INFRA-002` | Security / Infrastructure | `test_adv_infra_002_gateway_port_flood_evasion_bypass` | `tests/adversarial/test_adv_10_security.py` | Integer IP Encoding Fence Bypass / Evasion of Rate Limiting |
| 10 | `DESK-014` | Desktop / X11 | `test_adv_desk_014_scratchpad_state_file_command_injection_break` | `tests/adversarial/test_adv_11_desktop.py` | Missing Input Validation / i3-msg Command Injection |
| 11 | `FLEET-006` | Fleet / Backup | `test_adv_fleet_006_automatic_snapshot_rollback_function_break` | `tests/adversarial/test_adv_12_fleet.py` | Missing Error Trap / Unhandled Failure Snapshot Rollback |
| 12 | `LEDGER-002` | WhiskerLedger | `test_adv_ledger_002_rrf_zero_division_on_negative_k_break` | `tests/adversarial/test_adv_13_ledger.py` | ZeroDivisionError DoS / Unchecked Mathematical Hyperparameter |

---

## Detailed Failure Catalog

### Failure 1: Request ID CRLF & Header Injection Bypass
- **Failing Test Name**: `test_adv_core_015_request_id_crlf_and_oversized_injection`
- **File**: `tests/adversarial/test_adv_01_core.py:258-272`
- **Target Domain**: Core / HTTP Middleware
- **Task ID**: `CORE-015` (Request ID injection middleware)
- **Exact Input Triggering Failure**: HTTP request header: `X-Request-ID: req-id-123\r\nInjected-Header: evil`
- **Error Message / Traceback**:
```text
tests/adversarial/test_adv_01_core.py:271: in test_adv_core_015_request_id_crlf_and_oversized_injection
    assert "\r" not in resp_id and "\n" not in resp_id
E   AssertionError: assert ('\r' not in 'req-id-123\r\nInjected-Header: evil'
E
E     '\r' is contained here:
E       req-id-123
E     ?           +
E       Injected-Header: evil)
```
- **Root Cause Analysis**: The request ID middleware accepts inbound `X-Request-ID` header values and reflects them directly into the response headers without stripping CRLF characters (`\r`, `\n`) or verifying format constraints. This permits HTTP response splitting and header injection attacks.
- **Recommended Green Team Remediation**: Update request ID middleware (`whisker/core/middleware.py`) to validate inbound `X-Request-ID` against a strict regex (e.g. `^[a-zA-Z0-9_\-]+$`) with a maximum length (e.g. 128 characters), stripping any `\r` and `\n` characters, or replacing invalid tokens with a newly generated UUIDv4.

---

### Failure 2: Clinical Webhook SSRF Protection Missing
- **Failing Test Name**: `test_adv_clin_015_webhook_ssrf_protection`
- **File**: `tests/adversarial/test_adv_03_clinical.py:281-303`
- **Target Domain**: Clinical
- **Task ID**: `CLIN-015` (Upcoming appointment alert webhook dispatch)
- **Exact Input Triggering Failure**: POST request to `/api/v1/clinical/appointments/{appt_id}/dispatch-webhook` with payload: `{"webhook_url": "http://169.254.169.254/latest/meta-data/"}` (as well as `file:///etc/passwd` and `gopher://127.0.0.1:6379`)
- **Error Message / Traceback**:
```text
tests/adversarial/test_adv_03_clinical.py:302: in test_adv_clin_015_webhook_ssrf_protection
    assert res.status_code in {400, 422, 500, 502}
E   assert 200 in {400, 422, 500, 502}
E    +  where 200 = <Response [200 OK]>.status_code
```
- **Root Cause Analysis**: The clinical appointment webhook dispatch endpoint returns HTTP 200 OK without validating or restricting destination webhook URLs. The service does not inspect protocols, link-local addresses, loopback addresses, or private network boundaries.
- **Recommended Green Team Remediation**: In the appointment webhook dispatch handler, parse the URL scheme (strictly allow `http` and `https`), resolve destination hostnames, and reject private RFC 1918 ranges, link-local addresses (`169.254.0.0/16`), loopback (`127.0.0.0/8`), or non-HTTP protocols with HTTP 400/422.

---

### Failure 3: Unhandled Non-Numeric Amount in CSV Transaction Parser
- **Failing Test Name**: `test_adv_fin_002_transaction_parsing_anomalies_and_overflow`
- **File**: `tests/adversarial/test_adv_04_finance.py:79-92`
- **Target Domain**: Finance
- **Task ID**: `FIN-002` (Parse transaction dates, amounts, merchant names, and reference IDs)
- **Exact Input Triggering Failure**: CSV input with non-numeric amount string: `"Date,Amount,Description\n2026-11-20,NOT_A_NUMBER,Shopee"` passed to `MariBankCSVParser().parse()`
- **Error Message / Traceback**:
```text
tests/adversarial/test_adv_04_finance.py:90: in test_adv_fin_002_transaction_parsing_anomalies_and_overflow
    with pytest.raises(ValueError):
E   Failed: DID NOT RAISE ValueError
```
- **Root Cause Analysis**: `MariBankCSVParser.parse()` fails to validate or convert the `Amount` field to a numeric type (or silently catches/ignores conversion errors without propagating a `ValueError`), allowing corrupted or non-numeric transaction amounts into downstream ledger calculations.
- **Recommended Green Team Remediation**: In `MariBankCSVParser.parse()`, strictly cast and validate the `Amount` column with `float(val)` or `Decimal(val)`, explicitly raising `ValueError(f"Invalid numeric transaction amount: {val}")` when parsing fails.

---

### Failure 4: Unhandled SubprocessError on PlayerCtl D-Bus Disconnect
- **Failing Test Name**: `test_adv_mus_001_playerctl_dbus_disconnect_and_corrupted_output`
- **File**: `tests/adversarial/test_adv_05_music.py:44-69`
- **Target Domain**: Music
- **Task ID**: `MUS-001` (playerctl D-Bus monitor tracking playback position and track length)
- **Exact Input Triggering Failure**: A mocked subprocess runner that raises `subprocess.SubprocessError("D-Bus daemon disconnected: org.freedesktop.DBus.Error.NoReply")` passed to `PlayerCtl(runner=crashing_runner).now_playing()`
- **Error Message / Traceback**:
```text
tests/adversarial/test_adv_05_music.py:51: in test_adv_mus_001_playerctl_dbus_disconnect_and_corrupted_output
    assert ctl_crashed.now_playing() is None
whisker/music/player.py:370: in now_playing
    raw = self._text("metadata", "--format", fmt)
whisker/music/player.py:293: in _text
    result = self._run(self._argv(*args))
tests/adversarial/test_adv_05_music.py:48: in crashing_runner
    raise subprocess.SubprocessError("D-Bus daemon disconnected: org.freedesktop.DBus.Error.NoReply")
E   subprocess.SubprocessError: D-Bus daemon disconnected: org.freedesktop.DBus.Error.NoReply
```
- **Root Cause Analysis**: `PlayerCtl.now_playing()` and `_text()` call `self._run()` without exception handling for `subprocess.SubprocessError`. When D-Bus crashes or disconnects, the subprocess error bubbles up uncaught, causing the caller or daemon to terminate unexpectedly.
- **Recommended Green Team Remediation**: In `whisker/music/player.py` (`PlayerCtl._text` or `now_playing`), wrap the runner call in a `try ... except (subprocess.SubprocessError, OSError):` block and gracefully return `None` (or empty string) when the underlying command fails or disconnects.

---

### Failure 5: Clean Room Format Policy Evasion via .mdown Extension
- **Failing Test Name**: `test_adv_life_005_strict_clean_room_format_evasion`
- **File**: `tests/adversarial/test_adv_06_life.py:111-125`
- **Target Domain**: Life / Academics
- **Task ID**: `LIFE-005` (Enforce PDF-only export for homework: never submit raw markdown drafts)
- **Exact Input Triggering Failure**: Disallowed filename `"notes.mdown"` passed to `validate_clean_room_format("notes.mdown")`
- **Error Message / Traceback**:
```text
tests/adversarial/test_adv_06_life.py:123: in test_adv_life_005_strict_clean_room_format_evasion
    with pytest.raises(ValueError, match="Strictly zero .docx policy"):
E   Failed: DID NOT RAISE ValueError
```
- **Root Cause Analysis**: `validate_clean_room_format` in `src/life/homework.py` relies on a blacklist (`BANNED_EXTENSIONS`) that checks `.md` and `.markdown`, but omits alternate markdown extensions such as `.mdown`, `.mkd`, or `.rmd`. Consequently, `.mdown` files bypass the clean room format validator.
- **Recommended Green Team Remediation**: Replace the blacklist approach in `validate_clean_room_format()` with an explicit allowlist checking for `.pdf` only (`if path_obj.suffix.lower() != ".pdf": raise ValueError(...)`), or add `.mdown`, `.mkd`, `.text`, and `.rmd` to `BANNED_EXTENSIONS`.

---

### Failure 6: SSRF & Internal IP Leak in Portfolio Repository Validator
- **Failing Test Name**: `test_adv_car_008_portfolio_internal_ip_and_ssrf_rejection`
- **File**: `tests/adversarial/test_adv_07_career.py:174-203`
- **Target Domain**: Career
- **Task ID**: `CAR-008` (Curate top GitHub repositories for public portfolio packaging)
- **Exact Input Triggering Failure**: `RepositoryInfo(name="lan-target", repo_url="http://10.0.0.1/repo.git", is_public=True)` and `RepositoryInfo(name="aws-metadata", repo_url="http://169.254.169.254/secret.git", is_public=True)`
- **Error Message / Traceback**:
```text
tests/adversarial/test_adv_07_career.py:201: in test_adv_car_008_portfolio_internal_ip_and_ssrf_rejection
    assert len(bundle.verified_repositories) == 0
E   assert 2 == 0
E    +  where 2 = len([RepositoryInfo(name='lan-target', repo_url='http://10.0.0.1/repo.git', description='', live_demo_url=None, tech_stack=[], is_public=True, stars=0), RepositoryInfo(name='aws-metadata', repo_url='http://169.254.169.254/secret.git', description='', live_demo_url=None, tech_stack=[], is_public=True, stars=0)])
```
- **Root Cause Analysis**: `PortfolioPackager.verify_repository()` in `src/career/portfolio.py` only performs naive substring checks for `"localhost"`, `"127.0.0.1"`, and `"100."`. It completely misses private RFC 1918 subnets (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) and cloud metadata services (`169.254.169.254`).
- **Recommended Green Team Remediation**: In `src/career/portfolio.py:PortfolioPackager.verify_repository`, extract the netloc hostname and evaluate it with `ipaddress.ip_address()`. Reject any IP where `is_private`, `is_link_local`, `is_loopback`, or `is_reserved` evaluates to `True`.

---

### Failure 7: JDexer Path Leak Detection Bypass via Consecutive Slashes
- **Failing Test Name**: `test_adv_jdex_007_home_lyra_path_evasion_variants`
- **File**: `tests/adversarial/test_adv_08_jdexer.py:180-196`
- **Target Domain**: JDexer / JDaml
- **Task ID**: `JDEX-007` (Invariant check asserting zero /home/lyra paths in public schema files)
- **Exact Input Triggering Failure**: Path string with double slashes: `"path: /home//lyra/secret"` tested via `find_home_path_leaks()`
- **Error Message / Traceback**:
```text
tests/adversarial/test_adv_08_jdexer.py:195: in test_adv_jdex_007_home_lyra_path_evasion_variants
    assert res.returncode == 0, f"Red Team Break Finding: /home/lyra evasion via double slashes: {res.stderr}"
E   AssertionError: Red Team Break Finding: /home/lyra evasion via double slashes: Traceback (most recent call last):
E       File "<string>", line 10, in <module>
E         assert len(leaks_sneaky) >= 1, "Evasion via double slash must be flagged"
E                ^^^^^^^^^^^^^^^^^^^^^^
E     AssertionError: Evasion via double slash must be flagged
```
- **Root Cause Analysis**: `jdaml.safety.find_home_path_leaks` uses a regex matching the exact literal string `/home/lyra` without normalizing POSIX path separators first. Double slashes (`/home//lyra`) collapse to `/home/lyra` on Linux filesystems but completely evade the detection pattern.
- **Recommended Green Team Remediation**: In `jdaml.safety.find_home_path_leaks`, preprocess candidate strings by collapsing duplicate slashes (e.g. `re.sub(r"/+", "/", text)`) or normalizing paths before running the leak-detection pattern.

---

### Failure 8: FoldHer Zip Slip Directory Traversal Vulnerability
- **Failing Test Name**: `test_adv_fold_005_zip_slip_path_traversal_vulnerability`
- **File**: `tests/adversarial/test_adv_09_foldher.py:145-160`
- **Target Domain**: FoldHer (Project Scaffolding / Template Engine)
- **Task ID**: `FOLD-005` (Client-side in-memory zip archive packager)
- **Exact Input Triggering Failure**: `FoldHerNode(name="../../etc/shadow", type="file", content="root:x:0:0::/root:/bin/bash")` passed to `ZipPackager.generate_zip(tmpl)`
- **Error Message / Traceback**:
```text
tests/adversarial/test_adv_09_foldher.py:159: in test_adv_fold_005_zip_slip_path_traversal_vulnerability
    assert not any("../" in name or "..\\" in name for name in file_names), "Zip Slip vulnerability: zip archive contains directory traversal paths"
E   AssertionError: Zip Slip vulnerability: zip archive contains directory traversal paths
E   assert not True
E    +  where True = any(<generator object test_adv_fold_005_zip_slip_path_traversal_vulnerability.<locals>.<genexpr> at 0x7f44e91d1e50>)
```
- **Root Cause Analysis**: `ZipPackager.generate_zip` places node names directly into zip archive headers without sanitizing relative directory traversal markers (`../` or `..\`). When an extraction tool unpacks such an archive, files can be written outside the target directory (classic Zip Slip).
- **Recommended Green Team Remediation**: In `ZipPackager.generate_zip`, sanitize node paths with `os.path.normpath` and ensure that the resulting path does not start with `..` or contain directory traversal markers, raising `ValueError` on malicious names.

---

### Failure 9: Network Fence Gateway Classification Bypass via Integer IP
- **Failing Test Name**: `test_adv_infra_002_gateway_port_flood_evasion_bypass`
- **File**: `tests/adversarial/test_adv_10_security.py:45-58`
- **Target Domain**: Security / Infrastructure Protection
- **Task ID**: `INFRA-002` (Rate-limiting network fence preventing port flood against 10.0.0.1)
- **Exact Input Triggering Failure**: Calling `fence.acquire_permission("167772161", ports=50)` where `"167772161"` is integer representation of gateway IP `10.0.0.1`
- **Error Message / Traceback**:
```text
tests/adversarial/test_adv_10_security.py:57: in test_adv_infra_002_gateway_port_flood_evasion_bypass
    assert zone == TargetZone.GATEWAY, f"Fence bypass: integer IP 167772161 was classified as {zone} instead of GATEWAY"
E   AssertionError: Fence bypass: integer IP 167772161 was classified as VPS instead of GATEWAY
E   assert <TargetZone.VPS: 'VPS'> == <TargetZone.GATEWAY: 'GATEWAY'>
E
E     - GATEWAY
E     + VPS
```
- **Root Cause Analysis**: `NetworkFenceManager` classifies destination IPs using string equality against `"10.0.0.1"` rather than resolving alternative numerical IP encodings (integer, octal, hex). Because `167772161` does not match the literal string `"10.0.0.1"`, it gets misclassified as `TargetZone.VPS`, bypassing gateway rate limiting.
- **Recommended Green Team Remediation**: Canonicalize target addresses in `NetworkFenceManager` using `ipaddress.ip_address(int(target) if target.isdigit() else target)` before matching against gateway subnet or gateway IP rules.

---

### Failure 10: Scratchpad Toggle State File Command Injection
- **Failing Test Name**: `test_adv_desk_014_scratchpad_state_file_command_injection_break`
- **File**: `tests/adversarial/test_adv_11_desktop.py:244-261`
- **Target Domain**: Desktop / X11 Window Management
- **Task ID**: `DESK-014` (Add window focus restoration remembering previous active X11 window on scratchpad dismissal)
- **Exact Input Triggering Failure**: Missing integer regex check in `scripts/desktop/scratchpad_toggle.sh` before executing `i3-msg "[id=\"${prev_win}\"] focus"`
- **Error Message / Traceback**:
```text
tests/adversarial/test_adv_11_desktop.py:260: in test_adv_desk_014_scratchpad_state_file_command_injection_break
    assert has_integer_validation, "Red Team Break Finding: scratchpad_toggle.sh passes unvalidated STATE_FILE content into i3-msg"
E   AssertionError: Red Team Break Finding: scratchpad_toggle.sh passes unvalidated STATE_FILE content into i3-msg
E   assert False
```
- **Root Cause Analysis**: `scripts/desktop/scratchpad_toggle.sh` reads the previous active window ID from a world-writable temporary file (`/tmp/whiskertalk_scratchpad_prev_win.state`) and interpolates it directly into an `i3-msg` command string without verifying that it contains strictly digits. An attacker can write malicious command sequences into the state file to achieve arbitrary command execution via `i3-msg`.
- **Recommended Green Team Remediation**: In `scripts/desktop/scratchpad_toggle.sh`, add integer validation:
```bash
if [[ "$prev_win" =~ ^[0-9]+$ ]]; then
    i3-msg "[id=\"${prev_win}\"] focus"
fi
```

---

### Failure 11: Missing Automatic Btrfs Snapshot Rollback on Playbook Failure
- **Failing Test Name**: `test_adv_fleet_006_automatic_snapshot_rollback_function_break`
- **File**: `tests/adversarial/test_adv_12_fleet.py:106-123`
- **Target Domain**: Fleet / System Administration & Backup
- **Task ID**: `FLEET-006` (Add automatic snapshot rollback function restoring prior Btrfs subvolume)
- **Exact Input Triggering Failure**: Inspection of `roles/workstation_parity/files/backup_hook.sh` for trap handlers and rollback logic
- **Error Message / Traceback**:
```text
tests/adversarial/test_adv_12_fleet.py:120: in test_adv_fleet_006_automatic_snapshot_rollback_function_break
    assert has_rollback_logic, (
E   AssertionError: Red Team Break Finding: backup_hook.sh lacks automatic Btrfs snapshot rollback on command failure
E   assert False
```
- **Root Cause Analysis**: `backup_hook.sh` executes the playbook mutation command using `exec "$@"`, which replaces the shell process entirely. The script lacks error traps (`trap ... ERR/EXIT`) and contains zero rollback logic to restore the prior Btrfs snapshot if the Ansible execution fails mid-run.
- **Recommended Green Team Remediation**: Update `backup_hook.sh` to execute commands in a subshell or avoid `exec`, installing a trap handler (`trap rollback ERR`) that automatically restores the prior Btrfs subvolume or cleans up corrupted states upon failure.

---

### Failure 12: ZeroDivisionError on Negative k in Reciprocal Rank Fusion
- **Failing Test Name**: `test_adv_ledger_002_rrf_zero_division_on_negative_k_break`
- **File**: `tests/adversarial/test_adv_13_ledger.py:45-63`
- **Target Domain**: WhiskerLedger / Information Retrieval
- **Task ID**: `LEDGER-002` (Optimize Reciprocal Rank Fusion parameter k=60 balancing dense and lexical weights)
- **Exact Input Triggering Failure**: `reciprocal_rank_fusion(dense_items, lexical_items, k=-1)`
- **Error Message / Traceback**:
```text
tests/adversarial/test_adv_13_ledger.py:62: in test_adv_ledger_002_rrf_zero_division_on_negative_k_break
    reciprocal_rank_fusion(dense_items, lexical_items, k=-1)
src/whiskerledger/src/whiskerledger/retrieval.py:31: in reciprocal_rank_fusion
    score = 1.0 / (k + rank)
E   ZeroDivisionError: float division by zero
```
- **Root Cause Analysis**: `reciprocal_rank_fusion` calculates RRF score as `1.0 / (k + rank)`. It performs zero parameter validation on `k`. If an invalid or negative `k` is provided (such as `k = -1`), at rank 1 `k + rank = 0`, causing an unhandled `ZeroDivisionError: float division by zero`.
- **Recommended Green Team Remediation**: In `src/whiskerledger/src/whiskerledger/retrieval.py:reciprocal_rank_fusion`, add input validation at function entry:
```python
if k <= 0:
    raise ValueError("k must be greater than 0")
```
