#!/usr/bin/env python3
"""
Oscar Garden Builder — Compiles Markdown essays, field notes, and 190 mental models into:
  1. data/public.json     (4 Essays + 30 Curated Public Models + 10 Field Notes)
  2. data/vault.enc.json  (PBKDF2-SHA256 200k + AES-256-GCM encrypted remaining 160 models, 12 Patches, Ideas Vault)
Usage:
  OSCAR_GARDEN_PIN=0190 python3 build.py
"""
import glob
import html
import json
import os
import re
import shutil
import subprocess

REPO_DIR = os.path.dirname(os.path.abspath(__file__))
ART_DIR = "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/68866a37-3a8a-496d-b76a-44c02f71bf76"
SKILL_DIR = "/home/antigravity/oscar-100-models"
LAB_DIR = "/home/antigravity/mamiruwang-lang/oscar-strategy-lab"

# 30 Curated High-Signal Public Models spanning all 4 layers (00-17)
PUBLIC_MODEL_IDS = [
    # 元思維與哲學 (5)
    1, 3, 4, 7, 16,
    # 心理與人際談判 (6)
    18, 19, 22, 25, 29, 34,
    # 商業、經濟、系統與決策 (7)
    36, 41, 45, 49, 60, 94, 100,
    # 賺錢引擎與市場心理 V2 (6)
    101, 102, 107, 125, 139, 160,
    # 合夥人與同事博弈 V3 (6)
    161, 163, 164, 168, 178, 185,
]
assert len(PUBLIC_MODEL_IDS) == 30 and len(set(PUBLIC_MODEL_IDS)) == 30

PUBLIC_GROUPS = [
    {"id": "foundations", "eyebrow": "FOUNDATIONS", "title": "元思維與決策底盤", "desc": "剝除偽命題、反演必敗死路、區分實然與應然，以及留足安全邊際。", "ids": [1, 3, 4, 7, 16, 94, 100]},
    {"id": "human", "eyebrow": "HUMAN & GAME", "title": "心理偏誤、談判與權力", "desc": "預設人是非理性的：拆解雙系統劫持、損失規避、BATNA 與致勝聯盟。", "ids": [18, 19, 22, 25, 29, 34, 60]},
    {"id": "wealth", "eyebrow": "WEALTH & MARKET", "title": "商業護城河、變現與市場心理", "desc": "從定價權、風險逆轉、一人超級公司到索羅斯反身性與極端反指標。", "ids": [36, 41, 45, 49, 101, 102, 107, 125, 139, 160]},
    {"id": "partners", "eyebrow": "PARTNERS & ORG", "title": "合夥股權與職場博弈", "desc": "制度鎖底線、不賭人性：動態歸屬懸崖、小專案試婚、死鎖霰彈槍與向上管理。", "ids": [161, 163, 164, 168, 178, 185]},
]
assert sum(len(g["ids"]) for g in PUBLIC_GROUPS) == 30

DOMAINS = [
    {"id": "00", "name": "元思維核心", "short": "元思維", "group": "CORE"},
    {"id": "01", "name": "哲學與價值思辨", "short": "哲學思辨", "group": "CORE"},
    {"id": "02", "name": "心理學與認知偏誤", "short": "心理認知", "group": "CORE"},
    {"id": "03", "name": "人際關係、談判與說服", "short": "人際談判", "group": "CORE"},
    {"id": "04", "name": "商業思維與競爭策略", "short": "商業策略", "group": "CORE"},
    {"id": "05", "name": "經濟學與激勵機制", "short": "經濟激勵", "group": "CORE"},
    {"id": "06", "name": "社會學與群體動力", "short": "社會動力", "group": "CORE"},
    {"id": "07", "name": "政治學與權力結構", "short": "政治權力", "group": "CORE"},
    {"id": "08", "name": "系統思維與複雜科學", "short": "系統複雜", "group": "CORE"},
    {"id": "09", "name": "邏輯、數學與機率統計", "short": "邏輯機率", "group": "CORE"},
    {"id": "10", "name": "物理與生物學底層規律", "short": "物理生物", "group": "CORE"},
    {"id": "11", "name": "賽局論與博弈策略", "short": "賽局博弈", "group": "CORE"},
    {"id": "12", "name": "決策科學、風險與歷史週期", "short": "決策週期", "group": "CORE"},
    {"id": "15", "name": "賺錢引擎與變現結構", "short": "賺錢引擎", "group": "V2"},
    {"id": "16", "name": "市場心理與造局博弈", "short": "市場心理", "group": "V2"},
    {"id": "17", "name": "合夥人與同事博弈", "short": "合夥同事", "group": "V3"},
]


def inline_md(text: str) -> str:
    s = html.escape(text)
    # Inline code -> lavender pill (Hyday style)
    s = re.sub(r"`([^`]+)`", r'<code class="inline-pill">\1</code>', s)
    # Bold
    s = re.sub(r"\*\*(.+?)\*\*", r'<strong class="font-semibold text-ink">\1</strong>', s)
    # Italic
    s = re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)
    return s


def parse_markdown_article(md_body: str):
    """Convert rich Markdown into semantic HTML + structured TOC entries."""
    lines = md_body.strip().splitlines()
    out = []
    toc = []
    i = 0
    h_idx = 0

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # Horizontal rule
        if stripped == "---":
            out.append('<hr class="doc-hr" />')
            i += 1
            continue

        # Code / Framework Block
        if stripped.startswith("```"):
            buf = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            out.append(f'<pre class="doc-code"><code>{html.escape(chr(10).join(buf))}</code></pre>')
            continue

        # Headings H2 / H3
        m_h = re.match(r"^(#{2,3})\s+(.+)$", stripped)
        if m_h:
            level = len(m_h.group(1))
            title = m_h.group(2).strip()
            h_idx += 1
            hid = f"sec-{h_idx}"
            toc.append({"id": hid, "level": level, "text": re.sub(r"[`*]", "", title)})
            cls = "doc-h2" if level == 2 else "doc-h3"
            out.append(f'<h{level} id="{hid}" class="{cls}">{inline_md(title)}</h{level}>')
            i += 1
            continue

        # Callout / Blockquote (> [!NOTE] / > [!TIP] / > [!WARNING])
        if stripped.startswith(">"):
            q_lines = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                q_lines.append(re.sub(r"^>\s?", "", lines[i].strip()))
                i += 1
            kind = "note"
            if q_lines and re.match(r"^\[!(NOTE|TIP|WARNING|IMPORTANT)\]$", q_lines[0], re.I):
                kind = re.match(r"^\[!(NOTE|TIP|WARNING|IMPORTANT)\]$", q_lines[0], re.I).group(1).lower()
                q_lines = q_lines[1:]
            label_map = {"note": "NOTE", "tip": "TIP", "warning": "WARNING", "important": "KEY INSIGHT"}
            body_html = "<br/>".join(inline_md(x) for x in q_lines if x)
            out.append(
                f'<div class="doc-callout doc-callout-{kind}">'
                f'<div class="doc-callout-kicker">{label_map.get(kind, "NOTE")}</div>'
                f'<div class="doc-callout-body">{body_html}</div>'
                f'</div>'
            )
            continue

        # Markdown Table
        if stripped.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:\-|]+\|$", lines[i + 1].strip()):
            headers = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            th_html = "".join(f"<th>{inline_md(h)}</th>" for h in headers)
            tr_html = "".join("<tr>" + "".join(f"<td>{inline_md(c)}</td>" for c in r) + "</tr>" for r in rows)
            out.append(f'<div class="doc-table-wrap"><table class="doc-table"><thead><tr>{th_html}</tr></thead><tbody>{tr_html}</tbody></table></div>')
            continue

        # Unordered list
        if re.match(r"^[-*]\s+", stripped):
            items = []
            while i < len(lines) and re.match(r"^[-*]\s+", lines[i].strip()):
                items.append(re.sub(r"^[-*]\s+", "", lines[i].strip()))
                i += 1
            out.append('<ul class="doc-ul">' + "".join(f"<li>{inline_md(it)}</li>" for it in items) + "</ul>")
            continue

        # Ordered list
        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < len(lines) and re.match(r"^\d+\.\s+", lines[i].strip()):
                items.append(re.sub(r"^\d+\.\s+", "", lines[i].strip()))
                i += 1
            out.append('<ol class="doc-ol">' + "".join(f"<li>{inline_md(it)}</li>" for it in items) + "</ol>")
            continue

        # Paragraph
        p_lines = [stripped]
        i += 1
        while i < len(lines):
            nxt = lines[i].strip()
            if not nxt or nxt == "---" or nxt.startswith(("#", ">", "|", "```")) or re.match(r"^([-*]|\d+\.)\s+", nxt):
                break
            p_lines.append(nxt)
            i += 1
        out.append(f'<p class="doc-p">{inline_md(" ".join(p_lines))}</p>')

    return "\n".join(out), toc


def parse_essays():
    essays = []
    for p in sorted(glob.glob(f"{REPO_DIR}/content/essays/*.md")):
        raw = open(p, encoding="utf-8").read()
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, flags=re.S)
        assert m, f"Missing YAML frontmatter in {p}"
        meta = {}
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                k, v = k.strip(), v.strip()
                if v.startswith("[") and v.endswith("]"):
                    meta[k] = [int(x.strip()) for x in v[1:-1].split(",") if x.strip()]
                else:
                    meta[k] = v
        body_html, toc = parse_markdown_article(m.group(2))
        essays.append({
            "slug": meta["slug"],
            "title": meta["title"],
            "subtitle": meta.get("subtitle", ""),
            "category": meta.get("category", "ESSAY"),
            "stage": meta.get("stage", "常青"),
            "date": meta.get("date", "2026-12-25"),
            "readTime": meta.get("readTime", "6 分鐘"),
            "related": meta.get("related", []),
            "toc": toc,
            "html": body_html,
            "plain": re.sub(r"\s+", " ", re.sub(r"[#*>|`\-]", " ", m.group(2))).strip(),
        })
    return essays


def parse_field_notes():
    raw = open(f"{REPO_DIR}/content/field-notes/notes.md", encoding="utf-8").read()
    blocks = re.split(r"(?=^### No\.\s*\d+)", raw, flags=re.M)
    notes = []
    for b in blocks:
        b = b.strip()
        if not b.startswith("### No."):
            continue
        m_hdr = re.match(r"^### (No\.\s*\d+)｜(.+)$", b.splitlines()[0].strip())
        assert m_hdr, f"Bad note header: {b[:60]}"
        item = {"no": m_hdr.group(1), "title": m_hdr.group(2).strip(), "style": "cream", "tag": "", "models": [], "quote": "", "context": ""}
        for line in b.splitlines()[1:]:
            m_kv = re.match(r"^- \*\*(.+?)\*\*:\s*(.+)$", line.strip())
            if m_kv:
                k, v = m_kv.group(1).strip(), m_kv.group(2).strip()
                if k == "models":
                    item[k] = [int(x.strip()) for x in v.strip("[]").split(",") if x.strip()]
                else:
                    item[k] = v
        notes.append(item)
    return notes


def parse_patches():
    raw = open(f"{SKILL_DIR}/references/13_oscar_patches_log.md", encoding="utf-8").read()
    raw = re.sub(r"```.*?```", "", raw, flags=re.S)
    blocks = re.split(r"(?=^### Patch #\d+)", raw, flags=re.M)
    patches = []
    for b in blocks:
        b = b.strip()
        if not b.startswith("### Patch #"):
            continue
        m = re.match(r"^### Patch #(\d+)｜(.+)$", b.splitlines()[0].strip())
        if not m:
            continue
        pid = m.group(1)
        title = m.group(2).strip()
        def g(lbl):
            x = re.search(rf"- \*\*{lbl}\*\*：(.+)", b)
            return x.group(1).strip() if x else ""
        patches.append({"id": pid, "title": title, "trigger": g("觸發場景"), "action": g("反制動作"), "models": g("對應模型")})
    return patches


def parse_ideas_vault():
    raw = open(f"{SKILL_DIR}/references/14_oscar_ideas_vault.md", encoding="utf-8").read()
    # Strip HTML comment template
    cleaned = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
    blocks = re.split(r"(?=^### Idea #\d+)", cleaned, flags=re.M)
    ideas = []
    for b in blocks:
        b = b.strip()
        if not b.startswith("### Idea #"):
            continue
        first = b.splitlines()[0].strip()
        ideas.append({"header": first.replace("### ", ""), "body": "\n".join(b.splitlines()[1:]).strip()})
    return ideas


def encrypt_aes_gcm(payload_obj, pin: str) -> dict:
    """Use Node 22 built-in crypto (PBKDF2-SHA256 200k + AES-256-GCM) matching browser Web Crypto API 100%."""
    node_script = r"""
const crypto = require("node:crypto");
const pin = process.env.OSCAR_PIN;
const plaintext = fs_input = require("node:fs").readFileSync(0, "utf8");
const salt = crypto.randomBytes(16);
const iv = crypto.randomBytes(12);
const key = crypto.pbkdf2Sync(pin, salt, 200000, 32, "sha256");
const cipher = crypto.createCipheriv("aes-256-gcm", key, iv);
const enc = Buffer.concat([cipher.update(plaintext, "utf8"), cipher.final()]);
const tag = cipher.getAuthTag();
// Web Crypto AES-GCM expects ciphertext + 16-byte auth tag concatenated
const combined = Buffer.concat([enc, tag]);
process.stdout.write(JSON.stringify({
  alg: "PBKDF2-SHA256-AES256GCM",
  iter: 200000,
  salt: salt.toString("base64"),
  iv: iv.toString("base64"),
  data: combined.toString("base64")
}));
"""
    env = dict(os.environ)
    env["OSCAR_PIN"] = pin
    res = subprocess.run(
        ["node", "-e", node_script],
        input=json.dumps(payload_obj, ensure_ascii=False, separators=(",", ":")),
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )
    return json.loads(res.stdout)


def main():
    pin = os.environ.get("OSCAR_GARDEN_PIN", "0190")
    os.makedirs(f"{REPO_DIR}/data", exist_ok=True)
    os.makedirs(f"{REPO_DIR}/assets", exist_ok=True)

    # Copy self-hosted Tailwind JS from oscar-strategy-lab
    tw_src = f"{LAB_DIR}/assets/tailwindcss.min.js"
    tw_dst = f"{REPO_DIR}/assets/tailwindcss.min.js"
    if os.path.exists(tw_src) and not os.path.exists(tw_dst):
        shutil.copy2(tw_src, tw_dst)

    # Bespoke Hyday × Kinfolk Architectural Monogram SVG Icon (Warm White + Tangerine #FF6B1A + Charcoal #0F172A)
    open(f"{REPO_DIR}/assets/icon.svg", "w", encoding="utf-8").write(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">'
        '<rect width="512" height="512" rx="116" fill="#FF6B1A"/>'
        '<rect x="34" y="34" width="444" height="444" rx="88" fill="none" stroke="rgba(255,255,255,0.28)" stroke-width="6"/>'
        '<circle cx="256" cy="256" r="132" fill="none" stroke="#FFFFFF" stroke-width="18"/>'
        '<circle cx="256" cy="256" r="56" fill="none" stroke="#FFFFFF" stroke-width="14" stroke-dasharray="14 14"/>'
        '<line x1="256" y1="88" x2="256" y2="152" stroke="#FFFFFF" stroke-width="16" stroke-linecap="round"/>'
        '<line x1="256" y1="360" x2="256" y2="424" stroke="#FFFFFF" stroke-width="16" stroke-linecap="round"/>'
        '<line x1="88" y1="256" x2="152" y2="256" stroke="#FFFFFF" stroke-width="16" stroke-linecap="round"/>'
        '<line x1="360" y1="256" x2="424" y2="256" stroke="#FFFFFF" stroke-width="16" stroke-linecap="round"/>'
        '<circle cx="256" cy="256" r="18" fill="#0F172A"/>'
        '</svg>\n'
    )

    json.dump({
        "name": "Oscar Garden — Oscar 的思維書房",
        "short_name": "Oscar Garden",
        "start_url": "./",
        "display": "standalone",
        "background_color": "#FFFFFF",
        "theme_color": "#FF6B1A",
        "icons": [{"src": "./assets/icon.svg", "sizes": "any", "type": "image/svg+xml", "purpose": "any maskable"}]
    }, open(f"{REPO_DIR}/manifest.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    open(f"{REPO_DIR}/.nojekyll", "w", encoding="utf-8").write("")

    all_models = json.load(open(f"{ART_DIR}/scratch/oscar_v3_190_models.json", encoding="utf-8"))
    assert len(all_models) == 190

    pub_set = set(PUBLIC_MODEL_IDS)
    public_models = [m for m in all_models if m["id"] in pub_set]
    private_models = [m for m in all_models if m["id"] not in pub_set]
    assert len(public_models) == 30 and len(private_models) == 160

    essays = parse_essays()
    field_notes = parse_field_notes()
    patches = parse_patches()
    ideas = parse_ideas_vault()

    public_payload = {
        "site": {
            "name": "Oscar Garden",
            "zhName": "Oscar 的思維書房",
            "labUrl": "https://mamiruwang-lang.github.io/oscar-strategy-lab/",
            "totalModels": 190,
            "publicModelsCount": len(public_models),
            "essayCount": len(essays),
            "audioCount": 90,
            "updatedAt": "2026-12-25",
        },
        "domains": DOMAINS,
        "publicGroups": PUBLIC_GROUPS,
        "essays": essays,
        "models": public_models,
        "fieldNotes": field_notes,
    }
    open(f"{REPO_DIR}/data/public.json", "w", encoding="utf-8").write(
        json.dumps(public_payload, ensure_ascii=False, separators=(",", ":"))
    )

    private_payload = {
        "models": private_models,
        "patches": patches,
        "ideas": ideas,
        "audioBaseUrl": "https://mamiruwang-lang.github.io/oscar-strategy-lab/audio/",
        "audioIds": list(range(101, 191)),
    }
    enc_vault = encrypt_aes_gcm(private_payload, pin)
    open(f"{REPO_DIR}/data/vault.enc.json", "w", encoding="utf-8").write(
        json.dumps(enc_vault, ensure_ascii=False, separators=(",", ":"))
    )

    print(
        f"BUILT data/public.json ({os.path.getsize(f'{REPO_DIR}/data/public.json')/1024:.1f} KB: "
        f"{len(essays)} essays, {len(public_models)} models, {len(field_notes)} notes) + "
        f"data/vault.enc.json ({os.path.getsize(f'{REPO_DIR}/data/vault.enc.json')/1024:.1f} KB AES-256-GCM: "
        f"{len(private_models)} private models, {len(patches)} patches, {len(ideas)} ideas)"
    )


if __name__ == "__main__":
    main()
