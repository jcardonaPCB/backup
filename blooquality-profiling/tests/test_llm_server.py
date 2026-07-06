"""
Tests para el modo LLM_SERVER_URL: inferencia via pod llama-server remoto.

No requieren GCS, modelo local ni llama-cpp-python instalado.
Cubre:
  - download_model_from_gcs() devuelve "" cuando LLM_SERVER_URL está activo
  - load_model("") devuelve None en modo servidor
  - _call_llm_server() hace POST correcto a /v1/chat/completions
  - run_inference(None, ...) enruta al servidor HTTP
  - parse_args() de analyze.py: sólo requiere run_id, source_id, tenant
  - main() de analyze.py: flujo completo con LLM_SERVER_URL
"""

import json
import sys
from io import BytesIO
from unittest.mock import MagicMock, patch

import pytest


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _fake_openai_response(content: str = '{"rule_suggestions":[],"findings":[],"overall_summary":"ok"}'):
    """Devuelve un dict con la forma de la respuesta OpenAI de llama-server."""
    return {
        "choices": [{"message": {"role": "assistant", "content": content}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5},
    }


def _fake_analysis():
    return {
        "rule_suggestions": [], "findings": [],
        "suggested_sodacl": "", "overall_summary": "ok",
        "model_used": "llama-server", "prompt_tokens": 10,
        "completion_tokens": 5, "analysis_duration": 0.1,
    }


def _fake_profiling_rows():
    return [{
        "column_name": "id", "data_type": "bigint",
        "null_count": 0, "null_rate": 0.0, "distinct_count": 10,
        "min_value": "1", "max_value": "10",
        "mean": 5.0, "q1": 2.0, "q3": 8.0, "outlier_count": 0,
        "dama_completeness": 1.0, "dama_uniqueness": 1.0,
        "dama_validity": 1.0, "dama_timeliness": None,
        "dama_reasonability": 1.0, "dama_consistency": None,
    }]


# ─────────────────────────────────────────────────────────────────────────────
# download_model_from_gcs: devuelve "" cuando LLM_SERVER_URL está definido
# ─────────────────────────────────────────────────────────────────────────────

class TestDownloadModelSkipsWhenServerUrl:

    def test_returns_empty_when_llm_server_url_set(self, monkeypatch, tmp_path):
        """Con LLM_SERVER_URL activo no se contacta GCS y se devuelve cadena vacía."""
        monkeypatch.setenv("LLM_SERVER_URL", "http://llama-service:8080")

        from app.llm.rule_recommender import download_model_from_gcs
        result = download_model_from_gcs(
            "gs://bucket/model.gguf",
            cache_dir=str(tmp_path),
        )

        assert result == ""

    def test_returns_empty_regardless_of_uri(self, monkeypatch, tmp_path):
        """El early-return ocurre incluso con una URI válida."""
        monkeypatch.setenv("LLM_SERVER_URL", "http://34.24.28.130:80")

        from app.llm.rule_recommender import download_model_from_gcs
        result = download_model_from_gcs(
            "gs://internal-infrab/quality/blooquality-models/qwen2.5-1.5b-instruct-q4_0.gguf",
            cache_dir=str(tmp_path),
        )

        assert result == ""


# ─────────────────────────────────────────────────────────────────────────────
# load_model: devuelve None en modo servidor
# ─────────────────────────────────────────────────────────────────────────────

class TestLoadModelServerMode:

    def test_returns_none_when_llm_server_url_set(self, monkeypatch):
        """load_model() devuelve None cuando LLM_SERVER_URL está definido."""
        monkeypatch.setenv("LLM_SERVER_URL", "http://llama-service:8080")

        from app.llm.rule_recommender import load_model
        result = load_model("")

        assert result is None

    def test_raises_file_not_found_without_server_url(self, monkeypatch, tmp_path):
        """Con LLM_SERVER_URL vacío (modo local GGUF) y sin archivo local → FileNotFoundError."""
        monkeypatch.setenv("LLM_SERVER_URL", "")

        from app.llm.rule_recommender import load_model

        with pytest.raises(FileNotFoundError):
            load_model(str(tmp_path / "nonexistent.gguf"))


# ─────────────────────────────────────────────────────────────────────────────
# _call_llm_server: POST correcto al endpoint
# ─────────────────────────────────────────────────────────────────────────────

class TestCallLlmServer:

    def _make_http_response(self, body: dict):
        """Simula la respuesta de urllib.request.urlopen."""
        raw = json.dumps(body).encode()
        mock_resp = MagicMock()
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)
        mock_resp.read.return_value = raw
        return mock_resp

    def test_posts_to_chat_endpoint(self, monkeypatch):
        """Verifica que la llamada HTTP va a /api/chat con método POST."""
        monkeypatch.setenv("LLM_SERVER_URL", "http://llama-service:8080")
        monkeypatch.delenv("LLM_MAX_TOKENS", raising=False)
        monkeypatch.delenv("URL_CHAT_COMPLETIONS", raising=False)

        fake_resp = self._make_http_response(_fake_openai_response())

        from app.llm.rule_recommender import _call_llm_server

        with patch("urllib.request.urlopen", return_value=fake_resp), \
             patch("urllib.request.Request") as mock_req:
            _call_llm_server("sys", "user", "http://llama-service:8080")

        mock_req.assert_called_once()
        call_kwargs = mock_req.call_args
        actual_url = call_kwargs.kwargs.get("url", call_kwargs.args[0] if call_kwargs.args else "")
        assert "/api/chat" in actual_url
        assert call_kwargs.kwargs.get("method") == "POST"

    def test_payload_contains_messages(self, monkeypatch):
        """El payload enviado incluye el system prompt y el user message."""
        monkeypatch.setenv("LLM_SERVER_URL", "http://llama-service:8080")

        captured_data = {}

        def capture_request(**kwargs):
            captured_data["data"] = json.loads(kwargs["data"])
            mock_req = MagicMock()
            return mock_req

        fake_resp = self._make_http_response(_fake_openai_response())

        from app.llm.rule_recommender import _call_llm_server

        with patch("urllib.request.Request", side_effect=lambda **kw: (captured_data.update({"data": json.loads(kw["data"])}) or MagicMock())), \
             patch("urllib.request.urlopen", return_value=fake_resp):
            _call_llm_server("SYSTEM PROMPT", "USER MESSAGE", "http://llama-service:8080")

        messages = captured_data["data"]["messages"]
        assert any(m["role"] == "system" and "SYSTEM PROMPT" in m["content"] for m in messages)
        assert any(m["role"] == "user"   and "USER MESSAGE"  in m["content"] for m in messages)

    def test_returns_openai_shaped_dict(self, monkeypatch):
        """La respuesta tiene la forma OpenAI estándar."""
        monkeypatch.setenv("LLM_SERVER_URL", "http://llama-service:8080")

        expected = _fake_openai_response('{"rule_suggestions":[],"findings":[],"overall_summary":"test"}')
        fake_resp = self._make_http_response(expected)

        from app.llm.rule_recommender import _call_llm_server

        with patch("urllib.request.Request"), \
             patch("urllib.request.urlopen", return_value=fake_resp):
            result = _call_llm_server("sys", "user", "http://llama-service:8080")

        assert "choices" in result
        assert result["choices"][0]["message"]["role"] == "assistant"
        assert "usage" in result


# ─────────────────────────────────────────────────────────────────────────────
# run_inference: enruta a _call_llm_server cuando model=None
# ─────────────────────────────────────────────────────────────────────────────

class TestRunInferenceServerMode:

    def test_routes_to_http_when_model_is_none(self, monkeypatch):
        """run_inference(None, ...) llama a _call_llm_server, no a create_chat_completion."""
        monkeypatch.setenv("LLM_SERVER_URL", "http://llama-service:8080")

        fake_resp = _fake_openai_response()

        from app.llm.rule_recommender import run_inference

        with patch("app.llm.rule_recommender._call_llm_server", return_value=fake_resp) as mock_call:
            result = run_inference(None, "sys", "user", "llama-server")

        mock_call.assert_called_once_with("sys", "user", "http://llama-service:8080")

    def test_returns_correct_keys(self, monkeypatch):
        """El dict retornado tiene todas las claves esperadas."""
        monkeypatch.setenv("LLM_SERVER_URL", "http://llama-service:8080")

        fake_resp = _fake_openai_response(
            '{"rule_suggestions":[{"column":"id"}],"findings":[{"column":"id","finding":"ok"}],'
            '"suggested_sodacl":"","overall_summary":"resumen"}'
        )

        from app.llm.rule_recommender import run_inference

        with patch("app.llm.rule_recommender._call_llm_server", return_value=fake_resp):
            result = run_inference(None, "sys", "user", "qwen2.5")

        assert "rule_suggestions"  in result
        assert "findings"          in result
        assert "suggested_sodacl"  in result
        assert "overall_summary"   in result
        assert "model_used"        in result
        assert "prompt_tokens"     in result
        assert "completion_tokens" in result
        assert "analysis_duration" in result
        assert result["model_used"] == "qwen2.5"


# ─────────────────────────────────────────────────────────────────────────────
# analyze.parse_args: sólo run_id, source_id, tenant
# ─────────────────────────────────────────────────────────────────────────────

class TestAnalyzeParseArgs:

    def _parse(self, argv: list[str]):
        import analyze
        old = sys.argv
        sys.argv = ["analyze.py"] + argv
        try:
            return analyze.parse_args()
        finally:
            sys.argv = old

    def test_requires_run_id_source_id_tenant(self):
        """Los tres argumentos obligatorios se parsean correctamente."""
        args = self._parse([
            "--run_id",    "abc-123",
            "--source_id", "42",
            "--tenant",    "sandbox",
        ])
        assert args.run_id    == "abc-123"
        assert args.source_id == 42
        assert args.tenant    == "sandbox"

    def test_raises_on_missing_required_args(self):
        """Sin los tres args obligatorios → SystemExit."""
        with pytest.raises(SystemExit):
            self._parse(["--run_id", "abc-123"])


# ─────────────────────────────────────────────────────────────────────────────
# analyze.main(): flujo completo con LLM_SERVER_URL
# ─────────────────────────────────────────────────────────────────────────────

class TestAnalyzeMainServerMode:

    def _call_main(self, argv: list[str]):
        import analyze
        old = sys.argv
        sys.argv = ["analyze.py"] + argv
        try:
            return analyze.main()
        finally:
            sys.argv = old

    _BASE_ARGV = [
        "--run_id",    "abc-123",
        "--source_id", "42",
        "--tenant",    "sandbox",
    ]

    def test_main_runs_with_llm_server_url(self, monkeypatch):
        """Con LLM_SERVER_URL configurado, main() completa exitosamente (exit 0)."""
        monkeypatch.setenv("LLM_SERVER_URL", "http://34.24.28.130:80")

        mock_conn = MagicMock()
        mock_conn.run.return_value = [(1, 5, 5)]   # (column_count, row_count, data_count)

        with patch("analyze.Injector"), \
             patch("analyze._make_connection",        return_value=mock_conn), \
             patch("analyze.fetch_table_name",        return_value="test.tabla"), \
             patch("analyze.fetch_profiling_results", return_value=_fake_profiling_rows()), \
             patch("analyze.fetch_field_metadata",    return_value={}), \
             patch("analyze.run_inference",           return_value=_fake_analysis()), \
             patch("analyze.save_result"), \
             patch("analyze.save_details"):

            code = self._call_main(self._BASE_ARGV)

        assert code == 0

    def test_load_model_called_with_empty_string(self, monkeypatch):
        """main() llama load_model('') para que devuelva None en modo servidor."""
        monkeypatch.setenv("LLM_SERVER_URL", "http://34.24.28.130:80")

        mock_conn = MagicMock()
        mock_conn.run.return_value = [(1, 5, 5)]   # (column_count, row_count, data_count)

        with patch("analyze.Injector"), \
             patch("analyze._make_connection",        return_value=mock_conn), \
             patch("analyze.fetch_table_name",        return_value="test.tabla"), \
             patch("analyze.fetch_profiling_results", return_value=_fake_profiling_rows()), \
             patch("analyze.fetch_field_metadata",    return_value={}), \
             patch("analyze.load_model",              return_value=None) as mock_load, \
             patch("analyze.run_inference",           return_value=_fake_analysis()), \
             patch("analyze.save_result"), \
             patch("analyze.save_details"):

            self._call_main(self._BASE_ARGV)

        mock_load.assert_called_once_with("")

    def test_main_error_propagates_as_exit_1(self, monkeypatch):
        """Excepción durante la inferencia → exit code 1."""
        monkeypatch.setenv("LLM_SERVER_URL", "http://34.24.28.130:80")

        mock_conn = MagicMock()

        with patch("analyze.Injector"), \
             patch("analyze._make_connection",        return_value=mock_conn), \
             patch("analyze.fetch_table_name",        return_value="test.tabla"), \
             patch("analyze.fetch_profiling_results", return_value=_fake_profiling_rows()), \
             patch("analyze.fetch_field_metadata",    return_value={}), \
             patch("analyze.run_inference",           side_effect=RuntimeError("server down")), \
             patch("analyze.save_result"):

            code = self._call_main(self._BASE_ARGV)

        assert code == 1
