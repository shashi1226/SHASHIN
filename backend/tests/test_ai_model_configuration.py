from types import SimpleNamespace

from app import ai_coach


def test_ai_coaching_fallback_model_is_configured(monkeypatch):
    attempted_models = []

    class Interactions:
        def create(self, model, input):
            attempted_models.append(model)
            if model == ai_coach.PRIMARY_MODEL:
                raise RuntimeError("invalid model for fallback test")
            return SimpleNamespace(output_text="{}")

    monkeypatch.setattr(ai_coach, "client", SimpleNamespace(interactions=Interactions()))
    result = ai_coach.generate_ai_coaching({"metrics": {"brightness": 100}})

    assert result["status"] == "success"
    assert attempted_models == [ai_coach.PRIMARY_MODEL, ai_coach.FALLBACK_MODEL]
    assert ai_coach.FALLBACK_MODEL == "gemini-3.5-flash-lite"
