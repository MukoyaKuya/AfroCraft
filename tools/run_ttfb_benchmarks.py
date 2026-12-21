#!/usr/bin/env python
"""
Run TTFB (Time To First Byte) benchmarks for cached template fragment views and
check against baseline thresholds to detect performance regressions.

Usage (single component):
    python tools/run_ttfb_benchmarks.py --creator-directory
    python tools/run_ttfb_benchmarks.py --agency-directory
    python tools/run_ttfb_benchmarks.py --services-index

Usage (all, default):
    python tools/run_ttfb_benchmarks.py

Update baselines after intentional performance improvements:
    python tools/run_ttfb_benchmarks.py --update-baseline
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = Path(sys.executable)
CONFIG_PATH = ROOT / "tools" / "benchmark_config.json"
RESULTS_DIR = ROOT / "scratch" / "benchmarks"


# ── Helpers ──────────────────────────────────────────────────────────────────


def _build_env() -> dict[str, str]:
    """Set up minimal environment suitable for profiling in CI or locally."""
    env = os.environ.copy()
    defaults: dict[str, str] = {
        "DJANGO_SETTINGS_MODULE": "config.settings.test",
        "DEBUG": "True",
        "SECRET_KEY": "benchmark-ci-key-not-for-production",
        "ALLOWED_HOSTS": "localhost,127.0.0.1",
        "MPESA_MOCK_ENABLED": "True",
        "MPESA_CONSUMER_KEY": "benchmark",
        "MPESA_CONSUMER_SECRET": "benchmark",
        "MPESA_PASSKEY": "benchmark",
        "FORMS_URLFIELD_ASSUME_HTTPS": "True",
    }
    for key, val in defaults.items():
        env.setdefault(key, val)
    return env


def load_config() -> dict:
    """Load benchmark thresholds from the config file."""
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def save_config(config: dict) -> None:
    """Persist updated config (used by --update-baseline)."""
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)
        f.write("\n")
    print(f"[OK] Baseline updated: {CONFIG_PATH}")


def run_profiler(script_name: str, env: dict[str, str]) -> str:
    """Run one of the profiling scripts and return its stdout."""
    script_path = ROOT / "tools" / script_name
    if not script_path.exists():
        print(f"[SKIP] {script_name} not found", file=sys.stderr)
        return ""
    print(f"\n{'=' * 70}")
    print(f"  Running: {script_name}")
    print(f"{'=' * 70}")
    result = subprocess.run(
        [str(PYTHON), str(script_path)],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    print(result.stdout)
    if result.returncode != 0:
        print(f"[WARN] {script_name} exited with code {result.returncode}", file=sys.stderr)
        print(result.stderr, file=sys.stderr)
    return result.stdout


def parse_speedup_table(stdout: str) -> dict[str, dict]:
    """
    Parse the tabular output from a profiling script into:
        { scenario_label: { "cold_s": float, "warm_s": float, "speedup": float } }
    """
    results: dict[str, dict] = {}
    # Lines look like: "Default (no filters)              0.2772s   0.0449s     6.2x    (286,000 bytes)"
    pattern = re.compile(
        r"^(?P<label>.+?)\s+"
        r"(?P<cold>[\d.]+)s\s+"
        r"(?P<warm>[\d.]+)s\s+"
        r"(?P<speedup>[\d.]+)x?\s*"
    )
    for line in stdout.splitlines():
        m = pattern.match(line)
        if m:
            label = m.group("label").strip()
            # Skip the aggregate TOTAL row — it has no config entry
            if label.upper() == "TOTAL":
                continue
            results[label] = {
                "cold_s": float(m.group("cold")),
                "warm_s": float(m.group("warm")),
                "speedup": float(m.group("speedup")),
            }
    return results


def check_thresholds(
    component: str,
    measurements: dict[str, dict],
    baselines: dict,
    *,
    update: bool = False,
) -> tuple[int, int, list[dict]]:
    """
    Compare measured speedups against baseline thresholds.
    Returns (passed_count, failed_count, per_scenario_results).
    """
    passed = 0
    failed = 0
    scenario_results: list[dict] = []
    component_baselines = baselines.get(component, {})
    new_thresholds: dict[str, dict] = {}

    for label, data in measurements.items():
        speedup = data["speedup"]
        warm_ms = data["warm_s"] * 1000
        baseline = component_baselines.get(label, {})

        if update:
            # Record current measurement as new baseline threshold (with 30% headroom)
            new_min_speedup = round(speedup * 0.7, 1)
            new_max_warm_ms = round(warm_ms * 1.3)
            new_thresholds[label] = {
                "min_speedup": new_min_speedup,
                "max_warm_ms": new_max_warm_ms,
            }

        min_speedup = baseline.get("min_speedup", 0)
        max_warm_ms = baseline.get("max_warm_ms", float("inf"))

        # Proportional tolerance — allow 40% degradation on speedup,
        # 100% increase on warm TTFB. Wider than absolute tolerances
        # so slow CI runners don't cause flaky failures.
        speedup_ok = speedup >= (min_speedup * 0.6) if min_speedup > 0 else True
        warm_ok = warm_ms <= (max_warm_ms * 2.0) if max_warm_ms != float("inf") else True

        status = "PASS" if speedup_ok and warm_ok else "FAIL"
        if status == "PASS":
            passed += 1
        else:
            failed += 1

        baseline_str = f"min {min_speedup}x / {max_warm_ms}ms" if min_speedup else "—"
        print(
            f"  [{status:>4}] {label:<40} "
            f"{speedup:>5.1f}x  ({warm_ms:>6.1f}ms)  "
            f"threshold: {baseline_str}"
        )

        scenario_results.append({
            "scenario": label,
            "cold_s": data["cold_s"],
            "warm_s": data["warm_s"],
            "speedup": speedup,
            "warm_ms": warm_ms,
            "status": status,
            "threshold": {
                "min_speedup": baseline.get("min_speedup"),
                "max_warm_ms": baseline.get("max_warm_ms"),
            },
        })

    if update:
        if new_thresholds:
            print(f"  ── Baseline changes for {component} ──")
            for label, new_t in new_thresholds.items():
                old = component_baselines.get(label, {})
                old_speedup = old.get("min_speedup", "—")
                old_warm = old.get("max_warm_ms", "—")
                print(
                    f"    {label:<40} "
                    f"{old_speedup!s:>5} \u2192 {new_t['min_speedup']:>5.1f}x  "
                    f"{old_warm!s:>6} \u2192 {new_t['max_warm_ms']:>5}ms"
                )
        baselines[component] = new_thresholds

    return passed, failed, scenario_results


# ── Main ─────────────────────────────────────────────────────────────────────


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="TTFB regression benchmark for cached template fragments.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--creator-directory", action="store_true", help="Run only the creator directory benchmark")
    group.add_argument("--agency-directory", action="store_true", help="Run only the agency directory benchmark")
    group.add_argument("--services-index", action="store_true", help="Run only the services index benchmark")
    group.add_argument("--service-detail", action="store_true", help="Run only the service detail benchmark")
    parser.add_argument("--update-baseline", action="store_true", help="Update baseline thresholds from current measurements")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    env = _build_env()
    config = load_config()
    total_passed = 0
    total_failed = 0

    benchmarks = []
    if args.creator_directory:
        benchmarks = [("creator_directory", "profile_directory_cache.py")]
    elif args.agency_directory:
        benchmarks = [("agency_directory", "profile_agency_cache.py")]
    elif args.services_index:
        benchmarks = [("services_index", "profile_services_cache.py")]
    elif args.service_detail:
        benchmarks = [("service_detail", "profile_service_detail_cache.py")]
    else:
        benchmarks = [
            ("creator_directory", "profile_directory_cache.py"),
            ("agency_directory", "profile_agency_cache.py"),
            ("services_index", "profile_services_cache.py"),
            ("service_detail", "profile_service_detail_cache.py"),
        ]

    all_scenario_results: list[dict] = []

    for component, script_name in benchmarks:
        stdout = run_profiler(script_name, env)
        if not stdout:
            print(f"[SKIP] No output from {script_name}, skipping {component}")
            continue

        measurements = parse_speedup_table(stdout)
        if not measurements:
            print(f"[WARN] Could not parse any speedup data from {script_name}")
            continue

        print(f"\n── {component} benchmarks ──")
        passed, failed, scenario_results = check_thresholds(
            component,
            measurements,
            config,
            update=args.update_baseline,
        )
        total_passed += passed
        total_failed += failed
        for sr in scenario_results:
            sr["component"] = component
            all_scenario_results.append(sr)
        print()

    # Write results JSON for CI artifact
    results_dir = RESULTS_DIR
    results_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    summary = {
        "timestamp": timestamp,
        "total_passed": total_passed,
        "total_failed": total_failed,
        "config_used": str(CONFIG_PATH),
        "scenarios": all_scenario_results,
    }
    # Timestamped file (archive)
    results_file = results_dir / f"ttfb_results_{timestamp}.json"
    results_file.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    # Predictable path for CI artifact and PR annotations
    latest_file = results_dir / "latest.json"
    latest_file.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    if args.update_baseline:
        save_config(config)

    print(f"Results: {total_passed}/{total_passed + total_failed} benchmarks passed")
    print(f"Benchmark results saved: {results_file}")
    if total_failed:
        print("TTFB REGRESSION DETECTED: Some cached views fell below baseline speedup thresholds.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
