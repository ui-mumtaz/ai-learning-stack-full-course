from pathlib import Path


def test_the_public_example_file_has_no_key():
    example = Path(__file__).resolve().parents[2] / ".env.example"
    lines = example.read_text(encoding="utf-8").splitlines()
    # Compare names only, so a failing test never prints a key.
    filled = [line.split("=")[0] for line in lines if "_API_KEY=" in line and line[-1] != "="]
    assert filled == [], "Move the key to .env"
