# SPDX-License-Identifier: GPL-3.0-or-later
"""script.txt -> voice/take.wav, spoken by Google's speech model through the person's own key. Then run timing.py.

  python speak.py films/x --voice Kore [--style "calm, close, a little amused"] [--dry]

The key is read from GEMINI_API_KEY, or from a .env file in this folder, the film's folder or one above it, and is never printed.
A free key: https://aistudio.google.com/apikey . --dry shows what would be sent and sends nothing.
"""
import argparse
import base64
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODEL = "gemini-3.8-flash-tts"


def key(film):
    if os.environ.get("GEMINI_API_KEY"):
        return os.environ["GEMINI_API_KEY"].strip()
    for folder in dict.fromkeys([Path.cwd(), film.resolve(), *film.resolve().parents]):
        file = folder / ".env"
        if file.is_file():
            found = re.search(r"^\s*(?:export\s+)?GEMINI_API_KEY\s*=\s*[\"']?([^\s\"'#]+)", file.read_text(encoding="utf-8-sig"), re.M)
            if found:
                return found[1]
    sys.exit("No GEMINI_API_KEY. Make a free key at https://aistudio.google.com/apikey and write GEMINI_API_KEY=... into a file named .env")


def words(text):
    return set(re.findall(r"\w{4,}", text.casefold()))


def request(script, voice, style):
    """One take for the whole script: line after line in one text, so that the voice does not begin anew at every line."""
    text = {"type": "text", "text": " ".join(script)}
    if style:
        text["annotations"] = [{"type": "speech_metadata", "style": style}]
    return {"model": MODEL, "input": [{"type": "user_input", "content": [text]}], "response_format": {"type": "audio"},
            "generation_config": {"speech_config": [{"voice": voice}]}}


def ask(body, secret):
    call = urllib.request.Request(URL, json.dumps(body).encode("utf-8"), {"Content-Type": "application/json", "x-goog-api-key": secret})
    for wait in (5, 20, 0):
        try:
            with urllib.request.urlopen(call, timeout=300) as answer:
                return json.load(answer)
        except urllib.error.HTTPError as error:
            try:
                said = json.load(error).get("error", {}).get("message", "")
            except (ValueError, AttributeError):
                said = ""
            said = said.replace(secret, "(key)").strip()[:300]
            if error.code not in (429, 500, 503) or not wait:
                hint = {400: "the request or the key is wrong", 401: "the key is not accepted", 403: "the key may not use this model, or not in this country",
                        404: "the model has a new name: look at https://aistudio.google.com/docs/speech-generation", 429: "the free amount is used up for now: wait, or record the voice"}
                sys.exit(f"Google answered {error.code}: {hint.get(error.code, 'try again later')}. {said}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            if not wait:
                sys.exit(f"No connection to Google: {getattr(error, 'reason', error)}")
        print(f"trying again in {wait} s", flush=True)
        time.sleep(wait)


def sound(answer):
    """The last block of sound in the answer: a WAV file, by the page of the service."""
    blocks = [c for s in answer.get("steps", []) if s.get("type", "model_output") == "model_output" for c in s.get("content") or [] if c.get("type") == "audio" and c.get("data")]
    if not blocks:
        sys.exit("The answer holds no sound. " + json.dumps(answer)[:300])
    return base64.b64decode(blocks[-1]["data"])


def main():
    ap = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    ap.add_argument("film", type=Path)
    ap.add_argument("--voice", default="Kore")
    ap.add_argument("--style", default="")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    file = a.film / "script.txt"
    if not file.exists():
        sys.exit(f"{file} is missing: one spoken sentence per line.")
    script = [x.strip() for x in file.read_text(encoding="utf-8-sig").splitlines() if x.strip()]
    both = words(a.style) & words(" ".join(script))
    if both:
        sys.exit(f"--style shares words with the script ({', '.join(sorted(both))}). The voice sometimes speaks the direction aloud, and then nobody can tell. Use other words.")
    body = request(script, a.voice, a.style)
    if a.dry:
        print(json.dumps(body, ensure_ascii=False, indent=1))
        return
    folder = a.film / "voice"
    folder.mkdir(exist_ok=True)
    others = [f.name for f in folder.iterdir() if f.name != "take.wav" and not f.name.startswith(".")]
    if others:
        sys.exit(f"{folder} already holds {others[0]}. Move the person's recordings away first; they are worth more than a made voice.")
    data = sound(ask(body, key(a.film)))
    part, out = folder / ".part-take.wav", folder / "take.wav"
    if data[:4] == b"RIFF":
        part.write_bytes(data)
    else:                                               # bare samples: 24000 a second, 16 bit, mono
        with wave.open(str(part), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(24000)
            w.writeframes(data)
    if out.exists():
        out.replace(folder / ".take-before.wav")        # a take somebody liked is not lost
    part.replace(out)
    timing = Path(__file__).with_name("timing.py")
    print(f'{out}. Listen to the whole take. Then run "{sys.executable}" "{timing}" "{a.film}"')


if __name__ == "__main__":
    main()
