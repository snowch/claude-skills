# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["mlx-audio; sys_platform == 'darwin' and platform_machine == 'arm64'", "kokoro-onnx==0.4.9; sys_platform != 'darwin' or platform_machine != 'arm64'", "misaki[en]; sys_platform == 'darwin' and platform_machine == 'arm64'", "en_core_web_sm @ https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl ; sys_platform == 'darwin' and platform_machine == 'arm64'"]
# ///
"""Show how Kokoro will pronounce the narration, before listening to it.

Usage: phonemes.py WORKDIR [scene_id ...] [--all]

By default prints only the words most likely to go wrong: names, acronyms, numbers, mixed case and
words with digits or punctuation inside. --all prints every word. Fix a bad one in the scene's "say"
by respelling it ("Jason", "S D K", "Tess") or with exact phonemes: [Croissant](/kɹwɑːsˈɒnt/).

Heteronyms (read, lives, live, record(s), permit(s), used, ...: one spelling, two sounds) are always listed, with the sound
Kokoro chose and the exact pin for each meaning, worked out on this machine: Kokoro guesses the meaning
from the grammar and sometimes gets it wrong ("You read the table" came out as "red"), and Whisper writes
the same word either way, so asr.py can't catch it. Pin every one in "say", e.g. [read](/ɹˈɛd/); a pinned
one is listed as pinned.
"""
import json, os, re, sys
from speech_backend import SpeechBackend

args = [a for a in sys.argv[1:] if not a.startswith("--")]
if not args: sys.exit(__doc__)
W, ids, every = os.path.abspath(args[0]), set(args[1:]), "--all" in sys.argv
p = SpeechBackend()
risky = re.compile(r"[A-Z].*[A-Z]|\d|[a-z][A-Z]|^[A-Z]|[-_./]")

# Heteronyms: each meaning, and a sample whose word (the heteronym, or a respelling where Kokoro never
# says that meaning: "led", "rau") gives that meaning's phonemes on this machine's Kokoro.
HETERONYMS = {
    "read": [("past, 'red'", "I have read it."), ("present, 'reed'", "I will read it.")],
    "lives": [("verb, rhymes with gives", "She lives here."), ("noun, 'l-eye-vs'", "Their lives matter.")],
    "live": [("verb, rhymes with give", "They live here."), ("adjective, 'l-eye-v'", "A live demo.")],
    "lead": [("verb, 'leed'", "They lead the team."), ("the metal, 'led'", "led")],
    "close": [("verb, 'cloze'", "Please close it."), ("near, 'cloce'", "It is close by.")],
    "record": [("noun, REC-ord", "A new record."), ("verb, re-CORD", "We record it.")],
    "present": [("noun or adjective, PREZ-ent", "The present day."), ("verb, pre-ZENT", "We present it.")],
    "content": [("noun, CON-tent", "The content is here."), ("adjective, con-TENT", "They are content.")],
    "object": [("noun, OB-ject", "An object store."), ("verb, ob-JECT", "They object to it.")],
    "use": [("noun, 'yoos'", "The use of it."), ("verb, 'yooz'", "We use it.")],
    "minute": [("time, MIN-it", "One minute."), ("tiny, my-NUTE", "A minute detail.")],
    "project": [("noun, PROJ-ect", "The project."), ("verb, pro-JECT", "We project it.")],
    "produce": [("noun, PRO-duce", "Fresh produce."), ("verb, pro-DUCE", "We produce it.")],
    "permit": [("noun, PER-mit", "A permit."), ("verb, per-MIT", "We permit it.")],
    "refuse": [("noun, REF-use", "Collect the refuse."), ("verb, re-FUSE", "They refuse it.")],
    "wind": [("air, 'wind'", "The wind blows."), ("turn, 'wynd'", "We wind it up.")],
    "tear": [("crying, 'teer'", "A tear fell."), ("rip, 'tair'", "Do not tear it.")],
    "row": [("line or boat, 'roe'", "A row of seats."), ("argument, rhymes with cow", "rau")],
    "wound": [("injury, 'woond'", "A deep wound."), ("turned, rhymes with sound", "He wound the clock.")],
    # other forms: only the ones whose two meanings sound different
    "records": [("noun, REC-ords", "Ten million records."), ("verb, re-CORDS", "It records each call.")],
    "permits": [("noun, PER-mits", "The permits are checked."), ("verb, per-MITS", "It permits access.")],
    "objects": [("noun, OB-jects", "The objects are stored."), ("verb, ob-JECTS", "Nobody objects to it.")],
    "projects": [("noun, PROJ-ects", "Our projects are here."), ("verb, pro-JECTS", "It projects the data.")],
    "presents": [("noun, PREZ-ents", "prezzents"), ("verb, pre-ZENTS", "She presents the results.")],
    "uses": [("noun, 'yoos-iz'", "yooses"), ("verb, 'yooz-iz'", "It uses the cluster.")],
    "used": [("'yoozd': we used it, a used car", "We used the cluster."), ("'used to', 'yoost'", "We used to do it by hand.")],
    "winds": [("air, 'winds'", "The winds blow."), ("turns, 'wynds'", "It winds the cable.")],
    "tears": [("crying, 'teers'", "Tears fell."), ("rips, 'tairs'", "It tears the sheet.")],
}
_pins = {}


def pins(word):
    """[(meaning, phonemes)] for a heteronym, from its samples on this machine's Kokoro."""
    if word not in _pins:
        got = []
        for meaning, sample in HETERONYMS[word]:
            toks = p.phonemes(sample)
            want = word if any(t.lower() == word for t, _ in toks) else sample.split()[0].strip(".").lower()
            ph = next((ph for t, ph in toks if t.lower() == want), "")
            got.append((meaning, ph))
        _pins[word] = got
    return _pins[word]


hetero = []
for s in json.load(open(f"{W}/scenes.json")):
    if ids and s["id"] not in ids: continue
    say = re.sub(r"\[pause[^\]]*\]", " ", s.get("say", s["text"]))   # pauses are silence, not words
    toks = p.phonemes(say)
    show = [f"{text} /{phonemes}/" for text, phonemes in toks if every or risky.search(text)]
    if show: print(f"[{s['id']}]  " + "   ".join(show))
    pinned = {w.lower() for w in re.findall(r"\[([^\]]+)\]\(/", say)}
    for text, phonemes in toks:
        w = text.lower()
        if w in HETERONYMS:
            hetero.append((s["id"], text, phonemes, w in pinned, say))
if hetero:
    print("\nHeteronyms: one spelling, two sounds. Check each against what the sentence means, and pin it in "
          "\"say\" (asr.py can't hear the difference):")
    for sid, text, phonemes, pinned, say in hetero:
        if pinned:
            print(f"  [{sid}] {text} /{phonemes}/  pinned")
            continue
        senses = pins(text.lower())
        chose = next((m for m, ph in senses if ph == phonemes), "neither listed meaning")
        print(f"  [{sid}] {text} /{phonemes}/  Kokoro chose: {chose}. In: \"{say.strip()}\"")
        for meaning, ph in senses:
            print(f"        {meaning:32} [{text}](/{ph}/)")
