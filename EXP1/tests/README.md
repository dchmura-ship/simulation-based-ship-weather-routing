# Verification scope

Run `python tools/validate_repository.py` from repository root for syntax, structure, configuration and checksum checks. This never imports or executes experiment entry points. Original tests remain in `../src` to preserve imports. Some original tests execute simulations or require withheld inputs; they were not run automatically.
