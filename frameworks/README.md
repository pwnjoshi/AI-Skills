# Frameworks

Reusable code that is not a skill on its own (libraries, engines, shared helpers).

- A skill must still work after only its own folder is copied, so a skill may **not** import from `frameworks/` by path.
- While one or two skills use a framework, copy (vendor) the needed file into the skill's `scripts/`.
- Once three or more skills use it, publish it as a pip package (`pip install "git+https://github.com/pwnjoshi/AI-Skills#subdirectory=frameworks/<name>"`) and list it in each skill's `requirements.txt`.
