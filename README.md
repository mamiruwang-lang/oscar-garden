# Oscar Garden（Oscar 的思維書房）

個人跨學科知識花園與編輯型書房網站（GitHub Pages 託管）。

- **正式網址**：https://mamiruwang-lang.github.io/oscar-garden/
- **結構說明**：
  - `content/essays/*.md`：公開深度長文（YAML Frontmatter ＋ Markdown）
  - `content/field-notes/notes.md`：靈感紙卡牆（金句與模型脈絡）
  - `data/public.json`：編譯後的公開內容索引（4 篇長文＋精選 30 模型＋10 張靈感紙卡）
  - `data/vault.enc.json`：PBKDF2-SHA256 (200,000 次) ＋ AES-256-GCM 加密的私密書房資料（其餘 160 模型＋12 防呆補丁＋想法庫）

## 更新與重新加密指令

```bash
OSCAR_GARDEN_PIN=你的PIN碼 python3 build.py
git add . && git commit -m "Update garden content" && git push
```
