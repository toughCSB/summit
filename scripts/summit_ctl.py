#!/usr/bin/env python3
"""Deterministic controller for the 3-seat Flagship Summit skill (`/summit`).

Hardened via 3-flagship self-audit consensus (Gemini 4 Carbon High +
Claude Opus 5.6 Max + Codex GPT-6.3-Astra Max):
1. Visible 3-column Herdr Summit Boardroom tab (`focus: false`, restores focus
   only if Summit tab stole it) running interactive TUIs in read-only/plan mode.
2. Strict native JSONL turn boundary parsing (`tool_result` immune, dual AGY
   transcript search, `tagged` + turn-completion gating, idempotent re-collection).
3. Double-blind brand scrubbing with path-safe ASCII boundaries (handles Korean
   particles & tier parens), private `blind_salt` permutation, and per-reviewer
   cyclic presentation order (`ABC / BCA / CAB`) to neutralize position bias.
4. Mechanical consensus tallying (`VERDICT`, `BLOCKING_ISSUES`, `PRIMARY_BASE`,
   `UNIFIED_PLAN`, and self-excluded peer pairwise + score comparison).
5. Per-seat exception/timeout isolation (`time.monotonic()`), verified `close`,
   and UTF-8 stdin/stdout cross-platform safety (macOS + Windows).
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import uuid
from typing import Any

try:
    import tomllib  # Python 3.11+
except ImportError:  # pragma: no cover
    tomllib = None  # type: ignore[assignment]

SEAT_ORDER = ("carbon", "opus", "astra")

SEAT_LABELS = {
    "carbon": "Gemini 4 Carbon (High)",
    "opus": "Claude Opus 5.6 (Max)",
    "astra": "Codex GPT-6.3-Astra (Max)",
}

BLIND_LABELS = ("안 A", "안 B", "안 C")

# Cyclic presentation order per reviewer seat (keeps label IDs fixed while cancelling primacy/recency bias)
SEAT_PRESENTATION_ROTATION = {
    "carbon": (0, 1, 2),  # 안 A, 안 B, 안 C
    "opus": (1, 2, 0),    # 안 B, 안 C, 안 A
    "astra": (2, 0, 1),   # 안 C, 안 A, 안 B
}

ROUND_MARKER_RE = re.compile(
    r"\[SUMMIT_CASE_ID:\s*([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\s*\|\s*ROUND:\s*(\d+)\]"
)

# Path- & identifier-safe ASCII boundaries: never corrupt `codex-launcher.cjs`, `claude-md`, `.gemini/config`, etc.,
# while matching Korean particles directly attached (`Carbon이`, `Opus는`, `Astra를`, `Carbon(High)에서`).
_LB = r"(?<![A-Za-z0-9_./\\-])"
_RB = r"(?![A-Za-z0-9_./\\-])"
_TIER_SUFFIX = r"(?:\s*\(\s*(?:High|XHigh|Max|Ultra|Medium|Low)\s*\))?"

BRAND_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (ROUND_MARKER_RE, ""),
    (
        re.compile(
            _LB
            + r"(?:Gemini\s*4\s*(?:Carbon|Neon|Hydrogen)|Gemini\s+(?:Carbon|Neon|Hydrogen)|Google\s+Antigravity|Antigravity\s+CLI)"
            + _TIER_SUFFIX
            + _RB,
            re.I,
        ),
        "[블라인드 모델]",
    ),
    (
        re.compile(
            _LB
            + r"(?:Claude\s+Code|Claude\s+Opus(?:\s*5(?:\.\d+)?)?|Claude\s+Sonnet(?:\s*5(?:\.\d+)?)?|Opus\s*5(?:\.\d+)?|claude-opus-5-\d+(?:\[1m\])?|opus\[1m\]|Anthropic\s+Claude)"
            + _TIER_SUFFIX
            + _RB,
            re.I,
        ),
        "[블라인드 모델]",
    ),
    (
        re.compile(
            _LB
            + r"(?:Codex\s+GPT-6(?:\.\d+)?-Astra|GPT-6(?:\.\d+)?-(?:Astra|Sol)|Astra\s*6\.3|OpenAI\s+Codex|Codex\s+CLI)"
            + _TIER_SUFFIX
            + _RB,
            re.I,
        ),
        "[블라인드 모델]",
    ),
    (
        re.compile(
            _LB + r"(?:Carbon|Neon|Opus|Astra|Claude|Codex|Gemini|Antigravity|AGY)" + _TIER_SUFFIX + _RB,
            re.I,
        ),
        "[블라인드 모델]",
    ),
]


def build_seat_argv(seat: str, opus_session_id: str) -> list[str]:
    if seat == "carbon":
        return ["agy", "--model", "gemini-4-carbon-high", "--effort", "high", "--mode", "plan"]
    if seat == "opus":
        return [
            "claude",
            "--session-id",
            opus_session_id,
            "--model",
            "claude-opus-5-6[1m]",
            "--effort",
            "max",
            "--permission-mode",
            "plan",
            "--strict-mcp-config",
        ]
    if seat == "astra":
        return [
            "codex",
            "--no-daemon",
            "--disable",
            "hooks",
            "-m",
            "gpt-6.3-astra",
            "-c",
            'model_reasoning_effort="max"',
            "-s",
            "read-only",
            "-a",
            "never",
            "-c",
            "check_for_update_on_startup=false",
        ]
    raise ValueError(f"Unknown seat: {seat}")


def run_cmd(
    argv: list[str], *, timeout: float = 15.0, input_text: str | None = None, cwd: str | None = None
) -> subprocess.CompletedProcess[str]:
    """Crash-safe subprocess wrapper: catches TimeoutExpired (124) and OSError (127)."""
    exe = shutil.which(argv[0]) or argv[0]
    real_argv: list[str] | str
    if os.name == "nt" and exe.lower().endswith((".cmd", ".bat")):
        # Single cmdline assembly avoids double-quoting on Windows cmd.exe
        real_argv = f'cmd.exe /d /s /c "{subprocess.list2cmdline([exe, *argv[1:]])}"'
    else:
        real_argv = [exe, *argv[1:]]
    try:
        return subprocess.run(
            real_argv,
            cwd=cwd,
            input=input_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=max(1.0, float(timeout)),
        )
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = exc.stderr.decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        return subprocess.CompletedProcess(argv, 124, out, f"{err}\nTimeoutExpired after {timeout:.1f}s".strip())
    except OSError as exc:
        return subprocess.CompletedProcess(argv, 127, "", f"OSError: {exc}")


def check_hc_status() -> tuple[bool, str]:
    if not shutil.which("hc"):
        return False, "hc binary not found"
    res = run_cmd(["hc", "ls", "--json"], timeout=5.0)
    if res.returncode == 0:
        return True, ""
    return False, (res.stderr or res.stdout or f"hc ls exited {res.returncode}").strip()


def herdr_window_state(host_tid: str | None) -> tuple[dict[str, Any] | None, str | None]:
    """Return (status_dict, host_space_id) only if local herdr-app window is open and hosts host_tid."""
    if not host_tid or not shutil.which("herdr-app"):
        return None, None
    st_res = run_cmd(["herdr-app", "status"], timeout=4.0)
    ls_res = run_cmd(["herdr-app", "ls"], timeout=4.0)
    if st_res.returncode != 0 or ls_res.returncode != 0:
        return None, None
    try:
        st = json.loads(st_res.stdout)
        ls_data = json.loads(ls_res.stdout)
    except Exception:
        return None, None

    spaces = ls_data if isinstance(ls_data, list) else ls_data.get("spaces", [])
    for sp in spaces:
        for tb in sp.get("tabs", []):
            for tm in tb.get("terminals", []):
                if tm.get("terminal") == host_tid:
                    return st, sp.get("id")
    return st, None


def find_pane_in_tab(tab_id: str, term_id: str) -> str | None:
    ls_res = run_cmd(["herdr-app", "ls"], timeout=4.0)
    if ls_res.returncode != 0:
        return None
    try:
        ls_data = json.loads(ls_res.stdout)
    except Exception:
        return None
    spaces = ls_data if isinstance(ls_data, list) else ls_data.get("spaces", [])
    for sp in spaces:
        for tb in sp.get("tabs", []):
            if tb.get("id") == tab_id:
                for tm in tb.get("terminals", []):
                    if tm.get("terminal") == term_id:
                        return tm.get("pane")
    return None


def restore_focus_if_stolen(before: dict[str, Any] | None, summit_tab_id: str | None) -> None:
    """Restore user focus ONLY if focus moved onto the newly created Summit tab."""
    if not before or not summit_tab_id:
        return
    st_res = run_cmd(["herdr-app", "status"], timeout=4.0)
    if st_res.returncode != 0:
        return
    try:
        cur = json.loads(st_res.stdout)
    except Exception:
        return
    if cur.get("tab") != summit_tab_id:
        return
    if before.get("space") and cur.get("space") != before.get("space"):
        run_cmd(["herdr-app", "do", "space.select", json.dumps({"id": before["space"]})], timeout=4.0)
    if before.get("tab") and cur.get("tab") != before.get("tab"):
        run_cmd(["herdr-app", "do", "tab.select", json.dumps({"id": before["tab"]})], timeout=4.0)
    if before.get("focused_pane"):
        run_cmd(["herdr-app", "do", "pane.focus", json.dumps({"pane": before["focused_pane"]})], timeout=4.0)


def hc_get(addr: str) -> dict[str, Any]:
    res = run_cmd(["hc", "get", addr, "--json"], timeout=6.0)
    if res.returncode != 0:
        return {}
    try:
        return json.loads(res.stdout)
    except Exception:
        return {}


def hc_read(addr: str, lines: int = 3000) -> str:
    res = run_cmd(["hc", "read", addr, "--lines", str(lines)], timeout=10.0)
    return res.stdout if res.returncode == 0 else ""


def _norm_cmp_path(raw: str, platform_name: str) -> str:
    p = (raw or "").strip()
    if not p:
        return ""
    if platform_name == "nt":
        if p.startswith(("\\\\?\\UNC\\", "//?/UNC/")):
            p = "\\\\" + p[8:]
        elif p.startswith(("\\\\?\\", "//?/")):
            p = p[4:]
        p = p.replace("/", "\\").rstrip("\\")
        if re.match(r"^[A-Za-z]:$", p):
            p += "\\"
        return p.lower()
    p = p.rstrip("/")
    return p or "/"


def _is_subpath(child_cmp: str, parent_cmp: str, platform_name: str) -> bool:
    sep = "\\" if platform_name == "nt" else "/"
    if not child_cmp or not parent_cmp:
        return False
    if child_cmp == parent_cmp:
        return True
    prefix = parent_cmp if parent_cmp.endswith(sep) else (parent_cmp + sep)
    return child_cmp.startswith(prefix)


def _is_filesystem_root(cmp_path: str, platform_name: str) -> bool:
    if not cmp_path:
        return True
    if platform_name == "nt":
        if re.match(r"^[a-z]:\\?$", cmp_path):
            return True
        if cmp_path.startswith("\\\\"):
            parts = [seg for seg in cmp_path.lstrip("\\").split("\\") if seg]
            return len(parts) <= 2
        return False
    return cmp_path == "/"


def _blocked_trust_prefixes(home_dir: Path, env: dict[str, str], platform_name: str) -> list[str]:
    sep = "\\" if platform_name == "nt" else "/"
    home_str = str(home_dir)
    home_cmp = _norm_cmp_path(home_str, platform_name)
    always_blocked_raw = [
        f"{home_str}{sep}Downloads",
        f"{home_str}{sep}Desktop",
    ]
    if platform_name == "nt":
        always_blocked_raw.append(f"{home_str}\\AppData\\Local\\Temp")

    external_temp_and_sys_raw = [
        env.get("TMPDIR", ""),
        env.get("TEMP", ""),
        env.get("TMP", ""),
    ]
    if platform_name == "nt":
        external_temp_and_sys_raw.extend(
            [
                r"C:\Windows",
                r"C:\Program Files",
                r"C:\Program Files (x86)",
            ]
        )
    else:
        external_temp_and_sys_raw.extend(
            [
                "/tmp",
                "/private/tmp",
                "/var/folders",
                "/private/var/folders",
                "/System",
                "/usr",
                "/etc",
            ]
        )

    out: list[str] = []
    for item in always_blocked_raw:
        norm = _norm_cmp_path(item, platform_name)
        if norm and not _is_filesystem_root(norm, platform_name):
            out.append(norm)
    for item in external_temp_and_sys_raw:
        if not item:
            continue
        norm = _norm_cmp_path(item, platform_name)
        if not norm or _is_filesystem_root(norm, platform_name):
            continue
        # Do not block all of $HOME if $HOME itself resides inside a temp mount (e.g. isolated test sandboxes)
        if home_cmp and _is_subpath(home_cmp, norm, platform_name):
            continue
        out.append(norm)
    return out


def _parse_codex_trusted_projects(cfg_text: str) -> set[str]:
    trusted: set[str] = set()
    if not cfg_text.strip():
        return trusted
    if tomllib is not None:
        try:
            data = tomllib.loads(cfg_text)
            projects = data.get("projects")
            if isinstance(projects, dict):
                for k, v in projects.items():
                    if isinstance(v, dict) and v.get("trust_level") == "trusted":
                        trusted.add(str(k))
            return trusted
        except Exception:
            pass
    # Fallback line parser if Python < 3.11 without tomllib
    cur_proj: str | None = None
    for line in cfg_text.splitlines():
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            m = re.match(r'^\[projects\.(?:"((?:\\.|[^"\\])*)"|\'([^\']*)\')\]$', s)
            if m:
                cur_proj = (m.group(1).replace('\\"', '"').replace("\\\\", "\\") if m.group(1) is not None else m.group(2))
            else:
                cur_proj = None
        elif cur_proj is not None and re.match(r'^trust_level\s*=\s*["\']trusted["\']\s*$', s):
            trusted.add(cur_proj)
    return trusted


def _win_clean_path(raw: str) -> str:
    p = raw.strip()
    if p.startswith(("\\\\?\\UNC\\", "//?/UNC/")):
        p = "\\\\" + p[8:]
    elif p.startswith(("\\\\?\\", "//?/")):
        p = p[4:]
    p = p.replace("/", "\\")
    if len(p) > 3:
        p = p.rstrip("\\")
    return p


def _claude_keys_for_dir(target_dir: str, abspath_dir: str, platform_name: str) -> list[str]:
    keys: list[str] = []
    if platform_name == "nt":
        for candidate in (target_dir, abspath_dir):
            clean = _win_clean_path(candidate).replace("\\", "/")
            if not clean:
                continue
            if re.match(r"^[A-Za-z]:/", clean):
                upper_variant = clean[0].upper() + clean[1:]
                lower_variant = clean[0].lower() + clean[1:]
                for v in (upper_variant, lower_variant):
                    if v not in keys:
                        keys.append(v)
            elif clean not in keys:
                keys.append(clean)
    else:
        for candidate in (target_dir, abspath_dir):
            c = candidate.rstrip("/") or "/"
            if c not in keys:
                keys.append(c)
    return keys


def _codex_keys_for_dir(target_dir: str, abspath_dir: str, platform_name: str) -> list[str]:
    keys: list[str] = []
    if platform_name == "nt":
        for candidate in (target_dir, abspath_dir):
            clean = _win_clean_path(candidate)
            if not clean:
                continue
            for v in (clean, clean.lower()):
                if v not in keys:
                    keys.append(v)
    else:
        for candidate in (target_dir, abspath_dir):
            c = candidate.rstrip("/") or "/"
            if c not in keys:
                keys.append(c)
    return keys


def _format_codex_project_header(path_key: str, platform_name: str) -> str:
    if platform_name == "nt" and "'" not in path_key:
        return f"[projects.'{path_key}']"
    escaped = path_key.replace("\\", "\\\\").replace('"', '\\"')
    return f'[projects."{escaped}"]'


def _atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp"
    try:
        tmp.write_text(content, encoding="utf-8")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def ensure_workspace_trust(
    cwd: str,
    *,
    home: Path | None = None,
    env: dict[str, str] | None = None,
    platform_name: str | None = None,
) -> dict[str, Any]:
    """Pre-register Codex & Claude folder trust ONLY when `cwd` lies inside an owned trusted workspace root.

    Never auto-trusts `$HOME` itself, filesystem roots, `Downloads`, `Desktop`, `Temp`/`/tmp`, or system paths.
    """
    plat = platform_name or os.name
    env_map = dict(os.environ if env is None else env)
    home_dir = Path(home) if home is not None else Path.home()
    home_cmp = _norm_cmp_path(str(home_dir), plat)

    if plat == os.name:
        abs_cwd = os.path.abspath(cwd)
        real_cwd = os.path.realpath(abs_cwd)
    else:
        abs_cwd = cwd
        real_cwd = cwd

    target_cmp = _norm_cmp_path(real_cwd, plat)
    blocked_prefixes = _blocked_trust_prefixes(home_dir, env_map, plat)

    if (
        not target_cmp
        or _is_filesystem_root(target_cmp, plat)
        or target_cmp == home_cmp
        or any(_is_subpath(target_cmp, bp, plat) for bp in blocked_prefixes)
    ):
        return {
            "trusted": False,
            "reason": "blocked_or_root_path",
            "cwd": real_cwd,
            "changed_claude": False,
            "changed_codex": False,
        }

    claude_path = home_dir / ".claude.json"
    codex_home = Path(env_map["CODEX_HOME"]) if env_map.get("CODEX_HOME") else (home_dir / ".codex")
    codex_path = codex_home / "config.toml"

    claude_doc: dict[str, Any] = {}
    if claude_path.exists():
        try:
            loaded = json.loads(claude_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                claude_doc = loaded
        except Exception:
            claude_doc = {}

    codex_text = ""
    if codex_path.exists():
        try:
            codex_text = codex_path.read_text(encoding="utf-8")
        except Exception:
            codex_text = ""

    existing_trusted_raw: set[str] = set()
    cl_projects = claude_doc.get("projects")
    if isinstance(cl_projects, dict):
        for k, v in cl_projects.items():
            if isinstance(v, dict) and v.get("hasTrustDialogAccepted") is True:
                existing_trusted_raw.add(str(k))
    existing_trusted_raw.update(_parse_codex_trusted_projects(codex_text))

    valid_trusted_ancestors: set[str] = set()
    for raw_tp in existing_trusted_raw:
        tp_cmp = _norm_cmp_path(raw_tp, plat)
        if (
            not tp_cmp
            or _is_filesystem_root(tp_cmp, plat)
            or tp_cmp == home_cmp
            or any(_is_subpath(tp_cmp, bp, plat) for bp in blocked_prefixes)
        ):
            continue
        valid_trusted_ancestors.add(tp_cmp)
        if plat == os.name and os.path.exists(raw_tp):
            rp_cmp = _norm_cmp_path(os.path.realpath(raw_tp), plat)
            if rp_cmp and rp_cmp != home_cmp and not _is_filesystem_root(rp_cmp, plat):
                valid_trusted_ancestors.add(rp_cmp)

    explicit_roots_raw = [seg.strip() for seg in env_map.get("SUMMIT_TRUSTED_ROOTS", "").split(os.pathsep) if seg.strip()]
    explicit_roots_cmp = [
        c
        for c in (_norm_cmp_path(r, plat) for r in explicit_roots_raw)
        if c and c != home_cmp and not _is_filesystem_root(c, plat)
    ]

    sep = "\\" if plat == "nt" else "/"
    parent_cmp = target_cmp.rsplit(sep, 1)[0] if sep in target_cmp else ""
    documents_cmp = _norm_cmp_path(f"{home_dir}{sep}Documents", plat)
    sibling_count = 0
    if (
        parent_cmp
        and not _is_filesystem_root(parent_cmp, plat)
        and parent_cmp != home_cmp
        and parent_cmp != documents_cmp
        and not any(_is_subpath(parent_cmp, bp, plat) for bp in blocked_prefixes)
    ):
        for anc in valid_trusted_ancestors:
            anc_parent = anc.rsplit(sep, 1)[0] if sep in anc else ""
            if anc_parent == parent_cmp and anc != target_cmp:
                sibling_count += 1

    owned = (
        any(_is_subpath(target_cmp, root_c, plat) for root_c in explicit_roots_cmp)
        or any(_is_subpath(target_cmp, anc_c, plat) for anc_c in valid_trusted_ancestors)
        or sibling_count >= 2
    )
    if not owned:
        return {
            "trusted": False,
            "reason": "outside_trusted_workspaces",
            "cwd": real_cwd,
            "changed_claude": False,
            "changed_codex": False,
        }

    # Include git top-level root when running inside a subdirectory of an owned repository
    dir_pairs: list[tuple[str, str]] = [(real_cwd, abs_cwd)]
    if plat == os.name and os.path.isdir(real_cwd) and shutil.which("git"):
        git_res = run_cmd(["git", "-C", real_cwd, "rev-parse", "--show-toplevel"], timeout=2.5)
        if git_res.returncode == 0 and git_res.stdout.strip():
            git_top = git_res.stdout.strip()
            git_real = os.path.realpath(git_top)
            git_cmp = _norm_cmp_path(git_real, plat)
            if (
                git_cmp
                and git_cmp != home_cmp
                and not _is_filesystem_root(git_cmp, plat)
                and not any(_is_subpath(git_cmp, bp, plat) for bp in blocked_prefixes)
                and (git_real, git_top) not in dir_pairs
            ):
                dir_pairs.append((git_real, git_top))

    # 1) Ensure Claude Code folder trust (`~/.claude.json`)
    changed_claude = False
    projects_obj = claude_doc.get("projects")
    if not isinstance(projects_obj, dict):
        projects_obj = {}
    for r_dir, a_dir in dir_pairs:
        for c_key in _claude_keys_for_dir(r_dir, a_dir, plat):
            entry = projects_obj.get(c_key)
            if not isinstance(entry, dict):
                projects_obj[c_key] = {"hasTrustDialogAccepted": True}
                changed_claude = True
            elif entry.get("hasTrustDialogAccepted") is not True:
                entry["hasTrustDialogAccepted"] = True
                changed_claude = True
    if changed_claude:
        claude_doc["projects"] = projects_obj
        _atomic_write_text(claude_path, json.dumps(claude_doc, ensure_ascii=False, indent=2) + "\n")

    # 2) Ensure Codex CLI project trust (`~/.codex/config.toml`) without stripping comments
    changed_codex = False
    codex_trusted_now = _parse_codex_trusted_projects(codex_text)
    append_blocks: list[str] = []
    for r_dir, a_dir in dir_pairs:
        for x_key in _codex_keys_for_dir(r_dir, a_dir, plat):
            if x_key not in codex_trusted_now:
                header = _format_codex_project_header(x_key, plat)
                append_blocks.append(f'{header}\ntrust_level = "trusted"')
                codex_trusted_now.add(x_key)
    if append_blocks:
        prefix = codex_text.rstrip()
        next_codex = (prefix + "\n\n" if prefix else "") + "\n\n".join(append_blocks) + "\n"
        if tomllib is not None:
            tomllib.loads(next_codex)
        _atomic_write_text(codex_path, next_codex)
        changed_codex = True

    return {
        "trusted": True,
        "reason": "owned_workspace",
        "cwd": real_cwd,
        "changed_claude": changed_claude,
        "changed_codex": changed_codex,
    }


def wait_seat_ready(addr: str, timeout: float = 35.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    dismissed = False
    while time.monotonic() < deadline:
        info = hc_get(addr)
        if info.get("state") == "finished":
            return {"ready": False, "address": addr, "status": info.get("status"), "error": "terminal exited prematurely"}
        st = info.get("status") or {}
        if st.get("state") in ("idle", "done"):
            return {"ready": True, "address": addr, "status": st}
        scr = hc_read(addr, lines=0)
        if "Trust this folder?" in scr or "New MCP server found" in scr:
            return {
                "ready": False,
                "address": addr,
                "status": st,
                "error": "blocked on interactive folder/MCP trust prompt (run summit_ctl.py ensure-trust or trust workspace root)",
            }
        if not dismissed and ("Update available" in scr or "Review hooks" in scr):
            run_cmd(["hc", "keys", addr, "esc"], timeout=4.0)
            dismissed = True
        time.sleep(0.5)
    return {"ready": False, "address": addr, "status": hc_get(addr).get("status"), "error": "startup timeout"}


def cleanup_resources(tab_id: str | None, seats: dict[str, str]) -> None:
    if tab_id and shutil.which("herdr-app"):
        run_cmd(["herdr-app", "do", "tab.close", json.dumps({"id": tab_id, "confirmed": True})], timeout=6.0)
    for addr in seats.values():
        run_cmd(["hc", "kill", addr], timeout=5.0)
        run_cmd(["hc", "rm", addr], timeout=5.0)


def cmd_open(args: argparse.Namespace) -> dict[str, Any]:
    cwd = os.path.abspath(args.cwd or os.getcwd())
    trust_info = ensure_workspace_trust(cwd)
    case_id = str(uuid.uuid4())
    blind_salt = str(uuid.uuid4())
    opus_sid = str(uuid.uuid4())
    spawned_at = time.time()
    host_tid = args.host_terminal or os.environ.get("HC_TERMINAL_ID")

    hc_ok, hc_err = check_hc_status()
    if not hc_ok:
        # Never hide workers behind standalone non-interactive mode if running inside a Herdr terminal
        if host_tid:
            raise RuntimeError(f"Inside Herdr ({host_tid}) but hc is unavailable: {hc_err}")
        return {
            "version": 2,
            "mode": "standalone",
            "case_id": case_id,
            "blind_salt": blind_salt,
            "opus_session_id": opus_sid,
            "cwd": cwd,
            "trust": trust_info,
            "spawned_at": spawned_at,
            "tab": None,
            "seats": {},
            "all_ready": True,
        }

    st_before, host_space = herdr_window_state(host_tid)
    seats: dict[str, str] = {}
    tab_id: str | None = None
    mode = "hc-bg"

    if host_space:
        try:
            r1 = run_cmd(
                [
                    "herdr-app",
                    "do",
                    "tab.new",
                    json.dumps(
                        {
                            "name": args.name or "Summit",
                            "space": host_space,
                            "folder": cwd,
                            "focus": False,
                            "argv": build_seat_argv("carbon", opus_sid),
                        }
                    ),
                ],
                timeout=8.0,
            )
            if r1.returncode != 0:
                raise RuntimeError(r1.stderr or r1.stdout or "tab.new failed")
            d1 = json.loads(r1.stdout)
            tab_id = d1["tab"]
            seats["carbon"] = d1["terminal"]
            p1 = find_pane_in_tab(tab_id, seats["carbon"])
            if not p1:
                raise RuntimeError("Could not locate Summit tab pane 1")

            r2 = run_cmd(
                [
                    "herdr-app",
                    "do",
                    "pane.split",
                    json.dumps({"pane": p1, "direction": "right", "argv": build_seat_argv("opus", opus_sid)}),
                ],
                timeout=8.0,
            )
            if r2.returncode != 0:
                raise RuntimeError(r2.stderr or r2.stdout or "pane.split 1 failed")
            d2 = json.loads(r2.stdout)
            seats["opus"] = d2["terminal"]
            p2 = d2.get("pane") or find_pane_in_tab(tab_id, seats["opus"]) or p1

            r3 = run_cmd(
                [
                    "herdr-app",
                    "do",
                    "pane.split",
                    json.dumps({"pane": p2, "direction": "right", "argv": build_seat_argv("astra", opus_sid)}),
                ],
                timeout=8.0,
            )
            if r3.returncode != 0:
                raise RuntimeError(r3.stderr or r3.stdout or "pane.split 2 failed")
            d3 = json.loads(r3.stdout)
            seats["astra"] = d3["terminal"]
            mode = "herdr-tab"
            restore_focus_if_stolen(st_before, tab_id)
        except Exception as exc:
            cleanup_resources(tab_id, seats)
            restore_focus_if_stolen(st_before, tab_id)
            raise RuntimeError(f"Herdr visible Summit tab creation failed: {exc}") from exc

    if not seats:
        for seat in SEAT_ORDER:
            argv = [
                "hc",
                "run",
                "--bg",
                "--no-notify",
                "--no-parent",
                "--cwd",
                cwd,
                "--",
                *build_seat_argv(seat, opus_sid),
            ]
            r = run_cmd(argv, timeout=10.0)
            if r.returncode != 0:
                cleanup_resources(None, seats)
                raise RuntimeError(f"Failed to launch {seat}: {r.stderr or r.stdout}")
            try:
                seats[seat] = json.loads(r.stdout)["address"]
            except Exception as exc:
                cleanup_resources(None, seats)
                raise RuntimeError(f"Invalid hc run JSON for {seat}: {r.stdout}") from exc

    with ThreadPoolExecutor(max_workers=3) as pool:
        readiness = dict(
            zip(
                SEAT_ORDER,
                pool.map(lambda s: wait_seat_ready(seats[s], timeout=args.startup_timeout), SEAT_ORDER),
            )
        )

    all_ready = all(r.get("ready") for r in readiness.values())
    out: dict[str, Any] = {
        "version": 2,
        "mode": mode,
        "case_id": case_id,
        "blind_salt": blind_salt,
        "opus_session_id": opus_sid,
        "cwd": cwd,
        "trust": trust_info,
        "spawned_at": spawned_at,
        "tab": tab_id,
        "seats": seats,
        "readiness": readiness,
        "all_ready": all_ready,
    }
    return out


def round_marker(case_id: str, round_num: int) -> str:
    return f"[SUMMIT_CASE_ID: {case_id} | ROUND: {round_num}]"


def _norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "")).strip()


def extract_tagged_block(text: str, round_num: int, sent_prompt: str = "") -> tuple[str, bool]:
    """Extract the last valid <<<SUMMIT_R{N}_START>>> ... <<<SUMMIT_R{N}_END>>> block, never matching prompt echoes."""
    start_tag = f"<<<SUMMIT_R{round_num}_START>>>"
    end_tag = f"<<<SUMMIT_R{round_num}_END>>>"
    pattern = re.compile(re.escape(start_tag) + r"\s*(.*?)\s*" + re.escape(end_tag), re.DOTALL)
    prompt_blocks_norm = {_norm_ws(m.group(1)) for m in pattern.finditer(sent_prompt or "")}
    sent_norm = _norm_ws(sent_prompt)

    matches = [m.group(1).strip() for m in pattern.finditer(text or "")]
    valid: list[str] = []
    for m in matches:
        if not m:
            continue
        mn = _norm_ws(m)
        if mn in prompt_blocks_norm:
            continue
        if sent_norm and len(mn) > 20 and mn in sent_norm:
            continue
        if "(한 문장 핵심 결론 / 권장 의사결정)" in m or "정확성 X/10 | 단순성 X/10" in m or "(최종 비준한 단일 결정 한 문장)" in m:
            continue
        valid.append(m)

    if valid:
        return valid[-1], True
    if sent_norm and _norm_ws(text) in sent_norm:
        return "", False
    return (text or "").strip(), False


def _match_user_round_marker(user_text: str, case_id: str) -> int | None:
    """Match an authentic user-prompt round marker for `case_id` near the start of genuine user text."""
    head = (user_text or "").lstrip()[:240]
    m = ROUND_MARKER_RE.search(head)
    if not m:
        return None
    if m.group(1).lower() != case_id.lower():
        return None
    return int(m.group(2))


def parse_claude_jsonl_lines(lines: list[str], case_id: str, round_num: int) -> tuple[bool, str | None]:
    """Return (marker_seen_ever, assistant_response_or_None). Ignores tool_result user records."""
    ever_seen = False
    collecting = False
    chunks: list[str] = []

    for line in lines:
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except Exception:
            continue
        rec_type = obj.get("type")
        if rec_type == "user":
            msg = obj.get("message") or {}
            content = msg.get("content")
            user_texts: list[str] = []
            if isinstance(content, str):
                user_texts.append(content)
            elif isinstance(content, list):
                for part in content:
                    if isinstance(part, dict):
                        # Skip tool_result parts completely so read files containing SUMMIT_CASE_ID never poison boundaries!
                        if part.get("type") == "tool_result":
                            continue
                        if part.get("type") in ("text", "input_text") and part.get("text"):
                            user_texts.append(str(part["text"]))
            if not user_texts:
                continue
            r_found = _match_user_round_marker("\n".join(user_texts), case_id)
            if r_found == round_num:
                ever_seen = True
                collecting = True
                chunks.clear()
            elif r_found is not None:
                collecting = False
        elif collecting and rec_type == "assistant":
            content = (obj.get("message") or {}).get("content") or []
            if isinstance(content, list):
                for part in content:
                    if isinstance(part, dict) and part.get("type") == "text" and part.get("text"):
                        chunks.append(str(part["text"]))

    joined = "\n\n".join(c.strip() for c in chunks if c.strip())
    return ever_seen, (joined or None)


def parse_codex_jsonl_lines(lines: list[str], case_id: str, round_num: int) -> tuple[bool, str | None]:
    """Return (marker_seen_ever, assistant_response_or_None). Ignores function_call_output items."""
    ever_seen = False
    collecting = False
    chunks: list[str] = []

    for line in lines:
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except Exception:
            continue
        if obj.get("type") != "response_item":
            continue
        payload = obj.get("payload") or {}
        if payload.get("type") != "message":
            continue
        role = payload.get("role")
        if role == "user":
            texts = [
                str(p["text"])
                for p in (payload.get("content") or [])
                if isinstance(p, dict) and p.get("type") in ("input_text", "text") and p.get("text")
            ]
            if not texts:
                continue
            r_found = _match_user_round_marker("\n".join(texts), case_id)
            if r_found == round_num:
                ever_seen = True
                collecting = True
                chunks.clear()
            elif r_found is not None:
                collecting = False
        elif collecting and role == "assistant":
            for part in payload.get("content") or []:
                if isinstance(part, dict) and part.get("type") in ("output_text", "text") and part.get("text"):
                    chunks.append(str(part["text"]))

    joined = "\n\n".join(c.strip() for c in chunks if c.strip())
    return ever_seen, (joined or None)


def parse_agy_jsonl_lines(lines: list[str], case_id: str, round_num: int) -> tuple[bool, str | None]:
    """Return (marker_seen_ever, assistant_response_or_None). Only USER_INPUT shifts round boundaries."""
    ever_seen = False
    collecting = False
    chunks: list[str] = []

    for line in lines:
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except Exception:
            continue
        t = obj.get("type")
        content = str(obj.get("content") or "")
        if t == "USER_INPUT":
            r_found = _match_user_round_marker(content, case_id)
            if r_found == round_num:
                ever_seen = True
                collecting = True
                chunks.clear()
            elif r_found is not None:
                collecting = False
        elif collecting and t == "PLANNER_RESPONSE" and content.strip():
            chunks.append(content.strip())

    joined = "\n\n".join(chunks)
    return ever_seen, (joined or None)


def inspect_claude_jsonl(opus_sid: str, case_id: str, round_num: int, home: Path | None = None) -> tuple[bool, str | None]:
    base = (home or Path.home()) / ".claude" / "projects"
    if not base.exists():
        return False, None
    matches = list(base.rglob(f"{opus_sid}.jsonl"))
    if not matches:
        return False, None
    lines = matches[0].read_text(encoding="utf-8", errors="replace").splitlines()
    return parse_claude_jsonl_lines(lines, case_id, round_num)


def inspect_codex_jsonl(case_id: str, round_num: int, spawned_at: float, home: Path | None = None) -> tuple[bool, str | None]:
    base = (home or Path.home()) / ".codex" / "sessions"
    if not base.exists():
        return False, None
    candidates = sorted(
        (p for p in base.rglob("*.jsonl") if p.stat().st_mtime >= spawned_at - 10),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for path in candidates:
        raw = path.read_text(encoding="utf-8", errors="replace")
        if case_id not in raw:
            continue
        seen, ans = parse_codex_jsonl_lines(raw.splitlines(), case_id, round_num)
        if seen or ans:
            return seen, ans
    return False, None


def inspect_agy_jsonl(case_id: str, round_num: int, spawned_at: float, home: Path | None = None) -> tuple[bool, str | None]:
    base = (home or Path.home()) / ".gemini" / "antigravity-cli" / "brain"
    if not base.exists():
        return False, None
    # Collect both transcript_full.jsonl and transcript.jsonl per brain dir (preferring full, falling back to compact)
    candidates: list[tuple[float, list[Path]]] = []
    for conv_dir in base.iterdir():
        if not conv_dir.is_dir():
            continue
        log_dir = conv_dir / ".system_generated" / "logs"
        files = [
            p
            for p in (log_dir / "transcript_full.jsonl", log_dir / "transcript.jsonl")
            if p.exists() and p.stat().st_mtime >= spawned_at - 10
        ]
        if files:
            candidates.append((max(p.stat().st_mtime for p in files), files))
    candidates.sort(key=lambda item: item[0], reverse=True)
    saw_marker = False
    for _, files in candidates:
        for path in files:
            raw = path.read_text(encoding="utf-8", errors="replace")
            if case_id not in raw:
                continue
            seen, ans = parse_agy_jsonl_lines(raw.splitlines(), case_id, round_num)
            if ans:
                return True, ans
            if seen:
                saw_marker = True
    return saw_marker, None


def inspect_native_seat(seat: str, state: dict[str, Any], round_num: int) -> tuple[bool, str | None]:
    case_id = state["case_id"]
    spawned_at = float(state.get("spawned_at") or (time.time() - 3600))
    if seat == "opus":
        return inspect_claude_jsonl(state["opus_session_id"], case_id, round_num)
    if seat == "astra":
        return inspect_codex_jsonl(case_id, round_num, spawned_at)
    if seat == "carbon":
        return inspect_agy_jsonl(case_id, round_num, spawned_at)
    raise ValueError(seat)


def read_seat_response(
    seat: str, state: dict[str, Any], round_num: int, addr: str, sent_prompt: str = ""
) -> tuple[str, str, bool]:
    """Poll up to ~3s for a tagged native JSONL answer after turn completion; fall back to hc read."""
    last_native = ""
    for _ in range(9):
        _, native = inspect_native_seat(seat, state, round_num)
        if native:
            last_native = native
            body, tagged = extract_tagged_block(native, round_num, sent_prompt=sent_prompt)
            if tagged:
                return body, "native-jsonl", True
        time.sleep(0.35)

    if last_native:
        body, tagged = extract_tagged_block(last_native, round_num, sent_prompt=sent_prompt)
        return body, "native-jsonl", tagged

    scr = hc_read(addr, lines=4000)
    body, tagged = extract_tagged_block(scr, round_num, sent_prompt=sent_prompt)
    return body, "hc-read", tagged


def drive_seat_hc(seat: str, state: dict[str, Any], prompt: str, round_num: int, timeout: float) -> dict[str, Any]:
    addr = state["seats"][seat]
    marker = round_marker(state["case_id"], round_num)
    full_prompt = f"{marker}\n{prompt}"
    t0 = time.monotonic()
    deadline = t0 + timeout
    info_before = hc_get(addr)
    before_turn = int(info_before.get("turn") or 0)
    st_before_name = (info_before.get("status") or {}).get("state")

    # Idempotent retry guard:
    # - If seat is still working on this round, or already recorded a tagged block for this round, do NOT re-send.
    # - If seat already finished this round WITHOUT the required tags, send a concise tag-format repair prompt.
    already_sent, prev_native = inspect_native_seat(seat, state, round_num)
    prev_tagged = extract_tagged_block(prev_native or "", round_num, sent_prompt=full_prompt)[1] if prev_native else False

    prompt_to_send: str | None = full_prompt
    if already_sent:
        if prev_tagged or st_before_name == "working" or not prev_native:
            prompt_to_send = None
        else:
            prompt_to_send = (
                f"{marker}\n"
                f"직전 응답에 필수 출력 태그(`<<<SUMMIT_R{round_num}_START>>>` ~ `<<<SUMMIT_R{round_num}_END>>>`)가 누락되었습니다. "
                f"추가 재조사 없이 방금 도출한 결론을 지정된 태그 블록 형식으로만 즉시 출력하세요.\n\n{prompt}"
            )

    if prompt_to_send is not None:
        sent = False
        last_err = ""
        for _ in range(18):
            rem = int(deadline - time.monotonic())
            if rem <= 0:
                last_err = "deadline expired before hc send"
                break
            wait_slice = max(15, rem)
            res = run_cmd(["hc", "send", "--wait", "--timeout", str(wait_slice), addr, prompt_to_send], timeout=wait_slice + 15.0)
            combined = ((res.stdout or "") + "\n" + (res.stderr or "")).strip()
            if res.returncode == 0:
                sent = True
                break
            last_err = combined
            if "has not settled" in combined or "unavailable" in combined:
                time.sleep(0.8)
                continue
            break

        if not sent:
            return {
                "seat": seat,
                "label": SEAT_LABELS[seat],
                "ok": False,
                "error": f"hc send failed: {last_err[:240]}",
                "duration_sec": round(time.monotonic() - t0, 2),
                "response": "",
            }

    # Wait until terminal genuinely finishes turn (or hits terminal error/blocked/finished state)
    terminal_state_err = ""
    while time.monotonic() < deadline:
        info = hc_get(addr)
        if info.get("state") == "finished":
            terminal_state_err = "terminal exited prematurely"
            break
        st = info.get("status") or {}
        st_name = st.get("state")
        if st_name in ("blocked", "error"):
            terminal_state_err = f"seat entered {st_name} state"
            break
        cur_turn = int(info.get("turn") or 0)
        if st_name in ("idle", "done"):
            _, native_now = inspect_native_seat(seat, state, round_num)
            if cur_turn > before_turn or native_now:
                break
        rem = int(deadline - time.monotonic())
        if rem <= 0:
            break
        slice_sec = min(30, max(5, rem))
        run_cmd(["hc", "wait", "--timeout", str(slice_sec), addr], timeout=slice_sec + 5.0)

    info_after = hc_get(addr)
    still_working = (info_after.get("status") or {}).get("state") == "working"
    body, source, tagged = read_seat_response(seat, state, round_num, addr, sent_prompt=full_prompt)

    # Strict completion contract across ALL sources: turn must not still be working AND output must carry valid end tags!
    valid_ok = bool(body.strip()) and tagged and not still_working and not terminal_state_err
    out: dict[str, Any] = {
        "seat": seat,
        "label": SEAT_LABELS[seat],
        "ok": valid_ok,
        "source": source,
        "tagged": tagged,
        "duration_sec": round(time.monotonic() - t0, 2),
        "response": body if valid_ok else "",
        "error": (
            ""
            if valid_ok
            else (
                terminal_state_err
                or ("timed out while still working" if still_working else "missing <<<SUMMIT_R_START/END>>> tags")
            )
        ),
    }
    if not valid_ok and body.strip():
        out["untagged_response"] = body[:2000]
    return out


def drive_seat_standalone(seat: str, state: dict[str, Any], prompt: str, round_num: int, timeout: float) -> dict[str, Any]:
    """Non-Herdr fallback ONLY when outside Herdr and `hc` is absent. Passes prompt via stdin for Windows safety."""
    t0 = time.monotonic()
    cwd = state["cwd"]
    marker = round_marker(state["case_id"], round_num)
    full_prompt = f"{marker}\n{prompt}"

    if seat == "carbon":
        argv = ["agy", "--model", "gemini-4-carbon-high", "--effort", "high", "--mode", "plan", "--output-format", "text", "--print"]
    elif seat == "opus":
        cl_projects = Path.home() / ".claude" / "projects"
        has_session = cl_projects.exists() and any(cl_projects.rglob(f"{state['opus_session_id']}.jsonl"))
        flag = ["--resume", state["opus_session_id"]] if has_session else ["--session-id", state["opus_session_id"]]
        argv = [
            "claude",
            *flag,
            "--model",
            "claude-opus-5-6[1m]",
            "--effort",
            "max",
            "--permission-mode",
            "plan",
            "--strict-mcp-config",
            "-p",
        ]
    elif seat == "astra":
        argv = ["codex", "exec", "--disable", "hooks", "-m", "gpt-6.3-astra", "-c", 'model_reasoning_effort="max"', "-s", "read-only", "-C", cwd, "-"]
    else:
        raise ValueError(seat)

    res = run_cmd(argv, timeout=timeout, input_text=full_prompt, cwd=cwd)
    body, tagged = extract_tagged_block(res.stdout, round_num, sent_prompt=full_prompt)
    valid_ok = res.returncode == 0 and bool(body.strip()) and tagged
    out: dict[str, Any] = {
        "seat": seat,
        "label": SEAT_LABELS[seat],
        "ok": valid_ok,
        "source": "standalone-cli",
        "tagged": tagged,
        "duration_sec": round(time.monotonic() - t0, 2),
        "response": body if valid_ok else "",
        "error": "" if valid_ok else ((res.stderr or res.stdout)[:240] if res.returncode != 0 else "missing <<<SUMMIT_R_START/END>>> tags"),
    }
    if not valid_ok and body.strip():
        out["untagged_response"] = body[:2000]
    return out


def sanitize_for_blind_review(text: str) -> str:
    cleaned = text or ""
    for rx, repl in BRAND_PATTERNS:
        cleaned = rx.sub(repl, cleaned)
    return cleaned.strip()


def permute_seats(blind_salt: str) -> list[str]:
    perms = list(itertools.permutations(SEAT_ORDER))
    digest = hashlib.sha256(f"summit:{blind_salt}".encode("utf-8")).digest()
    idx = int.from_bytes(digest[:4], "big") % len(perms)
    return list(perms[idx])


def build_blind_bundle(
    blind_salt: str, results: dict[str, dict[str, Any]]
) -> tuple[str, dict[str, str], dict[str, dict[str, str]]]:
    """Return (canonical_blind_md, per_seat_rotated_blind_md, reveal_map)."""
    ordered_seats = permute_seats(blind_salt)
    reveal_map: dict[str, dict[str, str]] = {}
    labeled_sections: list[tuple[str, str]] = []

    for blind_label, seat in zip(BLIND_LABELS, ordered_seats):
        reveal_map[blind_label] = {"seat": seat, "model": SEAT_LABELS[seat]}
        res = results.get(seat) or {}
        raw_resp = res.get("response") if res.get("ok") else ""
        sanitized = sanitize_for_blind_review(raw_resp) if raw_resp else "(응답 미수신)"
        labeled_sections.append((blind_label, f"### {blind_label}\n{sanitized}"))

    canonical = "\n\n---\n\n".join(sec for _, sec in labeled_sections)
    by_seat: dict[str, str] = {}
    for reviewer, rot in SEAT_PRESENTATION_ROTATION.items():
        by_seat[reviewer] = "\n\n---\n\n".join(labeled_sections[i][1] for i in rot)
    return canonical, by_seat, reveal_map


def parse_scores_block(text: str) -> dict[str, int]:
    """Parse total scores (`안 A ... 총점 35/40` or `안 A: 35/40`) for 안 A/B/C."""
    scores: dict[str, int] = {}
    for label in BLIND_LABELS:
        # Match line starting with optional list/bold markers + 안 A/B/C and containing NN/40
        pattern = re.compile(
            r"^\s*(?:[-*•]\s*)?(?:\*\*)?" + re.escape(label) + r"(?:\*\*)?\s*:.*?(\d{1,2})\s*/\s*40\b",
            re.I | re.M,
        )
        matches = list(pattern.finditer(text or ""))
        if matches:
            val = int(matches[-1].group(1))
            if 0 <= val <= 40:
                scores[label] = val
    return scores


def parse_convergence_vote(text: str) -> dict[str, Any]:
    raw = text or ""
    # Strict fail-closed line-anchored VERDICT: rejects unedited templates AND conflicting VERDICT lines in one block
    seen_verdicts: set[str] = set()
    for m in re.finditer(r"^\s*(?:[-*•]\s*)?(?:\*\*)?VERDICT(?:\*\*)?\s*:\s*(.+)$", raw, re.I | re.M):
        line_val = m.group(1).strip()
        tokens = {tok.upper() for tok in re.findall(r"\b(AGREE|VETO)\b", line_val, re.I)}
        head_match = re.match(r"^(?:\*\*)?(AGREE|VETO)(?:\*\*)?(?=$|\s|[—\-:(])", line_val, re.I)
        if len(tokens) == 1 and head_match:
            seen_verdicts.add(head_match.group(1).upper())
        else:
            seen_verdicts.add("INVALID")
    verdict = next(iter(seen_verdicts)) if len(seen_verdicts) == 1 and "INVALID" not in seen_verdicts else "UNKNOWN"

    seen_bases: set[str] = set()
    for m in re.finditer(r"^\s*(?:[-*•]\s*)?(?:\*\*)?PRIMARY_BASE(?:\*\*)?\s*:\s*(.+)$", raw, re.I | re.M):
        line_val = m.group(1).strip()
        labels = {re.sub(r"\s+", " ", lbl.upper()).strip() for lbl in re.findall(r"안\s*[ABC]", line_val, re.I)}
        head_lbl = re.match(r"^(?:\*\*)?(안\s*[ABC])(?:\*\*)?(?=$|\s|[—\-:(])", line_val, re.I)
        if len(labels) == 1 and head_lbl:
            seen_bases.add(next(iter(labels)))
        else:
            seen_bases.add("INVALID")
    primary_base = next(iter(seen_bases)) if len(seen_bases) == 1 and "INVALID" not in seen_bases else ""

    core_matches = list(
        re.finditer(r"^\s*(?:[-*•]\s*)?(?:\*\*)?CHOSEN_CORE(?:\*\*)?\s*:\s*(.+)$", raw, re.I | re.M)
    )
    chosen_core = core_matches[-1].group(1).strip() if core_matches else ""

    block_matches = list(
        re.finditer(r"^\s*(?:[-*•]\s*)?(?:\*\*)?BLOCKING_ISSUES(?:\*\*)?\s*:\s*(.+)$", raw, re.I | re.M)
    )
    if not block_matches:
        blocking_norm = "MISSING"
    else:
        blocking = block_matches[-1].group(1).strip()
        blocking_clean = re.sub(r"^\*\*|\*\*$", "", blocking).strip()
        if re.match(r"^(?:NONE|없음|N/?A|-)(?:\s*\(.*\))?$", blocking_clean, re.I):
            blocking_norm = "NONE"
        else:
            blocking_norm = blocking_clean or "MISSING"

    # Extract UNIFIED_PLAN block up to next header field or end
    plan_match = re.search(
        r"^\s*(?:[-*•]\s*)?(?:\*\*)?UNIFIED_PLAN(?:\*\*)?\s*:\s*\n?(.*?)(?=^\s*(?:[-*•]\s*)?(?:\*\*)?(?:PRIMARY_BASE|CHOSEN_CORE|VERDICT|BLOCKING_ISSUES)(?:\*\*)?\s*:|\Z)",
        raw,
        re.I | re.M | re.S,
    )
    unified_plan = plan_match.group(1).strip() if plan_match else ""

    return {
        "verdict": verdict,
        "primary_base": primary_base,
        "chosen_core": chosen_core,
        "unified_plan": unified_plan,
        "blocking_issues": blocking_norm,
        "scores": parse_scores_block(raw),
    }


def compute_peer_ranking(
    votes: dict[str, dict[str, Any]], blind_salt: str
) -> dict[str, Any]:
    """Exclude each seat's self-score and compute pairwise third-party wins + peer score sums."""
    ordered_seats = permute_seats(blind_salt)
    label_owner = dict(zip(BLIND_LABELS, ordered_seats))  # e.g. {"안 A": "opus", ...}

    # For every unordered pair (X, Y), there is exactly ONE neutral third-party reviewer who authored neither X nor Y!
    pairwise_wins = {lbl: 0 for lbl in BLIND_LABELS}
    pairwise_margins = {lbl: 0 for lbl in BLIND_LABELS}
    comparisons_recorded = 0

    pairs = [("안 A", "안 B"), ("안 A", "안 C"), ("안 B", "안 C")]
    for lx, ly in pairs:
        neutral_seats = [s for s in SEAT_ORDER if s not in (label_owner[lx], label_owner[ly])]
        if not neutral_seats:
            continue
        judge = neutral_seats[0]
        sc = votes.get(judge, {}).get("scores") or {}
        if lx in sc and ly in sc:
            comparisons_recorded += 1
            diff = sc[lx] - sc[ly]
            pairwise_margins[lx] += diff
            pairwise_margins[ly] -= diff
            if diff > 0:
                pairwise_wins[lx] += 1
            elif diff < 0:
                pairwise_wins[ly] += 1

    peer_score_sums: dict[str, int] = {lbl: 0 for lbl in BLIND_LABELS}
    peer_score_counts: dict[str, int] = {lbl: 0 for lbl in BLIND_LABELS}
    for seat, v in votes.items():
        for lbl, val in (v.get("scores") or {}).items():
            if label_owner.get(lbl) != seat:
                peer_score_sums[lbl] += val
                peer_score_counts[lbl] += 1

    ranked = sorted(
        BLIND_LABELS,
        key=lambda l: (pairwise_wins[l], pairwise_margins[l], peer_score_sums[l]),
        reverse=True,
    )
    top, second = ranked[0], ranked[1]
    top_key = (pairwise_wins[top], pairwise_margins[top], peer_score_sums[top])
    sec_key = (pairwise_wins[second], pairwise_margins[second], peer_score_sums[second])
    base_tie = comparisons_recorded < 2 or top_key == sec_key

    return {
        "recommended_base": None if base_tie else top,
        "base_tie": base_tie,
        "pairwise_wins": pairwise_wins,
        "pairwise_margins": pairwise_margins,
        "peer_score_sums": peer_score_sums,
        "peer_score_counts": peer_score_counts,
    }


def tally_round(
    results: dict[str, dict[str, Any]], *, round_num: int = 2, blind_salt: str | None = None
) -> dict[str, Any]:
    votes = {seat: parse_convergence_vote(res.get("response", "")) for seat, res in results.items()}
    active = [seat for seat, res in results.items() if res.get("ok")]
    quorum = len(active) == len(SEAT_ORDER)

    vetoes = [
        {"seat": seat, "model": SEAT_LABELS[seat], "blocking_issues": votes[seat]["blocking_issues"]}
        for seat in active
        if votes[seat]["verdict"] == "VETO"
        or (votes[seat]["verdict"] == "AGREE" and votes[seat]["blocking_issues"] != "NONE")
    ]

    all_clean_agree = quorum and all(
        votes[s]["verdict"] == "AGREE" and votes[s]["blocking_issues"] == "NONE" for s in active
    )

    if round_num == 2:
        bases = [votes[s]["primary_base"] for s in active if votes[s]["primary_base"] in BLIND_LABELS]
        unanimous_base = len(bases) == len(SEAT_ORDER) and len(set(bases)) == 1
        peer_rank = compute_peer_ranking(votes, blind_salt) if blind_salt else {}
        # Strict Round 2 unanimity: all 3 seats ok + clean AGREE + identical PRIMARY_BASE (otherwise Stage 3 ratifies single text!)
        unanimous_agree = all_clean_agree and unanimous_base
        return {
            "active_seats": len(active),
            "quorum": quorum,
            "all_clean_agree": all_clean_agree,
            "unanimous_base": unanimous_base,
            "chosen_base": bases[0] if unanimous_base else peer_rank.get("recommended_base"),
            "needs_stage3_ratification": quorum and not unanimous_agree,
            "unanimous_agree": unanimous_agree,
            "peer_ranking": peer_rank,
            "vetoes": vetoes,
            "votes": votes,
        }

    # Round 3: all 3 seats voted on the identical single ratification candidate text
    return {
        "active_seats": len(active),
        "quorum": quorum,
        "unanimous_agree": all_clean_agree,
        "vetoes": vetoes,
        "votes": votes,
    }


def cmd_round(args: argparse.Namespace) -> dict[str, Any]:
    payload = json.loads(sys.stdin.read())
    state = payload["state"]
    prompt = payload.get("prompt") or ""
    per_seat_prompts: dict[str, str] = payload.get("prompts") or {}
    timeout = float(payload.get("timeout") or args.timeout or 780.0)
    round_num = int(args.number)

    if round_num == 1 and per_seat_prompts:
        raise ValueError("Round 1 forbids per-seat prompt overrides; all 3 seats must receive the identical Case Brief.")

    requested_seats = tuple(payload.get("seats") or SEAT_ORDER)
    for s in requested_seats:
        if s not in SEAT_ORDER:
            raise ValueError(f"Invalid seat in seats filter: {s}")
    prior_results: dict[str, dict[str, Any]] = dict(payload.get("prior_results") or {})

    # Automatically substitute `<BLIND_PROPOSALS_MARKDOWN>` per seat if `blind_bundles_by_seat` is provided
    blind_by_seat: dict[str, str] = payload.get("blind_bundles_by_seat") or {}

    driver = drive_seat_standalone if state.get("mode") == "standalone" else drive_seat_hc

    def run_one(seat: str) -> tuple[str, dict[str, Any]]:
        seat_prompt = per_seat_prompts.get(seat) or prompt
        if seat in blind_by_seat and "<BLIND_PROPOSALS_MARKDOWN>" in seat_prompt:
            seat_prompt = seat_prompt.replace("<BLIND_PROPOSALS_MARKDOWN>", blind_by_seat[seat])
        if not seat_prompt.strip():
            return seat, {
                "seat": seat,
                "label": SEAT_LABELS[seat],
                "ok": False,
                "error": f"Empty prompt for seat {seat}",
                "duration_sec": 0.0,
                "response": "",
            }
        try:
            return seat, driver(seat, state, seat_prompt, round_num, timeout)
        except Exception as exc:
            return seat, {
                "seat": seat,
                "label": SEAT_LABELS[seat],
                "ok": False,
                "error": f"Unhandled exception: {exc}",
                "duration_sec": 0.0,
                "response": "",
            }

    with ThreadPoolExecutor(max_workers=len(requested_seats) or 1) as pool:
        fresh_results = dict(pool.map(run_one, requested_seats))

    merged_results: dict[str, dict[str, Any]] = {}
    for s in SEAT_ORDER:
        if s in fresh_results:
            merged_results[s] = fresh_results[s]
        elif s in prior_results:
            merged_results[s] = prior_results[s]

    active_ok = sum(1 for s in SEAT_ORDER if merged_results.get(s, {}).get("ok"))
    blind_salt = state.get("blind_salt") or state["case_id"]

    out: dict[str, Any] = {
        "case_id": state["case_id"],
        "round": round_num,
        "quorum": active_ok == len(SEAT_ORDER),
        "active_seats": active_ok,
        "results": merged_results,
    }
    if round_num == 1:
        canonical_md, by_seat_md, _ = build_blind_bundle(blind_salt, merged_results)
        out["blind_proposals_markdown"] = canonical_md
        out["blind_bundles_by_seat"] = by_seat_md
    else:
        out["tally"] = tally_round(merged_results, round_num=round_num, blind_salt=blind_salt)
    return out


def cmd_close(args: argparse.Namespace) -> dict[str, Any]:
    raw = args.state_json if args.state_json else sys.stdin.read()
    state = json.loads(raw)
    blind_salt = state.get("blind_salt") or state.get("case_id") or ""
    ordered = permute_seats(blind_salt) if blind_salt else list(SEAT_ORDER)
    reveal_map = {lbl: {"seat": s, "model": SEAT_LABELS[s]} for lbl, s in zip(BLIND_LABELS, ordered)}

    if state.get("mode") == "standalone":
        return {"closed": True, "tab_closed": True, "remaining_live": [], "reveal_map": reveal_map}

    tab_id = state.get("tab")
    seats: dict[str, str] = state.get("seats") or {}
    cleanup_resources(tab_id, seats)

    # Verify terminal removal via `hc ls --json` (do NOT treat query failure as closed=True!)
    ls_res = run_cmd(["hc", "ls", "--json"], timeout=6.0)
    if ls_res.returncode != 0:
        return {
            "closed": False,
            "tab_closed": False,
            "remaining_live": list(seats.values()),
            "error": (ls_res.stderr or ls_res.stdout or "hc ls verification failed").strip(),
            "reveal_map": reveal_map,
        }
    try:
        ls_data = json.loads(ls_res.stdout)
        live_addrs = {t.get("address") for t in (ls_data.get("terminals") or []) if t.get("state") == "live"}
    except Exception as exc:
        return {
            "closed": False,
            "tab_closed": False,
            "remaining_live": list(seats.values()),
            "error": f"hc ls JSON parse failed: {exc}",
            "reveal_map": reveal_map,
        }

    remaining = [addr for addr in seats.values() if addr in live_addrs]
    if remaining:
        for addr in remaining:
            run_cmd(["hc", "kill", addr], timeout=5.0)
            run_cmd(["hc", "rm", addr], timeout=5.0)
        ls_retry = run_cmd(["hc", "ls", "--json"], timeout=6.0)
        if ls_retry.returncode == 0:
            try:
                live2 = {t.get("address") for t in (json.loads(ls_retry.stdout).get("terminals") or []) if t.get("state") == "live"}
                remaining = [addr for addr in seats.values() if addr in live2]
            except Exception:
                pass

    tab_closed = True
    if tab_id and shutil.which("herdr-app"):
        tab_closed = False
        app_ls = run_cmd(["herdr-app", "ls"], timeout=4.0)
        if app_ls.returncode == 0:
            try:
                app_data = json.loads(app_ls.stdout)
                spaces = app_data if isinstance(app_data, list) else app_data.get("spaces", [])
                still_present = any(
                    tb.get("id") == tab_id for sp in spaces for tb in sp.get("tabs", [])
                )
                tab_closed = not still_present
            except Exception:
                tab_closed = False

    return {
        "closed": len(remaining) == 0 and tab_closed,
        "tab_closed": tab_closed,
        "remaining_live": remaining,
        "reveal_map": reveal_map,
    }


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="3-seat Flagship Summit controller")
    sub = p.add_subparsers(dest="subcmd", required=True)

    p_open = sub.add_parser("open", help="Open the 3-seat Summit Boardroom")
    p_open.add_argument("--cwd", default=None, help="Workspace directory")
    p_open.add_argument("--name", default="Summit", help="Herdr background tab title")
    p_open.add_argument("--host-terminal", default=None, help="Override HC_TERMINAL_ID")
    p_open.add_argument("--startup-timeout", type=float, default=40.0)

    p_round = sub.add_parser("round", help="Execute a summit round (reads JSON payload from stdin)")
    p_round.add_argument("--number", type=int, choices=(1, 2, 3), required=True)
    p_round.add_argument("--timeout", type=float, default=780.0)

    p_close = sub.add_parser("close", help="Close Summit tab and remove worker terminals")
    p_close.add_argument("--state-json", default=None, help="Optional inline state JSON (otherwise read from stdin)")

    p_trust = sub.add_parser("ensure-trust", help="Pre-register folder trust for an owned workspace directory")
    p_trust.add_argument("--cwd", default=None, help="Target workspace directory (defaults to current directory)")

    return p


def main() -> int:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except Exception:
                pass
    try:
        parser = build_parser()
        args = parser.parse_args()
        if args.subcmd == "open":
            out = cmd_open(args)
        elif args.subcmd == "round":
            out = cmd_round(args)
        elif args.subcmd == "close":
            out = cmd_close(args)
        elif args.subcmd == "ensure-trust":
            out = ensure_workspace_trust(os.path.abspath(args.cwd or os.getcwd()))
        else:
            out = {"ok": False, "error": f"Unknown command: {args.subcmd}"}
            sys.stdout.write(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
            return 2
        sys.stdout.write(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
        return 0
    except Exception as exc:
        sys.stdout.write(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2) + "\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
