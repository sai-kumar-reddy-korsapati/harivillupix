# Setup

Needed: an agent, Blender 5, ffmpeg, Python 3.9 or newer. Nothing else: no Python packages, no Blender add-ons, no key.

**For the agent.** From the repository root, run `python3 skills/thekitiki/scripts/doctor.py --no-draw` first. On Windows use `py` for `python3`. It names what is missing and the command for this computer; this page is for what it cannot know. Before anything is installed, tell the person in one message what will be installed, how big it is, what it costs (nothing) and what the computer will manage (`computer-and-cost.md`), and wait for a yes. Commands with `sudo`, and the installer of Homebrew, ask for the computer's password: the person types those into their own terminal, never into the chat. Afterwards replace `--no-draw` with `--film` to make a six-second demo with a hum in place of narration. Use a working folder where `films/first-film/` is empty or absent. The same command resumes a marked demo.

Without a screen or graphics chip, use `--engine cycles` with the doctor (including `--film`) and with `film.py rough` and `film.py final`. This draws and composites on the processor and skips the EEVEE test.

The workflow in `.github/workflows/check.yml` covers Windows, macOS and Linux. Only macOS has been tested by hand.

## No Python yet

Two ways:

1. Install Python with the command below.
2. Install Blender first. It carries its own Python, with numpy, and that can run every script here:
   - Mac: `/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13`
   - Windows: `"C:\Program Files\Blender Foundation\Blender 5.2\5.2\python\bin\python.exe"`
   - Linux, unpacked from blender.org: `<folder>/5.2/python/bin/python3.13`

On Windows a `python` that opens a shop window or prints nothing is a placeholder, not Python.

## Windows 10 or 11

In PowerShell. `winget` comes with Windows; if it is missing, install "App Installer" from the Microsoft Store.

```powershell
winget install --id BlenderFoundation.Blender --exact --version 5.2.3
winget install --id Gyan.FFmpeg --exact
winget install --id Python.Python.3.13 --exact
```

Then **close the terminal and the agent and open them again**: a window that was open before does not find the new programs. Winget may ask the person to agree to the terms of its source; that is their answer to give.

Work in Windows itself, not in WSL: there the graphics chip and the paths get in the way. Source: the manifests in github.com/microsoft/winget-pkgs (Blender 5.2.3 and 5.3.1, FFmpeg 9.1 "full", Python 3.13.17).

## Mac with an Apple chip

```sh
brew install --cask blender@lts
brew install ffmpeg
brew install python
```

No `brew`? Its one-line installer is on https://brew.sh. Without Homebrew: Blender from https://www.blender.org/download/lts/, dragged into Applications. If another Blender 5 is already in Applications, keep it; the two casks exclude each other. Macs with an Intel processor cannot run Blender 5. Source: formulae.brew.sh (blender@lts 5.2.6, Apple chips only; ffmpeg 9.1).

## Linux on an Intel or AMD processor

```sh
sudo snap install blender --channel=5.2lts/stable --classic
sudo apt-get install ffmpeg python3          # Debian, Ubuntu, Mint
sudo pacman -S ffmpeg python                 # Arch
```

- **Do not take Blender from `apt`:** Ubuntu 24.04 has 4.0 there, 22.04 has 3.0. Ubuntu 26.04 has 5.0, which should do.
- **No snap:** take the `.tar.xz` of Blender 5.2 LTS from https://www.blender.org/download/lts/ and unpack it in the home folder; `~/blender*/` is searched.
- **Fedora:** its own `ffmpeg-free` cannot write H.264. Switch on RPM Fusion (https://rpmfusion.org/Configuration), then `sudo dnf swap ffmpeg-free ffmpeg --allowerasing`.
- If Blender reports a missing shared library on Debian or Ubuntu, install just the one it names. For `libEGL.so.1` use `sudo apt-get install libegl1`, for `libGL.so.1` use `sudo apt-get install libgl1`. These are libraries, not graphics drivers.

Sources: api.snapcraft.io (blender, channel 5.2lts: 5.2.6, classic), packages.ubuntu.com, rpmfusion.org/Howto/Multimedia.

## Why Blender 5.2 and not the newest

The kit was made and tested with 5.2, the version Blender supports for longer (LTS). 5.3 is out and will probably work; the doctor only makes a note of it. Any other place: set the variable `BLENDER` to the full path of the program, `FFMPEG` likewise.

## The agent

Choose one. Follow the instructions for your system in [Claude Code](https://code.claude.com/docs/en/quickstart), [Codex CLI](https://learn.chatgpt.com/docs/codex/cli) or [Gemini CLI](https://geminicli.com/docs/get-started/installation/). Gemini CLI needs Node.js 20 or newer.

## The skills

Install all six together. Use one method per project.

| Method | Steps |
|---|---|
| Skills CLI | Install Node.js with npm and Git. Run `npx skills add aisarva-labs/thekitiki` and select all six skills. For a local copy use `npx skills add ./thekitiki` from its parent folder. |
| [Claude Code](https://code.claude.com/docs/en/plugins/install) 2.1.275 or later | In a session, run `/plugin install thekitiki --marketplace aisarva-labs/thekitiki`. |
| [Codex](https://developers.openai.com/plugins/build/plugins) | Run `codex plugin marketplace add aisarva-labs/thekitiki`, then `codex plugin add thekitiki@thekitiki` if your CLI supports it. Otherwise select The Kitiki in the desktop Plugins Directory. |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) | From the repository root, run `gemini skills link ./skills --scope workspace`. Keep the folder in place. |
| Manual | Open the downloaded repository and ask the agent to follow `skills/thekitiki/SKILL.md`. |

Set `DISABLE_TELEMETRY=1` before running `npx skills` to turn off its usage reports. The readiness check runs locally. If you choose Google speech, `speak.py` sends your script to Google. Use `--dry` to inspect the request offline.

## When it does not work

| What you see | What it is |
|---|---|
| Windows: "ffmpeg is not recognized" right after installing it | an old window: open a new one |
| The doctor says "on the processor" in automatic mode although there is a graphics chip | the driver of the chip's maker is missing or old. A remote desktop or a virtual machine also hides the chip |
| Mac: "Blender is damaged" or "cannot be opened" | an unfinished download: delete it and load it again from blender.org |
| Blender starts, the test picture never ends | too little free memory: close the browser, look with `doctor.py --no-draw` |
