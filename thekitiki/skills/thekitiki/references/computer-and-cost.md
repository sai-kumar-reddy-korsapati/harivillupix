# What computer, what cost

Everything here was read on **2026-12-28**. Prices are in US dollars without tax; they differ by country and change. Before the person pays anything, they look at the price on the maker's own page. Tell them only the part they asked about, in their own language, and run the doctor instead of guessing about their computer.

## In four sentences

Blender, ffmpeg, Python and these skills are free, also for paid work. The agent usually costs a monthly plan, from $20; there are free ways in, with small limits. The voice costs nothing if the person speaks it. The other price is time: hours of drawing on their own computer.

## The computer

| | At least | Comfortable |
|---|---|---|
| Memory | 8 GB | 32 GB |
| Processor | 4 cores, 64 bit | 8 cores |
| Graphics chip | 2 GB of its own memory | 8 GB |
| System | Windows 10 or 11, macOS 13, Linux from about 2018 (glibc 2.28) | |
| Mac | Apple chip, M1 or newer | |
| Free disk | 8 GB for one film (our estimate) | 30 GB |

Memory, processor, graphics and system: Blender's page https://www.blender.org/download/requirements/, read through a search engine because the page turns programs away; look yourself if it is close. **A phone, a tablet or a Chromebook cannot do it.**

**Without a usable graphics chip** Blender draws on the processor. It works, but slowly: with 30 seconds for the roughest small picture, a minute of film (1440 pictures) takes 12 hours in its rough form and about 12 days at full size. The doctor works this out for the computer it runs on. What is sensible then:

1. script, facts, voice, shot list and single pictures here, the long drawing on somebody's better computer: the film folder can be copied as it is;
2. or a film of 15 to 20 seconds, left to draw overnight;
3. or a rented computer with a graphics chip, by the hour. We have not tried any.

EEVEE, the fast way of drawing, needs a graphics chip and Blender has no plan to change that (Blender manual, EEVEE, Limitations). It also does not run on Windows without a screen.

## The agent

| Plan | Price a month | What it means here |
|---|---|---|
| Claude Free | $0 | no Claude Code |
| Claude Pro | $20, or $200 for a year | the cheapest with Claude Code. A limit every five hours and one every week, shared with the chat: expect to wait and go on |
| Claude Max | $100 | five times Pro |
| Claude Ultra | $200 | ten times Pro a week, no five-hour limit for verified accounts |
| ChatGPT Free, Go | $0, $8 | a little Codex, in the desktop app only, with a smaller model |
| ChatGPT Plus | $20 | Codex in the terminal, the editor and the web, for "a few focused coding sessions each week" |
| ChatGPT Pro | from $100 | much more of the same |
| Google Antigravity, Free | $0 | a weekly limit, smaller Gemini models |

Sources: claude.com/pricing, code.claude.com/docs/en/setup, learn.chatgpt.com/docs/pricing, antigravity.google/docs/plans.

**How many films a plan gives, nobody can promise.** We work with the largest plans and have not measured a film on a $20 plan. Because every step leaves files, a film can be spread over several days. An API key instead of a plan is paid by use, without a ceiling unless the person sets one.

**Try before paying:** the doctor and its small film need almost no agent at all.

## The voice

| Way | Price | Know this |
|---|---|---|
| The person speaks | $0 | a phone in a quiet room is enough; the best choice for a first film |
| Google AI Studio, free tier (Gemini 3.8 Flash TTS) | $0 | listed as free of charge; Google uses what you send to improve its products. We did not find the daily limit |
| The same, paid | about $0.014 for a minute, $0.027 from 2027-01-01 | $9, then $18 per million audio tokens, plus a trace for the text; ten tries are ten times that |

Source: https://aistudio.google.com/docs/pricing.

- **Google Cloud's $300 trial does not pay for Gemini voices** for anybody who signed up or upgraded on or after 2026-11-16, and never for the Gemini API in AI Studio (docs.cloud.google.com/free/docs/free-cloud-features).
- **Set a budget alert before the first paid call.** It warns; it does not stop anything. Never leave a paid service in a loop without a counter. We once got a bill of about $150 that way (seen).
- **Never a second account or project to get around a limit.** It breaks the terms and can cost the person the account. Wait, record the voice, or pay.

## Time for one film of about a minute

| Part | Time | From |
|---|---|---|
| Story and fact check | an evening, much of it reading and deciding | our work |
| Building the world | several hours of the agent, over one or more days | seen: about 6 hours for one of our better films, with a finished kit and a large model |
| Rough film, 540x960 | about half an hour | seen: 26 minutes on an Apple M4 |
| Final film, 1080x1920 | one to five hours, best overnight | seen: 4 to 5 hours for full films on an Apple M4 with 32 GB |
| The same without a graphics chip | days | see above |
| The person | an hour or two: yes to the story, to three pictures, to the rough film | |

The doctor measures the drawing times on the computer it runs on. A first film will be clear but plain; people are the weakest part of the picture. No plan and no computer buys views.

## Answer to "is my computer ready, and what will it cost me?"

After permission to draw, run `python3 skills/thekitiki/scripts/doctor.py` from the repository root, then answer in under 120 words: ready or not, and the one thing to repair first; how long a one-minute film draws here; what is free; what they pay at least and what they already have (they are talking to an agent, so perhaps the plan is there); the next small step. No list of every plan.
