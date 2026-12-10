import json
from pathlib import Path
from backend.models import Question, Concept, Claim, Relationship, Source, Bundle


def main():
    root = Path(__file__).resolve().parents[1] / "protocol/schemas"
    root.mkdir(parents=True, exist_ok=True)
    for model in (Question, Concept, Claim, Relationship, Source, Bundle):
        schema = model.model_json_schema()
        schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
        (root / f"{model.__name__.lower()}.schema.json").write_text(
            json.dumps(schema, indent=2), encoding="utf-8"
        )
    print("Exported six protocol schemas")


if __name__ == "__main__":
    main()
