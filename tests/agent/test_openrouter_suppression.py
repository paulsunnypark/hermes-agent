from unittest.mock import MagicMock, patch

from agent.auxiliary_client import _try_openrouter


class TestOpenRouterSuppressedEnvSource:
    """`hermes auth remove` on an env-seeded credential records a suppression
    marker rather than editing the user's shell. The credential pool honours
    it; the auxiliary client's env fallback must too, or removing the key
    only stops the pool from seeding it and the fallback picks it right back
    up on the very next auxiliary call.
    """

    def test_suppressed_env_key_is_not_used(self, monkeypatch):
        monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-removed")
        with patch("agent.auxiliary_client._select_pool_entry", return_value=(True, None)), \
             patch("hermes_cli.auth.is_source_suppressed", return_value=True), \
             patch("agent.auxiliary_client.OpenAI") as mock_openai:
            client, model = _try_openrouter()

        assert client is None
        assert model is None
        mock_openai.assert_not_called()

    def test_explicit_key_still_wins_over_suppression(self, monkeypatch):
        """A caller passing a key names the credential to use; the marker only
        governs the ambient env var."""
        monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
        with patch("agent.auxiliary_client._select_pool_entry", return_value=(False, None)), \
             patch("hermes_cli.auth.is_source_suppressed", return_value=True), \
             patch("agent.auxiliary_client.OpenAI") as mock_openai:
            mock_client = MagicMock(name="openrouter_client")
            mock_openai.return_value = mock_client

            client, _model = _try_openrouter(explicit_api_key="sk-or-explicit")

        assert client is mock_client
        assert mock_openai.call_args.kwargs["api_key"] == "sk-or-explicit"

    def test_unsuppressed_env_key_still_used(self, monkeypatch):
        """Guard against the gate swallowing the normal path."""
        monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-live")
        with patch("agent.auxiliary_client._select_pool_entry", return_value=(True, None)), \
             patch("hermes_cli.auth.is_source_suppressed", return_value=False), \
             patch("agent.auxiliary_client.OpenAI") as mock_openai:
            mock_openai.return_value = MagicMock(name="openrouter_client")

            client, _model = _try_openrouter()

        assert client is not None
        assert mock_openai.call_args.kwargs["api_key"] == "sk-or-live"

    def test_diagnostic_distinguishes_suppressed_from_unset(self, monkeypatch):
        """"not set" would send the user hunting for a shell problem that is
        not there — the var is still exported."""
        from agent.auxiliary_client import _describe_openrouter_unavailable

        monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-removed")
        with patch("agent.auxiliary_client._select_pool_entry", return_value=(False, None)), \
             patch("hermes_cli.auth.is_source_suppressed", return_value=True):
            reason = _describe_openrouter_unavailable()

        assert "hermes auth remove" in reason
        assert "not set" not in reason
