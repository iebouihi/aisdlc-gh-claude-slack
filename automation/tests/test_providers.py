"""Model providers for the Claude Code agents (config `providers`, per-agent `provider`).

Run: python -m automation.tests.test_providers
"""
import json
import tempfile
from pathlib import Path

from automation.refinement import config, usage
from automation.refinement.design import Design
from automation.tests.test_refinement import make_cfg


def design(cfg):
    return Design(cfg, None, None, log=lambda *_: None)


def test_developer_runs_through_openrouter_by_default():
    cfg = make_cfg()
    out = design(cfg).agent_args(cfg["delivery"])
    assert out["provider"] == "openrouter" and out["base_url"] == "https://openrouter.ai/api"
    assert out["secret"] == "OPENROUTER_API_KEY"
    assert "--agent developer --model anthropic/claude-sonnet-5.5 " in out["claude_args"]


def test_other_agents_stay_on_the_claude_api():
    cfg = make_cfg()
    d = design(cfg)
    for conf in (cfg["design"], cfg["testing"], cfg["bugs"]["investigator"]):
        out = d.agent_args(conf)
        assert (out["provider"], out["secret"]) == ("anthropic", "ANTHROPIC_API_KEY")
        assert out["base_url"] == "https://api.anthropic.com" and f"--model {conf['model']} " in out["claude_args"]


def test_claude_mentions_on_developer_prs_use_the_developer_provider():
    cfg = make_cfg()
    assert design(cfg).agent_for_branch("dev/issue-7")["provider"] == "openrouter"
    assert design(cfg).agent_for_branch("design/issue-7")["provider"] == "anthropic"


def test_repo_variables_switch_provider_and_model():
    cfg = config.load(env={"DEV_PROVIDER": "anthropic", "DEV_CLAUDE_MODEL": "claude-opus-5-5"})
    out = design(cfg).agent_args(cfg["delivery"])
    assert out["provider"] == "anthropic" and "--model claude-opus-5-5 " in out["claude_args"]
    cfg = config.load(env={"DEV_OPENROUTER_MODEL": "anthropic/claude-opus-5.5"})
    assert "--model anthropic/claude-opus-5.5 " in design(cfg).agent_args(cfg["delivery"])["claude_args"]


def test_unknown_provider_is_refused():
    cfg = make_cfg()
    try:
        design(cfg).agent_args({**cfg["delivery"], "provider": "nope"})
    except ValueError as e:
        assert "nope" in str(e)
    else:
        raise AssertionError("unknown provider accepted")


def test_every_agent_workflow_takes_key_and_endpoint_from_the_provider():
    for name in ("dev-agent", "bug-flow", "design-agent", "test-agent", "claude"):
        text = (config.ROOT / ".github" / "workflows" / f"{name}.yml").read_text()
        assert "secrets.ANTHROPIC_API_KEY" not in text, name
        assert "anthropic_api_key: ${{ secrets[steps." in text and "ANTHROPIC_BASE_URL: ${{ steps." in text, name


def test_gateway_runs_without_a_reported_cost_are_priced_from_config():
    cfg = make_cfg()
    path = Path(tempfile.mkdtemp()) / "execution.json"
    path.write_text(json.dumps([{"type": "result", "total_cost_usd": 0, "modelUsage": {
        "anthropic/claude-sonnet-5.5": {"inputTokens": 1_000_000, "outputTokens": 100_000, "costUSD": 0}}}]))
    [row] = usage.from_execution_file(path, "development", "implement", cfg["usage"]["prices"])
    assert abs(row.cost_usd - 3.0) < 1e-9  # $2 input + $1 output


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("ok ", name)
    print(f"\nAll {len(tests)} tests passed.")
