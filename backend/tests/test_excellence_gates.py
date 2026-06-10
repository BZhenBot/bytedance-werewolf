import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def _load_checker():
    script_path = ROOT / "scripts" / "check_excellence.py"
    spec = importlib.util.spec_from_file_location("check_excellence", script_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_excellence_gate_config_weights_sum_to_100():
    config = json.loads((ROOT / "quality" / "excellence_gates.json").read_text(encoding="utf-8"))
    assert sum(category["weight"] for category in config["categories"]) == 100
    assert len(config["enterprise_dimensions"]) == 8
    assert "业务价值明确" in config["enterprise_dimensions"]
    assert "可持续演进" in config["enterprise_dimensions"]
    assert config["minimum_scores"]["ci"] >= 90
    assert config["minimum_scores"]["acceptance"] >= 95


def test_ci_excellence_gates_pass_static_baseline():
    checker = _load_checker()
    config = json.loads((ROOT / "quality" / "excellence_gates.json").read_text(encoding="utf-8"))
    report = checker.evaluate(config, "ci")
    assert report["score"] >= config["minimum_scores"]["ci"], report["failed"]
    assert report["failed_count"] == 0, report["failed"]


def test_real_llm_report_gate_requires_standard_demo(monkeypatch):
    checker = _load_checker()
    check = {
        "patterns": ["backend/reports/batch_*_metrics.json"],
        "min_count": 1,
        "min_total_tokens": 1,
        "min_game_count": 3,
        "min_success_count": 3,
        "required_max_days": 10,
        "required_max_workers": 1,
        "min_avg_llm_latency": 1,
    }
    old_report = {
        "experiment_config": {
            "use_real_llm": True,
            "model_name": "deepseek-v4-flash",
            "game_count": 3,
            "success_count": 3,
            "max_days": 3,
            "max_workers": 1,
        },
        "cost_metrics": {"total_tokens": 100, "avg_llm_latency": 1000},
    }
    standard_report = {
        "experiment_config": {
            "use_real_llm": True,
            "model_name": "deepseek-v4-flash",
            "game_count": 3,
            "success_count": 3,
            "max_days": 10,
            "max_workers": 1,
        },
        "cost_metrics": {"total_tokens": 100, "avg_llm_latency": 1000},
    }

    monkeypatch.setattr(
        checker,
        "_iter_json_reports",
        lambda patterns: iter([
            (ROOT / "backend/reports/batch_old_metrics.json", old_report),
            (ROOT / "backend/reports/batch_standard_metrics.json", standard_report),
        ]),
    )

    passed, detail = checker._check_real_llm_report(check)
    assert passed
    assert "max_days=10" in detail


def test_real_llm_report_gate_rejects_old_max_days(monkeypatch):
    checker = _load_checker()
    check = {
        "patterns": ["backend/reports/batch_*_metrics.json"],
        "min_count": 1,
        "min_total_tokens": 1,
        "min_game_count": 3,
        "min_success_count": 3,
        "required_max_days": 10,
        "required_max_workers": 1,
        "min_avg_llm_latency": 1,
    }
    old_report = {
        "experiment_config": {
            "use_real_llm": True,
            "model_name": "deepseek-v4-flash",
            "game_count": 3,
            "success_count": 3,
            "max_days": 3,
            "max_workers": 1,
        },
        "cost_metrics": {"total_tokens": 100, "avg_llm_latency": 1000},
    }

    monkeypatch.setattr(
        checker,
        "_iter_json_reports",
        lambda patterns: iter([(ROOT / "backend/reports/batch_old_metrics.json", old_report)]),
    )

    passed, detail = checker._check_real_llm_report(check)
    assert not passed
    assert "max_days!=10" in detail


def test_real_llm_report_gate_rejects_partial_success(monkeypatch):
    checker = _load_checker()
    check = {
        "patterns": ["backend/reports/batch_*_metrics.json"],
        "min_count": 1,
        "min_total_tokens": 1,
        "min_game_count": 3,
        "min_success_count": 3,
        "required_max_days": 10,
        "required_max_workers": 1,
        "min_avg_llm_latency": 1,
    }
    partial_report = {
        "experiment_config": {
            "use_real_llm": True,
            "model_name": "deepseek-v4-flash",
            "game_count": 3,
            "success_count": 1,
            "max_days": 10,
            "max_workers": 1,
        },
        "cost_metrics": {"total_tokens": 100, "avg_llm_latency": 1000},
    }

    monkeypatch.setattr(
        checker,
        "_iter_json_reports",
        lambda patterns: iter([(ROOT / "backend/reports/batch_partial_metrics.json", partial_report)]),
    )

    passed, detail = checker._check_real_llm_report(check)
    assert not passed
    assert "success_count<3" in detail


def test_real_llm_report_gate_requires_memory_target_coverage(monkeypatch):
    checker = _load_checker()
    check = {
        "patterns": ["backend/reports/batch_*_metrics.json"],
        "min_count": 1,
        "min_total_tokens": 1,
        "min_game_count": 17,
        "min_success_count": 17,
        "required_max_days": 10,
        "required_max_workers": 1,
        "min_avg_llm_latency": 1,
        "min_target_agent_games": 10,
        "min_scheduled_agent_games": 10,
        "require_agent_memory_target": True,
    }
    memory_report = {
        "experiment_config": {
            "use_real_llm": True,
            "model_name": "deepseek-v4-flash",
            "game_count": 17,
            "success_count": 17,
            "max_days": 10,
            "max_workers": 1,
            "target_agent_games": 10,
            "min_scheduled_agent_games": 10,
        },
        "agent_memory_target_met_by_schedule": True,
        "cost_metrics": {"total_tokens": 1000, "avg_llm_latency": 1000},
    }

    monkeypatch.setattr(
        checker,
        "_iter_json_reports",
        lambda patterns: iter([(ROOT / "backend/reports/batch_memory_metrics.json", memory_report)]),
    )

    passed, detail = checker._check_real_llm_report(check)
    assert passed
    assert "target_agent_games=10" in detail


def test_real_llm_report_gate_rejects_demo_as_memory_coverage(monkeypatch):
    checker = _load_checker()
    check = {
        "patterns": ["backend/reports/batch_*_metrics.json"],
        "min_count": 1,
        "min_total_tokens": 1,
        "min_game_count": 17,
        "min_success_count": 17,
        "required_max_days": 10,
        "required_max_workers": 1,
        "min_avg_llm_latency": 1,
        "min_target_agent_games": 10,
        "min_scheduled_agent_games": 10,
        "require_agent_memory_target": True,
    }
    demo_report = {
        "experiment_config": {
            "use_real_llm": True,
            "model_name": "deepseek-v4-flash",
            "game_count": 3,
            "success_count": 3,
            "max_days": 10,
            "max_workers": 1,
            "target_agent_games": 0,
            "min_scheduled_agent_games": 0,
        },
        "agent_memory_target_met_by_schedule": False,
        "cost_metrics": {"total_tokens": 1000, "avg_llm_latency": 1000},
    }

    monkeypatch.setattr(
        checker,
        "_iter_json_reports",
        lambda patterns: iter([(ROOT / "backend/reports/batch_demo_metrics.json", demo_report)]),
    )

    passed, detail = checker._check_real_llm_report(check)
    assert not passed
    assert "game_count<17" in detail
    assert "target_agent_games<10" in detail
    assert "agent_memory_target_met_by_schedule!=true" in detail


def test_real_llm_report_gate_accepts_fresh_timestamp(monkeypatch):
    checker = _load_checker()
    check = {
        "patterns": ["backend/reports/batch_*_metrics.json"],
        "min_count": 1,
        "min_total_tokens": 1,
        "min_game_count": 3,
        "min_success_count": 3,
        "required_max_days": 10,
        "required_max_workers": 1,
        "min_avg_llm_latency": 1,
        "max_report_age_days": 7,
    }
    report = {
        "experiment_config": {
            "use_real_llm": True,
            "model_name": "deepseek-v4-flash",
            "game_count": 3,
            "success_count": 3,
            "max_days": 10,
            "max_workers": 1,
            "timestamp": "20260603_165249",
        },
        "cost_metrics": {"total_tokens": 100, "avg_llm_latency": 1000},
    }

    monkeypatch.setattr(checker, "_utc_now", lambda: datetime(2026, 6, 4, tzinfo=timezone.utc))
    monkeypatch.setattr(
        checker,
        "_iter_json_reports",
        lambda patterns: iter([(ROOT / "backend/reports/batch_20260603_165249_metrics.json", report)]),
    )

    passed, detail = checker._check_real_llm_report(check)
    assert passed
    assert "timestamp=20260603_165249" in detail


def test_real_llm_report_gate_rejects_stale_timestamp(monkeypatch):
    checker = _load_checker()
    check = {
        "patterns": ["backend/reports/batch_*_metrics.json"],
        "min_count": 1,
        "min_total_tokens": 1,
        "min_game_count": 3,
        "min_success_count": 3,
        "required_max_days": 10,
        "required_max_workers": 1,
        "min_avg_llm_latency": 1,
        "max_report_age_days": 7,
    }
    report = {
        "experiment_config": {
            "use_real_llm": True,
            "model_name": "deepseek-v4-flash",
            "game_count": 3,
            "success_count": 3,
            "max_days": 10,
            "max_workers": 1,
            "timestamp": "20260501_120000",
        },
        "cost_metrics": {"total_tokens": 100, "avg_llm_latency": 1000},
    }

    monkeypatch.setattr(checker, "_utc_now", lambda: datetime(2026, 6, 4, tzinfo=timezone.utc))
    monkeypatch.setattr(
        checker,
        "_iter_json_reports",
        lambda patterns: iter([(ROOT / "backend/reports/batch_20260501_120000_metrics.json", report)]),
    )

    passed, detail = checker._check_real_llm_report(check)
    assert not passed
    assert "report_age>7d" in detail


def test_real_llm_report_gate_requires_latest_report(monkeypatch):
    checker = _load_checker()
    check = {
        "patterns": ["backend/reports/batch_*_metrics.json"],
        "min_count": 1,
        "min_total_tokens": 1,
        "min_game_count": 3,
        "min_success_count": 3,
        "required_max_days": 10,
        "required_max_workers": 1,
        "min_avg_llm_latency": 1,
        "max_report_age_days": 7,
        "required_failure_count": 0,
        "require_latest_report": True,
    }
    older_report = {
        "experiment_config": {
            "use_real_llm": True,
            "model_name": "deepseek-v4-flash",
            "game_count": 3,
            "success_count": 3,
            "max_days": 10,
            "max_workers": 1,
            "timestamp": "20260603_120000",
        },
        "failure_count": 0,
        "cost_metrics": {"total_tokens": 100, "avg_llm_latency": 1000},
    }
    latest_report = {
        "experiment_config": {
            "use_real_llm": True,
            "model_name": "deepseek-v4-flash",
            "game_count": 3,
            "success_count": 3,
            "max_days": 10,
            "max_workers": 1,
            "timestamp": "20260604_120000",
        },
        "failure_count": 1,
        "cost_metrics": {"total_tokens": 100, "avg_llm_latency": 1000},
    }

    monkeypatch.setattr(checker, "_utc_now", lambda: datetime(2026, 6, 5, tzinfo=timezone.utc))
    monkeypatch.setattr(
        checker,
        "_iter_json_reports",
        lambda patterns: iter([
            (ROOT / "backend/reports/batch_20260603_120000_metrics.json", older_report),
            (ROOT / "backend/reports/batch_20260604_120000_metrics.json", latest_report),
        ]),
    )

    passed, detail = checker._check_real_llm_report(check)
    assert not passed
    assert "batch_20260604_120000_metrics.json" in detail
    assert "failure_count!=0" in detail


def test_real_llm_report_gate_requires_info_leak_pass(monkeypatch):
    checker = _load_checker()
    check = {
        "patterns": ["backend/reports/batch_*_metrics.json"],
        "min_count": 1,
        "min_total_tokens": 1,
        "min_game_count": 3,
        "min_success_count": 3,
        "required_max_days": 10,
        "required_max_workers": 1,
        "min_avg_llm_latency": 1,
        "require_info_leak_check_passed": True,
    }
    report = {
        "experiment_config": {
            "use_real_llm": True,
            "model_name": "deepseek-v4-flash",
            "game_count": 3,
            "success_count": 3,
            "max_days": 10,
            "max_workers": 1,
        },
        "info_leak_check_passed": True,
        "cost_metrics": {"total_tokens": 100, "avg_llm_latency": 1000},
    }

    monkeypatch.setattr(
        checker,
        "_iter_json_reports",
        lambda patterns: iter([(ROOT / "backend/reports/batch_clean_metrics.json", report)]),
    )

    passed, detail = checker._check_real_llm_report(check)
    assert passed
    assert "batch_clean_metrics.json" in detail


def test_real_llm_report_gate_rejects_info_leak(monkeypatch):
    checker = _load_checker()
    check = {
        "patterns": ["backend/reports/batch_*_metrics.json"],
        "min_count": 1,
        "min_total_tokens": 1,
        "min_game_count": 3,
        "min_success_count": 3,
        "required_max_days": 10,
        "required_max_workers": 1,
        "min_avg_llm_latency": 1,
        "require_info_leak_check_passed": True,
    }
    report = {
        "experiment_config": {
            "use_real_llm": True,
            "model_name": "deepseek-v4-flash",
            "game_count": 3,
            "success_count": 3,
            "max_days": 10,
            "max_workers": 1,
        },
        "governance_metrics": {
            "private_info_leak_count": 2,
            "info_leak_check_passed": False,
        },
        "cost_metrics": {"total_tokens": 100, "avg_llm_latency": 1000},
    }

    monkeypatch.setattr(
        checker,
        "_iter_json_reports",
        lambda patterns: iter([(ROOT / "backend/reports/batch_leaky_metrics.json", report)]),
    )

    passed, detail = checker._check_real_llm_report(check)
    assert not passed
    assert "info_leak_check_passed!=true (2 leaks)" in detail


def test_real_llm_report_gate_requires_runtime_ready(monkeypatch):
    checker = _load_checker()
    check = {
        "patterns": ["backend/reports/batch_*_metrics.json"],
        "min_count": 1,
        "min_total_tokens": 1,
        "min_game_count": 3,
        "min_success_count": 3,
        "required_max_days": 10,
        "required_max_workers": 1,
        "min_avg_llm_latency": 1,
        "require_real_llm_runtime_ready": True,
    }
    report = {
        "experiment_config": {
            "use_real_llm": True,
            "model_name": "deepseek-v4-flash",
            "game_count": 3,
            "success_count": 3,
            "max_days": 10,
            "max_workers": 1,
        },
        "real_llm_runtime": {
            "ready_for_real_llm": False,
            "api_key_configured": True,
            "fail_fast_enforced": True,
        },
        "cost_metrics": {"total_tokens": 100, "avg_llm_latency": 1000},
    }

    monkeypatch.setattr(
        checker,
        "_iter_json_reports",
        lambda patterns: iter([(ROOT / "backend/reports/batch_runtime_not_ready_metrics.json", report)]),
    )

    passed, detail = checker._check_real_llm_report(check)
    assert not passed
    assert "real_llm_runtime.ready_for_real_llm!=true" in detail


def test_real_llm_report_gate_accepts_runtime_ready(monkeypatch):
    checker = _load_checker()
    check = {
        "patterns": ["backend/reports/batch_*_metrics.json"],
        "min_count": 1,
        "min_total_tokens": 1,
        "min_game_count": 3,
        "min_success_count": 3,
        "required_max_days": 10,
        "required_max_workers": 1,
        "min_avg_llm_latency": 1,
        "require_real_llm_runtime_ready": True,
    }
    report = {
        "experiment_config": {
            "use_real_llm": True,
            "model_name": "deepseek-v4-flash",
            "game_count": 3,
            "success_count": 3,
            "max_days": 10,
            "max_workers": 1,
        },
        "real_llm_runtime": {
            "ready_for_real_llm": True,
            "api_key_configured": True,
            "fail_fast_enforced": True,
        },
        "cost_metrics": {"total_tokens": 100, "avg_llm_latency": 1000},
    }

    monkeypatch.setattr(
        checker,
        "_iter_json_reports",
        lambda patterns: iter([(ROOT / "backend/reports/batch_runtime_ready_metrics.json", report)]),
    )

    passed, detail = checker._check_real_llm_report(check)
    assert passed
    assert "batch_runtime_ready_metrics.json" in detail
