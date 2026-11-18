# Green Team R2 Remediation: Domain 6 (WhiskerFleet and Verma)

**Worker**: GT-06
**Input**: `docs/dev/ai/audit/red-team-r2-whiskerfleet-verma.md`
**Repos**: WhiskerFleet (`41.44 WhiskerFleet`) and Verma (`41.45 Verma`), both on `main`. No worktrees or branches created. Nothing pushed. Live hosts (015, 030, 036) and rbw unlock were not touched.

## Summary

| ID | Severity | Reproduced | Status |
|----|----------|-----------|--------|
| F1 | HIGH | Yes | Closed |
| F2 | HIGH | Yes | Closed |
| F3 | MEDIUM | Yes (encoded leak and short-token collision) | Encoded-leak part closed. Short-token part open. |
| F4 | LOW | Yes | Open |
| H1 | HELD | Re-run, all 4 playbooks rc 0 | Confirmed |
| H2 to H7 | HELD | Not re-run by this worker | Accepted from report, not verified here |

## F1 (HIGH): speaker EQ profile bypassed

**Before reproduction**
```
$ grep -n '"bypass"' chezmoi/dot_local/share/easyeffects/output/*.json
default.json:11: "bypass": false,
default.json:19: "bypass": false,
headphones.json:8: "bypass": false,
speakers.json:8: "bypass": true,
```
Gain check: `speakers.json` has 8 distinct non-zero band gains (min -15.45 dB), so the bypass disables a real correction curve. `headphones.json` has the same structure with `bypass: false`.

**Fix**: `chezmoi/dot_local/share/easyeffects/output/speakers.json` line 8 `"bypass": true` changed to `"bypass": false`. Only that line changed.

**After verification**
```
$ python3 -I -c '... json.load ... ["bypass"]'
bypass False
json_rc=0
```

**Commit**: WhiskerFleet `d604991` (`fix(fleet): enable speaker EQ preset bypass flag`).

## F2 (HIGH): locked vault reported as secret not found

**Before reproduction** (stub `rbw` that prints `error: vault is locked`, exit 1)
```
$ uv run python -I -c '... main(["get","DB_PASSWORD"]) ...'
Error: rbw could not return 'DB_PASSWORD': error: vault is locked
get_exit=2
$ uv run python -I -c '... main(["run","--only","DB_PASSWORD","--","true"]) ...'
Error: rbw could not return 'DB_PASSWORD': error: vault is locked
run_exit=2
```
`VaultLockedError` had no raise site anywhere in `src/`.

**Fix**
- `src/vault.py`: `RbwVault.get` raises `VaultLockedError` when stderr contains `vault is locked`. Other failures still raise `SecretNotFoundError`.
- `src/cli.py`: catches `VaultLockedError`, writes `Error: ... Run 'rbw unlock' first.`, returns exit 5.
- `tests/conftest.py`: fake rbw gets a `FAKE_RBW_LOCKED` switch.
- `tests/test_vault.py`: new `test_get_locked_vault_raises_vault_locked`.

**After verification**
```
$ ... main(["get","DB_PASSWORD"])
Error: Vault is locked: error: vault is locked. Run 'rbw unlock' first.
get_exit=5
$ ... main(["run","--only","DB_PASSWORD","--","true"])
Error: Vault is locked: error: vault is locked. Run 'rbw unlock' first.
run_exit=5
```

**Commit**: Verma `042ff76` (`fix(verma): raise VaultLockedError for locked rbw vault`).

## F3 (MEDIUM): redaction misses encoded secrets, and short secrets over-scrub

### Encoded-leak part (closed)

**Before reproduction**
```
$ uv run python -I -c '... SecretRedactor(["hunter2"]).scrub("Basic " + b64("user:hunter2")) ...'
b64 leak: True Basic dXNlcjpodW50ZXIy
```
Base64 of `hunter2` (a bare value, not a substring of a larger blob) also passed through unscrubbed.

**Fix**: `src/redact.py`. For secrets of length 6 or more, `SecretRedactor` also indexes their base64, URL-safe base64, URL-encoded and hex forms, each mapped to the same token. `unredact()` still uses only the plain-value tokens, so an encoded form is never restored as a secret. Regression tests in new `tests/test_redact.py`.

**After verification**
```
b64 scrub: Basic VERMASECRET001
url scrub: q=VERMASECRET001
hex scrub: VERMASECRET001
unredact: hunter2
```
`pytest` 42 passed.

**Known gap**: the report's own example, `Basic dXNlcjpodW50ZXIy` (base64 of `user:hunter2`), still leaks. The secret sits inside a longer base64 blob, and base64 alignment shifts with the prefix, so a fixed set of precomputed encodings cannot catch every offset. Covering it needs either a scan for `hunter2` after decoding base64 runs, or a documented rule that users must not rely on the redactor for encoded output. This is a design decision, so I left it open.

**Commit**: Verma `5d46b88` (`fix(verma): scrub base64, URL-encoded and hex forms of secrets`).

### Short-token part (open)

The report's `"1"` example still over-scrubs: `port 8080 id 1` becomes `port 8080 id VERMASECRET001`. Blocking secrets under a minimum length would change how existing `verma run --only` callers behave, and the right minimum is a policy choice. I did not add a length rule or a warning. Open item: pick a minimum length or a warning policy.

## F4 (LOW): vesktop binary not provisioned

**Before reproduction**
```
$ grep -rniE 'vesktop' ansible/
(no matches, grep exit 1)
```
`chezmoi/dot_local/share/applications/vesktop.desktop` exists and runs `/usr/bin/vesktop`, but no Ansible task installs it.

**Status: open.** The fix needs a package source decision: a COPR repo (`vencord/vesktop` as the report suggests) or a Flathub or manual install. Adding an unpinned third-party COPR changes package trust for the workstations, and I cannot verify an install without running `workstation_parity` against a live host, which is quarantined. Option to pick: add a COPR repo task and the `vesktop` package to `ansible/roles/desktop_i3/tasks/main.yaml`, then syntax-check it locally.

## Held items

- **H1** (playbook syntax): re-run in this session. Exit codes below.
- **H2 to H7**: not re-run by this worker. I did not verify them here, so the Red Team's HELD status stands on their evidence alone. Verma's `--only` allowlist tests (`test_run_requires_only`, `test_run_only_must_name_a_key`) are part of the 42-test run, which passed.

## Gate results

**WhiskerFleet** (`41.44 WhiskerFleet`)
```
ansible-playbook --syntax-check, ANSIBLE_CONFIG=ansible/ansible.cfg, -i ansible/inventory/hosts.yaml
firewall_deadman.yaml rc=0
preflight_backup.yaml rc=0
site.yaml rc=0
workstation_parity.yaml rc=0
gitleaks dir . --no-banner: no leaks found, rc=0
```
No Python test suite or ruff gate applied to this repo in this session. I did not check whether it has one.

**Verma** (`41.45 Verma`)
```
uv run pytest -q: 42 passed in 1.51s, rc=0
uv run ruff check .: All checks passed!, rc=0
gitleaks dir . --no-banner: no leaks found, rc=0
```

## Commits

- WhiskerFleet `d604991` on `main`: `fix(fleet): enable speaker EQ preset bypass flag`
- Verma `042ff76` on `main`: `fix(verma): raise VaultLockedError for locked rbw vault`
- Verma `5d46b88` on `main`: `fix(verma): scrub base64, URL-encoded and hex forms of secrets`

## Open items

1. F3 base64-in-blob leak. Needs a design decision (decode-and-scan or documented limit).
2. F3 short-token collision (`"1"`). Needs a minimum length or warning policy.
3. F4 vesktop package. Needs a package source decision and a local-only syntax check.
4. H2 to H7 not re-verified in this session.
