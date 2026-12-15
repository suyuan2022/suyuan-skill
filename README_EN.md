<p align="right">
  <a href="./README.md">中文</a> | <strong>English</strong>
</p>

# suyuan-skill

I'm Suyuan (X: [@suyuan1711](https://x.com/suyuan1711)), and I build agent products at an AI startup. These are skills I've refined over and over, and I keep updating them.

A skill is a manual written for your agent: once it's installed, the agent follows it whenever you bring up something it covers.

| When you… | Use |
|---|---|
| can't get your head around a concept, or your agent dumps screens of text you can't take in | [whatis](#whatis) |
| have a write-up, outline, or research notes and want a web page people can follow without you explaining it | [figure-page](#figure-page) |
| get AI output you can't fault, yet can't use either | [break-ai-slop](#break-ai-slop) |
| want your Get Notes recordings and notes copied over to your own computer | [get-biji](#get-biji) |
| want a video, podcast, or recording on your phone turned into text | [get-biji](#get-biji) |
| see Claude Code, Codex, or Antigravity burn tens of thousands of tokens before your first message is answered, and want to know where they go | [save-my-tokens](#save-my-tokens) |

## Install

Install [Node.js](https://nodejs.org) first; the `npx` command below comes with it.

Everything (you'll get to pick which ones):

```bash
npx skills add suyuan2022/suyuan-skill -g
```

Just one, e.g. whatis:

```bash
npx skills add suyuan2022/suyuan-skill -g --skill whatis
```

`-g` installs to your user directory so every project can use it; without it, the skill goes into the current project only.

Or send this line to your agent and let it install the skill itself:

> Install this skill for me: https://github.com/suyuan2022/suyuan-skill/tree/main/whatis

Skip the ones you won't use. Your agent reads the description of every installed skill each time it starts, so extra skills just take up its attention.

---

<a id="whatis"></a>
### whatis: turn what you don't understand into pictures

When you hit an unfamiliar concept, or your agent spits out a wall of text you can't take in, call whatis. It builds an HTML page that's mostly big diagrams with very little text: flowcharts, sequence diagrams, architecture diagrams, before/after comparisons, whichever fits. If it doesn't have enough context, it goes through your files or searches the web first. Every box in a diagram has to be backed by something; nothing is made up.

```
/whatis why rate hikes make mortgages more expensive
```

<a href="./assets/whatis-demo.jpg"><img src="./assets/whatis-demo.jpg" alt="Three whatis pages: Claude Code's stale LSP snapshot problem, worktree build artifacts, and git rebase vs. merge"></a>

<sub>Three real outputs (click for full size): Claude Code's stale LSP snapshot problem, worktree build artifacts, and git rebase vs. merge.</sub>

Adapted from ELI5 (Explain Like I'm Five), shared by [@trq212](https://x.com/trq212) at Anthropic. The original is one line: "explain like I'm someone who knows nothing about this topic, using a HTML artifact with big pictures and few words". I added layout and information-hierarchy rules on top so the results come out more consistently.

<a id="figure-page"></a>
### figure-page: turn a written document into a page people can follow on their own

Hand an AI a retrospective, a talk outline, or research notes and ask for "a web page", and you usually get colored text: an icon beside every paragraph, boxes joined by arrows, and just as many words to read. figure-page makes the agent work out the content before drawing. Each section starts from a conclusion with a number in it, then the agent asks what that section is really doing (comparing amounts, ordering events, splitting a whole, or showing how one thing happens) and picks the figure that fits. The result is a single HTML file you scroll top to bottom, drawn in a hand-sketched style: thin ink lines with a light wash.

<a href="./assets/figure-page-demo.jpg"><img src="./assets/figure-page-demo.jpg" alt="The example page that ships with figure-page: the books of a made-up bakery, with an overview figure, unit squares, a broken bar, a time band, a dot grid, a line chart and a scene diagram"></a>

<sub>The example page that ships with the skill (a made-up bakery, text in Chinese). Click to enlarge.</sub>

It watches three things that tend to go wrong:

- **Whether the reader knows every word.** Before drawing, the agent lists the terms in the material and rewrites the ones the reader wouldn't know in plain language.
- **Whether anything got dropped.** It walks the source section by section and records which figure each one went into. Anything left off the page needs a reason, and a whole section can't be dropped just because it is hard to draw.
- **Whether the page is still explaining with text.** A bundled script, `kit/check.py`, measures what can be measured (overlapping labels, things spilling out of a card, too much text in one figure, a section with words and no drawing) and cuts the page into screen-sized screenshots for the agent to look through.

```
Turn this retrospective into a figure page. The readers are colleagues who weren't on the project.
```

Say who the readers are; it chooses words for the least technical one.

The check script needs Python 3 and Chrome or Chromium on the machine, and no other packages. Without Chrome the page still gets made, but the check can't run.

How it differs from whatis: whatis is for when you don't understand something and want the agent to draw it for you; figure-page is for when you already have the material and need a page for other people.

How I tested it: I gave only this skill and an outline to Gemini 4 Neon, never edited the page by hand, and fixed the skill whenever the page had a problem, six rounds in all. Two weak spots remain. The check only catches what can be measured, so whether a reader actually understands the page still takes looking at the screenshots, or a trial read by someone who hasn't seen the material (a fresh agent works). And when the material lists several parallel items, it sometimes still draws them as a small icon with a few lines of text. The skill itself is written in Chinese.

<a id="break-ai-slop"></a>
### break-ai-slop: before doing anything, work out how a real pro would do it

AI output is often hard to fault, yet anyone could have written it. break-ai-slop makes the AI answer four questions before it starts:

1. In the real world, who does this best, and in what setting?
2. When a beginner or an AI gets it wrong, what does the result look like?
3. If every common mistake is avoided and it's still wrong, what's the root cause?
4. So what's the one constraint that actually decides success?

Only then does it get to work. I asked it to write an opening-day WeChat Moments post for a 20 m² bakery at the gate of an old residential compound in Hangzhou. Here's what it worked out before writing (translated from its Chinese output):

> Not "a copywriting expert", but someone who has run a small shop at a compound gate for a few years and won their first regulars through their own Moments posts.
>
> …Even with good writing, it can still fail, because the goal is wrong. This post isn't after likes; it needs people within a kilometre to actually walk in and buy something next Saturday, and then make it a habit. There's also a hidden constraint: a 20 m² shop can't hold many people, so the post should spread visits out.

How to call it: add "don't phone this in, think it through first" before your task, or type `/break-ai-slop`.

It's for work with no single right answer: writing, plans, judgment calls. For looking up a fact or fixing a typo, skip it; its output runs about twice as long.

<a id="get-biji"></a>
### get-biji: move your Get Notes onto your computer, and use its minutes for transcripts

Two things for [Get Notes](https://biji.com) users.

**Move all of Get Notes onto your computer.** Recordings, saved links, quick text notes: everything syncs to Markdown files on your machine, organised by date; when there's something new, run it again and it fills in the rest. Recording transcripts keep speakers and timestamps, and long ones get a file of their own. Once they're your own files, your agent can search them alongside your other notes, and they stay yours even if Get changes or you're offline.

**Use Get's transcription minutes for transcripts.** Drop in a Douyin, Xiaohongshu, Bilibili, or Xiaoyuzhou link and Get turns it into text for free; videos from other sites, or recordings on your phone, get uploaded for Get to transcribe, which counts against your monthly minutes by audio length. Your agent tells you roughly how many minutes it'll use first. Transcribing means creating a temporary note in Get; once the text is back, only that note is deleted and your other notes are left alone.

If you just want to save and search notes from a chat, Get's official [MCP](https://www.npmjs.com/package/@getnote/mcp) is enough, and it can search by meaning. get-biji covers the two things the official tools don't: moving everything onto your computer, and transcribing uploaded audio and video.

After installing, run `npm install && npx playwright install chromium` once in the skill folder (it downloads a ~250MB browser used only for login), or just ask your agent to. The first run opens a browser to log in to biji.com, so do it on your own computer; after that you won't need to log in again for about 90 days. Transcribing local audio and video also needs [ffmpeg](https://ffmpeg.org). Notes go to the folder you choose and the login lives in `~/.config/get-biji/`, so reinstalling or updating the skill loses nothing.

Built on [skychentian/GET-biji](https://github.com/skychentian/GET-biji) and included with the author's permission: the sync part is theirs, the transcript script is mine.

<a id="save-my-tokens"></a>
### save-my-tokens: measure where the tokens of a fresh session go, then decide item by item

Every new session in Claude Code, Codex, or Antigravity (Google's Gemini coding agent; the CLI is `agy`) sends the tool descriptions, system prompt, skill list, rule files, and MCP tool descriptions with the first request. Install enough and a plain "hello" costs tens of thousands of tokens.

It starts with a script on your machine, read-only and with no model calls: how many tokens the first request of a new session actually carried and how big each part is, taken from the usage the agent itself wrote to its logs rather than estimated (Claude Code and Antigravity log this; Codex doesn't). It also counts how often each skill, MCP server, and subagent was used in the last 30 days, which rules are written twice, and which settings are misspelled or have no effect. Then your agent goes through the report with you one item at a time and changes only what you agree to.

- Everything is backed up before a change: undo a single item later or put everything back in one command, with each file verified after a rollback.
- "Not used in 30 days" only makes something a candidate: skills you need once every few months, like release or rollback, are flagged separately and kept by default.
- It never estimates "how much you'll save". After the change, open a new session and measure again; you get the two measured numbers.

The three agents load things differently, and the script follows each one's own rules. In Antigravity, for example, `AGENTS.md` and `GEMINI.md` at the same level are both loaded, and anything past 24,000 bytes in a rule file is cut off. What the script works out is also checked against what the session actually loaded, and any mismatch is written into the report.

```
/save-my-tokens
```

Manual trigger only, so it takes no context in any of the three agents until you call it. It needs Python 3.9+ and nothing else. The measurements behind each step and the known limits are in the standalone repo [suyuan2022/save-my-tokens](https://github.com/suyuan2022/save-my-tokens) (README in Chinese).

---

The mistakes I've made working with AI, and why these skills are written the way they are, are on X: [@suyuan1711](https://x.com/suyuan1711). If something doesn't work well, open an [issue](https://github.com/suyuan2022/suyuan-skill/issues).

## License

MIT.
