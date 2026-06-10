#!/usr/bin/env python3
"""Evaluate enterprise/excellence gates without calling external services."""

from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


ROOT = Path(__file__).resolve().parents[1]


@dataclass
class CheckResult:
    category_id: str
    check_id: str
    description: str
    passed: bool
    detail: str
    score: float = 0.0


def _read_text(relative_path: str) -> str:
    path = ROOT / relative_path
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def _path_exists(relative_path: str) -> bool:
    return (ROOT / relative_path).exists()


def _glob_paths(pattern: str) -> List[Path]:
    return [Path(item) for item in glob.glob(str(ROOT / pattern))]


def _active_for_mode(check: Dict[str, Any], mode: str) -> bool:
    modes = check.get("modes")
    return not modes or mode in modes


def _check_contains_all(check: Dict[str, Any]) -> tuple[bool, str]:
    text = _read_text(check["path"])
    missing = [token for token in check.get("tokens", []) if token not in text]
    if not text:
        return False, f"missing file: {check['path']}"
    if missing:
        return False, f"missing tokens: {', '.join(missing)}"
    return True, "all required tokens found"


def _check_contains_any(check: Dict[str, Any]) -> tuple[bool, str]:
    text = _read_text(check["path"])
    if not text:
        return False, f"missing file: {check['path']}"
    tokens = check.get("tokens", [])
    if any(token in text for token in tokens):
        return True, "at least one token found"
    return False, f"none of tokens found: {', '.join(tokens)}"


def _check_glob_min_count(check: Dict[str, Any]) -> tuple[bool, str]:
    paths = _glob_paths(check["pattern"])
    minimum = int(check.get("min", 1))
    if len(paths) >= minimum:
        return True, f"{len(paths)} files matched"
    return False, f"{len(paths)} files matched; expected >= {minimum}"


def _iter_json_reports(patterns: Iterable[str]) -> Iterable[tuple[Path, Dict[str, Any]]]:
    seen: set[Path] = set()
    for pattern in patterns:
        for path in _glob_paths(pattern):
            if path in seen:
                continue
            seen.add(path)
            try:
                yield path, json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_report_timestamp(path: Path, data: Dict[str, Any]) -> Optional[datetime]:
    config = data.get("experiment_config") or {}
    candidates = [
        data.get("generated_at"),
        data.get("timestamp"),
        config.get("timestamp"),
    ]
    filename_match = re.search(r"batch_(\d{8}_\d{6})", path.name)
    if filename_match:
        candidates.append(filename_match.group(1))

    for value in candidates:
        if not value:
            continue
        text = str(value).strip()
        for fmt in ("%Y%m%d_%H%M%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
            try:
                return datetime.strptime(text[:19] if "%Y-%m-%d" in fmt else text, fmt).replace(tzinfo=timezone.utc)
            except ValueError:
                pass
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def _check_real_llm_report(check: Dict[str, Any]) -> tuple[bool, str]:
    min_count = int(check.get("min_count", 1))
    min_total_tokens = int(check.get("min_total_tokens", 1))
    min_game_count = int(check.get("min_game_count", 1))
    min_success_count = int(check.get("min_success_count", min_game_count))
    required_max_days = check.get("required_max_days")
    required_max_workers = check.get("required_max_workers")
    min_avg_llm_latency = float(check.get("min_avg_llm_latency", 0))
    min_target_agent_games = int(check.get("min_target_agent_games", 0))
    min_scheduled_agent_games = int(check.get("min_scheduled_agent_games", 0))
    require_agent_memory_target = bool(check.get("require_agent_memory_target", False))
    require_info_leak_check_passed = bool(check.get("require_info_leak_check_passed", False))
    require_real_llm_runtime_ready = bool(check.get("require_real_llm_runtime_ready", False))
    require_latest_report = bool(check.get("require_latest_report", False))
    required_failure_count = check.get("required_failure_count")
    max_report_age_days = int(check.get("max_report_age_days", 0))
    real_candidates = []
    matches = []
    rejected = []
    for path, data in _iter_json_reports(check.get("patterns", [])):
        config = data.get("experiment_config") or {}
        cost = data.get("cost_metrics") or {}
        total_tokens = int(cost.get("total_tokens") or data.get("total_tokens") or 0)
        game_count = int(config.get("game_count") or data.get("game_count") or 0)
        success_count = int(config.get("success_count") or data.get("success_count") or data.get("completed_game_count") or 0)
        max_days = config.get("max_days") or data.get("max_days")
        max_workers = config.get("max_workers") or data.get("max_workers")
        avg_llm_latency = float(cost.get("avg_llm_latency") or data.get("avg_llm_latency") or 0)
        model_name = config.get("model_name") or data.get("model_name")
        use_real_llm = config.get("use_real_llm") if "use_real_llm" in config else data.get("use_real_llm")
        target_agent_games = int(config.get("target_agent_games") or data.get("target_agent_games") or 0)
        scheduled_agent_games = int(config.get("min_scheduled_agent_games") or data.get("min_scheduled_agent_games") or 0)
        agent_memory_target_met = data.get("agent_memory_target_met_by_schedule")
        governance = data.get("governance_metrics") or {}
        real_llm_runtime = data.get("real_llm_runtime") or {}
        failure_count = data.get("failure_count")
        if failure_count is None:
            failure_count = config.get("failure_count")
        info_leak_check_passed = (
            data.get("info_leak_check_passed")
            if "info_leak_check_passed" in data
            else governance.get("info_leak_check_passed")
        )
        report_timestamp = _parse_report_timestamp(path, data)

        failures = []
        if use_real_llm is not True:
            failures.append("use_real_llm!=true")
        if require_real_llm_runtime_ready:
            if real_llm_runtime.get("ready_for_real_llm") is not True:
                failures.append("real_llm_runtime.ready_for_real_llm!=true")
            if real_llm_runtime.get("api_key_configured") is not True:
                failures.append("real_llm_runtime.api_key_configured!=true")
            if real_llm_runtime.get("fail_fast_enforced") is not True:
                failures.append("real_llm_runtime.fail_fast_enforced!=true")
        if not model_name:
            failures.append("model_name missing")
        if total_tokens < min_total_tokens:
            failures.append(f"total_tokens<{min_total_tokens}")
        if game_count < min_game_count:
            failures.append(f"game_count<{min_game_count}")
        if success_count < min_success_count:
            failures.append(f"success_count<{min_success_count}")
        if required_max_days is not None and int(max_days or 0) != int(required_max_days):
            failures.append(f"max_days!={required_max_days}")
        if required_max_workers is not None and int(max_workers or 0) != int(required_max_workers):
            failures.append(f"max_workers!={required_max_workers}")
        if avg_llm_latency < min_avg_llm_latency:
            failures.append(f"avg_llm_latency<{min_avg_llm_latency:g}")
        if min_target_agent_games and target_agent_games < min_target_agent_games:
            failures.append(f"target_agent_games<{min_target_agent_games}")
        if min_scheduled_agent_games and scheduled_agent_games < min_scheduled_agent_games:
            failures.append(f"min_scheduled_agent_games<{min_scheduled_agent_games}")
        if require_agent_memory_target and agent_memory_target_met is not True:
            failures.append("agent_memory_target_met_by_schedule!=true")
        if required_failure_count is not None:
            if failure_count is None:
                failures.append("failure_count missing")
            elif int(failure_count) != int(required_failure_count):
                failures.append(f"failure_count!={int(required_failure_count)}")
        if require_info_leak_check_passed and info_leak_check_passed is not True:
            private_leak_count = governance.get("private_info_leak_count", data.get("private_info_leak_count"))
            suffix = f" ({private_leak_count} leaks)" if private_leak_count is not None else ""
            failures.append(f"info_leak_check_passed!=true{suffix}")
        if max_report_age_days:
            if report_timestamp is None:
                failures.append("report_timestamp missing")
            else:
                age_seconds = (_utc_now() - report_timestamp).total_seconds()
                max_age_seconds = max_report_age_days * 24 * 60 * 60
                if age_seconds < -300:
                    failures.append("report_timestamp is in the future")
                elif age_seconds > max_age_seconds:
                    failures.append(f"report_age>{max_report_age_days}d")

        if use_real_llm is True:
            real_candidates.append({
                "path": path.relative_to(ROOT),
                "model": model_name,
                "tokens": total_tokens,
                "games": game_count,
                "success": success_count,
                "max_days": max_days,
                "target_agent_games": target_agent_games,
                "timestamp": report_timestamp,
                "passed": not failures,
                "failures": failures,
            })

        if not failures:
            matches.append((path.relative_to(ROOT), model_name, total_tokens, game_count, success_count, max_days, target_agent_games, report_timestamp))
        elif use_real_llm is True:
            rejected.append(f"{path.relative_to(ROOT)} ({', '.join(failures)})")

    if require_latest_report:
        if not real_candidates:
            return False, f"0 real LLM reports matched; expected >= {min_count}"
        latest_candidate = max(
            real_candidates,
            key=lambda item: (
                item["timestamp"] or datetime.min.replace(tzinfo=timezone.utc),
                str(item["path"]),
            ),
        )
        if not latest_candidate["passed"]:
            return False, f"latest real LLM report {latest_candidate['path']} rejected ({', '.join(latest_candidate['failures'])})"
        if len(matches) < min_count:
            return False, f"{len(matches)} real LLM reports matched; expected >= {min_count}"
        detail = (
            f"latest={latest_candidate['path']} model={latest_candidate['model']} games={latest_candidate['games']} "
            f"success={latest_candidate['success']} max_days={latest_candidate['max_days']} "
            f"target_agent_games={latest_candidate['target_agent_games']} tokens={latest_candidate['tokens']} "
            f"timestamp={latest_candidate['timestamp'].strftime('%Y%m%d_%H%M%S') if latest_candidate['timestamp'] else 'unknown'}"
        )
        return True, detail

    if len(matches) >= min_count:
        detail = "; ".join(
            f"{path} model={model} games={games} success={success} max_days={max_days} target_agent_games={target_agent_games} tokens={tokens} timestamp={timestamp.strftime('%Y%m%d_%H%M%S') if timestamp else 'unknown'}"
            for path, model, tokens, games, success, max_days, target_agent_games, timestamp in matches[:3]
        )
        return True, detail
    rejection_detail = f"; rejected: {'; '.join(rejected[:3])}" if rejected else ""
    return False, f"{len(matches)} real LLM reports matched; expected >= {min_count}{rejection_detail}"


CHECKERS = {
    "path_exists": lambda check: (
        _path_exists(check["path"]),
        "file exists" if _path_exists(check["path"]) else f"missing file: {check['path']}",
    ),
    "contains_all": _check_contains_all,
    "contains_any": _check_contains_any,
    "glob_min_count": _check_glob_min_count,
    "real_llm_report": _check_real_llm_report,
}


def evaluate(config: Dict[str, Any], mode: str) -> Dict[str, Any]:
    category_reports = []
    total_score = 0.0
    total_weight = 0.0
    all_results: List[CheckResult] = []

    for category in config.get("categories", []):
        checks = [check for check in category.get("checks", []) if _active_for_mode(check, mode)]
        weight = float(category.get("weight", 0))
        total_weight += weight
        passed_count = 0
        category_results: List[CheckResult] = []

        for check in checks:
            checker = CHECKERS.get(check.get("type"))
            if not checker:
                passed, detail = False, f"unknown check type: {check.get('type')}"
            else:
                passed, detail = checker(check)
            if passed:
                passed_count += 1
            result = CheckResult(
                category_id=category["id"],
                check_id=check["id"],
                description=check.get("description", ""),
                passed=passed,
                detail=detail,
            )
            category_results.append(result)
            all_results.append(result)

        ratio = passed_count / len(checks) if checks else 1.0
        category_score = round(weight * ratio, 2)
        total_score += category_score
        for result in category_results:
            result.score = round(weight / len(checks), 2) if checks and result.passed else 0.0

        category_reports.append({
            "id": category["id"],
            "name": category.get("name", category["id"]),
            "weight": weight,
            "score": category_score,
            "passed": passed_count,
            "total": len(checks),
            "checks": [asdict(result) for result in category_results],
        })

    normalized_score = round(total_score * 100 / total_weight, 2) if total_weight else 0.0
    levels = config.get("levels", {})
    level = "below_baseline"
    for name, threshold in sorted(levels.items(), key=lambda item: item[1]):
        if normalized_score >= threshold:
            level = name

    failed = [asdict(result) for result in all_results if not result.passed]
    return {
        "version": config.get("version"),
        "mode": mode,
        "score": normalized_score,
        "level": level,
        "failed_count": len(failed),
        "failed": failed,
        "categories": category_reports,
    }


def _print_report(report: Dict[str, Any], minimum_score: float) -> None:
    print(f"Excellence score: {report['score']:.2f} / 100")
    print(f"Level: {report['level']}  Mode: {report['mode']}  Minimum: {minimum_score:.2f}")
    print("")
    for category in report["categories"]:
        print(f"- {category['name']}: {category['score']:.2f}/{category['weight']:.0f} ({category['passed']}/{category['total']})")
        for check in category["checks"]:
            mark = "PASS" if check["passed"] else "FAIL"
            print(f"  [{mark}] {check['check_id']} - {check['detail']}")
    if report["failed"]:
        print("")
        print("Failed checks:")
        for item in report["failed"]:
            print(f"- {item['category_id']}.{item['check_id']}: {item['detail']}")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Check Werewolf Arena excellence gates.")
    parser.add_argument("--config", default="quality/excellence_gates.json")
    parser.add_argument("--mode", choices=["ci", "acceptance"], default="ci")
    parser.add_argument("--minimum-score", type=float, default=None)
    parser.add_argument("--output", default="")
    args = parser.parse_args(argv)

    config_path = ROOT / args.config
    config = json.loads(config_path.read_text(encoding="utf-8"))
    report = evaluate(config, args.mode)
    minimum_score = args.minimum_score
    if minimum_score is None:
        minimum_score = float(config.get("minimum_scores", {}).get(args.mode, 90))

    _print_report(report, minimum_score)
    if args.output:
        output_path = ROOT / args.output
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    return 0 if report["score"] >= minimum_score and report["failed_count"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
