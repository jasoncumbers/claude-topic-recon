# topic-recon: find out if a video idea is worth making, before you make it

Tell Claude Code a video idea. It checks what's already on YouTube about it, how crowded the topic is, where the
demand shows, what the existing videos miss, and writes you a short report: make it, make it from this angle, or skip.

- **Evidence, not vibes:** every view count and every gap in the report points at a search, a video or a page it
  actually read. Anything it couldn't reach is marked missing, not guessed.
- **Your own watch list:** name the channels you care about (competitors, peers, what your audience watches) once,
  and every recon checks their recent uploads for the topic. Empty by default.
- **No API keys:** web search does the job on its own. If [yt-dlp](https://github.com/yt-dlp/yt-dlp) is installed,
  it also reads YouTube's own search results and your watch list's uploads directly (public metadata only, no
  downloads).

Built by Jason Cumbers.

## Install

Requires [Claude Code](https://claude.com/claude-code) and Python 3.9+. macOS or Linux.

```bash
git clone https://github.com/jasoncumbers/claude-topic-recon.git
cd claude-topic-recon
./install.sh
```

This copies one folder: `~/.claude/skills/topic-recon/` (or into `$CLAUDE_CONFIG_DIR` if you set it).

Optional, for direct YouTube reads: `brew install yt-dlp` on macOS, or see
[yt-dlp's install guide](https://github.com/yt-dlp/yt-dlp#installation).

## Use

In a new Claude Code session:

```
topic recon: how to start a vegetable garden on a balcony
is "beginner home espresso" worth a video? check YouTube
research this video idea: why bridges don't fall down
```

On the first run Claude asks if you want a watch list. Say skip, or give it handles:

```
add @somechannel and https://www.youtube.com/@anotherchannel to my watch list
```

The list lives at `~/.config/topic-recon/channels.txt`, one channel per line; edit it any time
(`skill/topic-recon/channels.example.txt` shows the format).

Reports land in `./topic-recon/<date>-<topic>.md` in the folder you're working in. Ask for another folder, or set
`TOPIC_RECON_OUT`.

## Uninstall

```bash
./uninstall.sh
```

Your watch list stays in `~/.config/topic-recon/`, and your reports stay where they were written; delete them yourself
if you want them gone.

## License

MIT. See [LICENSE](LICENSE).
