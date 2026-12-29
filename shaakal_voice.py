"""
Shaakal - a voice assistant
Install:  pip install SpeechRecognition pyttsx3 pyaudio wikipedia pyjokes requests anthropic
(anthropic is optional - only needed for the AI brain fallback)
"""

import os
import re
import ast
import operator
import datetime
import threading
import webbrowser
import random

import speech_recognition as sr
import pyttsx3

# ---------------- Settings ----------------
NAME = "Shaakal"
WAKE_WORD = "shaakal"          # say "Shaakal, what's the time"
USE_WAKE_WORD = False          # set True to only respond after the wake word
VOICE_INDEX = 0                # 0 / 1 depending on your system voices
RATE = 175
NOTES_FILE = "shaakal_notes.txt"
DEFAULT_CITY = "Pune"

# Optional AI brain: set ANTHROPIC_API_KEY in your environment to enable
AI_MODEL = "claude-sonnet-5-5"

recognizer = sr.Recognizer()
speak_lock = threading.Lock()
memory = {"name": None}


# ---------------- Voice I/O ----------------
def speak(text):
    """Speak text aloud and print it. Engine is re-created each call to avoid
    the pyttsx3 bug where it goes silent after the first sentence."""
    print(f"{NAME} says: {text}")
    with speak_lock:
        engine = pyttsx3.init()
        voices = engine.getProperty("voices")
        if voices and VOICE_INDEX < len(voices):
            engine.setProperty("voice", voices[VOICE_INDEX].id)
        engine.setProperty("rate", RATE)
        engine.say(text)
        engine.runAndWait()
        engine.stop()


def calibrate():
    try:
        with sr.Microphone() as source:
            print("Calibrating microphone, stay quiet...")
            recognizer.adjust_for_ambient_noise(source, duration=1)
        recognizer.dynamic_energy_threshold = True
        return True
    except OSError:
        speak("No microphone detected. Please check your device settings.")
        return False


def listen():
    """Listen once and return recognized text (lowercase), or ''."""
    try:
        with sr.Microphone() as source:
            print("🎤 Listening...")
            audio = recognizer.listen(source, timeout=6, phrase_time_limit=8)
        command = recognizer.recognize_google(audio)
        print(f"You said: {command}")
        return command.lower()
    except sr.WaitTimeoutError:
        pass                                  # silence: stay quiet
    except sr.UnknownValueError:
        print("(didn't catch that)")
    except sr.RequestError:
        speak("Network issue while recognizing your voice.")
    except OSError:
        speak("Microphone error.")
    return ""


# ---------------- Skills ----------------
def greet():
    hour = datetime.datetime.now().hour
    part = "morning" if hour < 12 else "afternoon" if hour < 17 else "evening"
    speak(f"Good {part}! I am {NAME}. How can I help you?")


def tell_time(_):
    speak(datetime.datetime.now().strftime("It's %I:%M %p"))


def tell_date(_):
    speak(datetime.datetime.now().strftime("Today is %A, %d %B %Y"))


SITES = {
    "youtube": "https://youtube.com",
    "google": "https://google.com",
    "github": "https://github.com",
    "gmail": "https://mail.google.com",
    "instagram": "https://instagram.com",
    "whatsapp": "https://web.whatsapp.com",
    "stack overflow": "https://stackoverflow.com",
    "chatgpt": "https://chatgpt.com",
}


def open_site(cmd):
    for name, url in SITES.items():
        if name in cmd:
            webbrowser.open(url)
            speak(f"Opening {name}")
            return
    speak("I don't know that website yet.")


def search_google(cmd):
    query = re.sub(r".*(search for|search|google)\s*", "", cmd).strip()
    if not query:
        speak("What should I search for?")
        query = listen()
    if query:
        webbrowser.open(f"https://www.google.com/search?q={query.replace(' ', '+')}")
        speak(f"Here are the results for {query}")


def play_youtube(cmd):
    query = re.sub(r".*play\s*", "", cmd).replace("on youtube", "").strip()
    if query:
        webbrowser.open(f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}")
        speak(f"Playing {query} on YouTube")
    else:
        speak("What should I play?")


def wiki(cmd):
    topic = re.sub(r".*(who is|what is|tell me about|wikipedia)\s*", "", cmd).strip()
    if not topic:
        speak("What topic?")
        return
    try:
        import wikipedia
        speak(f"Searching Wikipedia for {topic}")
        speak(wikipedia.summary(topic, sentences=2, auto_suggest=False))
    except Exception:
        # fall back to the AI brain if Wikipedia fails
        if not ask_ai(cmd):
            speak(f"Sorry, I couldn't find anything about {topic}.")


def joke(_):
    try:
        import pyjokes
        speak(pyjokes.get_joke())
    except ImportError:
        speak("Why do programmers prefer dark mode? Because light attracts bugs.")


def weather(cmd):
    m = re.search(r"weather (?:in|at|for) ([a-z ]+)", cmd)
    city = m.group(1).strip() if m else DEFAULT_CITY
    try:
        import requests
        r = requests.get(f"https://wttr.in/{city}?format=%C+%t+humidity+%h", timeout=6)
        speak(f"Weather in {city}: {r.text.strip()}")
    except Exception:
        speak("I couldn't get the weather right now.")


# Safe calculator (no eval)
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg,
       ast.Mod: operator.mod}
WORDS = {"plus": "+", "minus": "-", "times": "*", "multiplied by": "*",
         "into": "*", "x": "*", "divided by": "/", "by": "/",
         "to the power of": "**", "power": "**", "mod": "%"}


def _eval(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        return OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
        return OPS[type(node.op)](_eval(node.operand))
    raise ValueError


def calculate(cmd):
    expr = re.sub(r".*(calculate|what is|what's)\s*", "", cmd)
    for w in sorted(WORDS, key=len, reverse=True):
        expr = re.sub(rf"\b{w}\b", WORDS[w], expr)
    expr = re.sub(r"[^0-9+\-*/%.() ]", "", expr)
    try:
        result = _eval(ast.parse(expr, mode="eval").body)
        result = round(result, 4) if isinstance(result, float) else result
        speak(f"The answer is {result}")
    except Exception:
        speak("I couldn't calculate that.")


def take_note(cmd):
    note = re.sub(r".*(take a note|note that|remember that|write down)\s*", "", cmd).strip()
    if not note:
        speak("What should I write down?")
        note = listen()
    if note:
        with open(NOTES_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.datetime.now():%Y-%m-%d %H:%M}] {note}\n")
        speak("Noted.")


def read_notes(_):
    if not os.path.exists(NOTES_FILE):
        speak("You have no notes yet.")
        return
    with open(NOTES_FILE, encoding="utf-8") as f:
        lines = f.readlines()[-5:]
    speak(f"Your last {len(lines)} notes are:")
    for line in lines:
        speak(line.split("] ", 1)[-1])


def set_timer(cmd):
    m = re.search(r"(\d+)\s*(second|minute|hour)", cmd)
    if not m:
        speak("Say something like: set a timer for 5 minutes.")
        return
    n, unit = int(m.group(1)), m.group(2)
    secs = n * {"second": 1, "minute": 60, "hour": 3600}[unit]
    reason = re.search(r"to (.+)", cmd)
    msg = f"Reminder: {reason.group(1)}" if reason else f"Your {n} {unit} timer is done!"
    threading.Timer(secs, speak, args=[msg]).start()
    speak(f"Timer set for {n} {unit}{'s' if n > 1 else ''}.")


def remember_name(cmd):
    name = re.sub(r".*my name is\s*", "", cmd).strip().title()
    memory["name"] = name
    speak(f"Nice to meet you, {name}!")


def who_am_i(_):
    speak(f"You are {memory['name']}." if memory["name"] else "You haven't told me your name yet.")


def about(_):
    speak(f"I am {NAME}, your personal voice assistant. I can tell time, search, "
          "play music, check weather, do math, take notes, set timers, and answer questions.")


def flip_coin(_):
    speak(f"It's {random.choice(['heads', 'tails'])}.")


def roll_dice(_):
    speak(f"You rolled a {random.randint(1, 6)}.")


# ---------------- AI brain (optional) ----------------
ai_history = []


def ask_ai(question):
    """Answer anything using Claude if ANTHROPIC_API_KEY is set. Returns True if answered."""
    if not os.getenv("ANTHROPIC_API_KEY"):
        return False
    try:
        import anthropic
        client = anthropic.Anthropic()
        ai_history.append({"role": "user", "content": question})
        resp = client.messages.create(
            model=AI_MODEL,
            max_tokens=200,
            system=f"You are {NAME}, a friendly voice assistant. Answer in 1-3 short "
                   "spoken sentences. No markdown, lists or emojis.",
            messages=ai_history[-10:],
        )
        answer = resp.content[0].text
        ai_history.append({"role": "assistant", "content": answer})
        speak(answer)
        return True
    except Exception as e:
        print("AI error:", e)
        return False


# ---------------- Command router ----------------
# Order matters: more specific patterns first.
COMMANDS = [
    (r"\b(time)\b", tell_time),
    (r"\b(date|day is it|today)\b", tell_date),
    (r"\bplay\b", play_youtube),
    (r"\bopen\b", open_site),
    (r"\b(search|google)\b", search_google),
    (r"\bweather\b", weather),
    (r"\b(timer|remind me)\b", set_timer),
    (r"\b(read|show) (my )?notes\b", read_notes),
    (r"\b(take a note|note that|remember that|write down)\b", take_note),
    (r"\bmy name is\b", remember_name),
    (r"\bwhat'?s my name|who am i\b", who_am_i),
    (r"\bjoke\b", joke),
    (r"\b(flip a coin|toss)\b", flip_coin),
    (r"\b(roll a dice|roll dice|roll a die)\b", roll_dice),
    (r"\b(who are you|what can you do|your name)\b", about),
    (r"\d+\s*(plus|minus|times|x|into|divided|power|mod|[+\-*/])\s*\d+", calculate),
    (r"\bcalculate\b", calculate),
    (r"\b(who is|what is|tell me about|wikipedia)\b", wiki),
]


def handle(cmd):
    for pattern, func in COMMANDS:
        if re.search(pattern, cmd):
            func(cmd)
            return
    if not ask_ai(cmd):
        speak("I don't know that one yet. Try asking something else.")


def is_exit(cmd):
    words = cmd.split()
    return any(w in words for w in ("stop", "exit", "quit", "bye", "goodbye"))


# ---------------- Main ----------------
def main():
    if not calibrate():
        return
    greet()
    if os.getenv("ANTHROPIC_API_KEY"):
        print("🧠 AI brain enabled.")
    while True:
        cmd = listen()
        if not cmd:
            continue
        if USE_WAKE_WORD:
            if WAKE_WORD not in cmd:
                continue
            cmd = cmd.replace(WAKE_WORD, "").strip(" ,")
            if not cmd:
                speak("Yes?")
                cmd = listen()
                if not cmd:
                    continue
        if is_exit(cmd):
            speak(f"Goodbye! {NAME} shutting down.")
            break
        handle(cmd)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        speak("Shutting down.")