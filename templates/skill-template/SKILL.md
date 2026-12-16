---
name: my-skill-name
description: One or two sentences - what this skill produces and from what input. Use when <the situations or requests that should trigger it>.
---

# My skill

Paths are relative to this skill's folder. Keep this file under ~150 lines; put detail in references/.

## 0. Setup (once)
- Windows: `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1`
- macOS / Linux: `bash scripts/setup.sh`

## 1. <First step>
```
python scripts/step1.py --out WORK input...
```
What it produces, and what to check before going on.

## 2. <Judgment step>
What the AI must decide here, the hard rules (e.g. facts only from the source), and which reference to read.

## 3. <Output step>

## Done checklist
- [ ] <objective check 1>
- [ ] <objective check 2>

See `references/` for schema, pitfalls and examples.
