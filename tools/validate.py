"""Validate every skill in skills/<category>/<skill>/. Run: python tools/validate.py  (exit 1 on problems)."""
import os, re, sys, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BAD_PATHS = re.compile(r'[A-Za-z]:[\\/]Users[\\/]|/home/[a-z]|/Users/[A-Za-z]')
MEDIA = ('.mp4', '.mov', '.wav', '.mp3', '.m4a', '.aac', '.mkv', '.avi')
IGNORED = {'assets', 'out', 'WORK', '_parts', '__pycache__', 'local'}   # git-ignored local folders (see .gitignore)
problems = []; count = 0

def frontmatter(text):
    m = re.match(r'---\r?\n(.*?)\r?\n---', text, re.S)
    if not m: return None
    fm = {}
    for line in m.group(1).splitlines():
        if ':' in line and not line.startswith(' '):
            k, v = line.split(':', 1); fm[k.strip()] = v.strip()
    return fm

skills_dir = os.path.join(ROOT, 'skills')
for cat in sorted(os.listdir(skills_dir)):
    cdir = os.path.join(skills_dir, cat)
    if not os.path.isdir(cdir): continue
    if not os.path.exists(os.path.join(cdir, 'README.md')): problems.append(f'{cat}/: missing category README.md')
    for sk in sorted(os.listdir(cdir)):
        sdir = os.path.join(cdir, sk)
        if not os.path.isdir(sdir): continue
        count += 1; where = f'skills/{cat}/{sk}'
        p = os.path.join(sdir, 'SKILL.md')
        if not os.path.exists(p): problems.append(f'{where}: missing SKILL.md'); continue
        text = open(p, encoding='utf-8').read(); fm = frontmatter(text)
        if fm is None: problems.append(f'{where}: SKILL.md has no --- frontmatter ---'); continue
        name, desc = fm.get('name', ''), fm.get('description', '')
        if name != sk: problems.append(f'{where}: name "{name}" must equal folder name "{sk}"')
        if not re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', sk) or len(sk) > 64: problems.append(f'{where}: folder must be kebab-case, <= 64 chars')
        if not desc: problems.append(f'{where}: description is empty')
        elif len(desc) > 1024: problems.append(f'{where}: description is {len(desc)} chars (max 1024)')
        elif 'use when' not in desc.lower(): problems.append(f'{where}: description should say when to use it ("Use when ...")')
        if len(text.splitlines()) > 500: problems.append(f'{where}: SKILL.md over 500 lines; move detail into references/')
        for dp, _, files in os.walk(sdir):
            if IGNORED & set(os.path.relpath(dp, sdir).replace('\\', '/').split('/')): continue
            for f in files:
                fp = os.path.join(dp, f); rel = os.path.relpath(fp, ROOT).replace('\\', '/')
                if f.lower().endswith(MEDIA): problems.append(f'{rel}: media file in repo')
                if os.path.getsize(fp) > 5_000_000: problems.append(f'{rel}: file over 5 MB')
                if f.endswith(('.md', '.py', '.json', '.ps1', '.sh', '.txt')):
                    for n, line in enumerate(open(fp, encoding='utf-8', errors='ignore'), 1):
                        if BAD_PATHS.search(line): problems.append(f'{rel}:{n}: personal absolute path')
                if f.endswith('.json'):
                    try: json.load(open(fp, encoding='utf-8'))
                    except Exception as e: problems.append(f'{rel}: invalid JSON ({e})')

for p in problems: print('FAIL', p)
print(f'{count} skill(s) checked, {len(problems)} problem(s)')
sys.exit(1 if problems else 0)
