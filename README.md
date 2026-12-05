# grok-x-search

Search X (Twitter) from the command line using Grok's live X search.

```sh
$ grok-x-search "free VPS" --limit 5
People on X are excited about free VPS offers...

Posts (2):
  1. @nmyx888 · date unknown — Nodaroo free VPS
     https://x.com/nmyx888/status/111
  2. @diwen4188 · date unknown
     https://x.com/diwen4188/status/222
```

Grok runs the search server-side, reads the posts, and answers with
citations to the originating posts. This tool prints Grok's summary plus
the cited posts (author handle and link).

## Install

Requires Python 3.9+. No third-party dependencies — the client uses only
the standard library.

```sh
git clone https://github.com/diwen4188/grok-x-search.git
cd grok-x-search
pip install -e .        # provides the `grok-x-search` command
# ... or run it directly without installing:
python3 -m grok_x_search "free VPS"
```

## Setup

Create an API key in the [xAI Console](https://console.x.ai/) (API keys)
and export it. **Never commit a key** — it lives only in your shell
environment (or a local `.env` file, which is git-ignored).

```sh
export XAI_API_KEY="your-key-here"
```

## Usage

```sh
grok-x-search "query" [--limit N] [--lang LANG] [--model MODEL] [--json]
grok-x-search "Grok 4.7" --lang zh-CN
grok-x-search "SpaceX" --handles SpaceX,NASA --from 2026-12-01
grok-x-search "free VPS" --exclude spammyhandle --json
```

| Option | Description |
| --- | --- |
| `query` | What to search for on X (positional, required) |
| `--limit N` | Max posts to show (default 10). Caps the printed posts and asks Grok for up to N. |
| `--lang LANG` | Language for Grok's answer, e.g. `en`, `zh-CN` |
| `--handles a,b` | Only search posts from these X handles, without `@` (max 20) |
| `--exclude a,b` | Exclude posts from these handles (cannot be combined with `--handles`) |
| `--from DATE` / `--to DATE` | Date range, `YYYY-MM-DD` |
| `--model MODEL` | Grok model (default `grok-4.7`) |
| `--json` | Print machine-readable JSON (`summary`, `posts`, `usage`) |

Example JSON output:

```json
{
  "summary": "People on X are excited about free VPS offers...",
  "posts": [
    {
      "handle": "nmyx888",
      "date": null,
      "url": "https://x.com/nmyx888/status/111",
      "title": "Nodaroo free VPS"
    }
  ],
  "usage": {"input_tokens": 100, "output_tokens": 50}
}
```

## How it works

The tool calls the xAI **Responses API** (`POST https://api.x.ai/v1/responses`)
with the built-in **`x_search`** tool, which searches live X posts
server-side. Post links are extracted from the `url_citation` annotations
in the response (with inline Markdown links as a fallback).

> **API note:** xAI deprecated the older chat-completions `search_parameters`
> Live Search API (docs state deprecation by 2026-01-12), so this tool uses
> the current Responses API `x_search` tool instead. Model and tool names
> were verified against [xAI docs](https://docs.x.ai/docs/guides/live-search)
> on 2026-12-05.

## Costs

X Search is billed on top of token costs: $5 per 1,000 posts fetched and
$10 per 1,000 user profiles fetched (per xAI docs, as of late 2026).
Use `--handles` and a date range to keep fetches — and the bill — small.

## Tests

No API key or network access needed — the HTTP call is stubbed:

```sh
python3 -m unittest discover -s tests -v
```

## Status

- ✅ CLI, argument parsing, and output formatting verified locally.
- ✅ Response parsing verified against a mocked Responses API payload.
- ⚠️ **The live X search has not been tested yet** — no xAI API key was
  available when this was built. The request shape follows the current
  xAI docs, but the first real run needs a key (`export XAI_API_KEY=...`).

## Grok for Builders

This project was built as the basis for a
[Grok for Builders](https://grok.com/builders) application: a small, real,
open-source tool that builds on Grok. Contributions welcome.

## License

MIT — see [LICENSE](LICENSE).

---

## 中文简介

用 Grok 的实时 X 搜索，从命令行搜 X 上的帖子：

```sh
export XAI_API_KEY="你的 key"
grok-x-search "免费 VPS" --limit 5 --lang zh-CN
```

输出 Grok 的总结 + 引用到的帖子（作者和链接）。需要 xAI API key，
去 https://console.x.ai/ 申请；key 只放环境变量，不要提交到仓库。
