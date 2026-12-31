"""Create a local study file using only the standard library. No launch or network."""

import json
from pathlib import Path


def main():
    here = Path(__file__).resolve().parent
    data = json.loads((here / "study.json").read_text(encoding="utf-8"))
    data["target"] = str((here / "index.html").resolve(strict=True))
    output = here.parents[1] / "artifacts" / "examples" / "studio.study.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if output.exists():
        if output.read_text(encoding="utf-8") != content:
            raise SystemExit(f"Local study differs. Move your copy before preparing again. {output}")
    else:
        with output.open("x", encoding="utf-8") as stream:
            stream.write(content)
    print(output)


if __name__ == "__main__":
    main()
