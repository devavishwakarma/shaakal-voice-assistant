# 🎙️ Shaakal – Python Voice Assistant

A voice assistant that listens to your commands and talks back. It works offline for basic skills and can optionally use Claude AI to answer anything else.

## ✨ Features
- Tells time and date
- Opens websites and searches Google
- Plays songs on YouTube
- Weather for any city
- Safe voice calculator (no `eval`)
- Takes and reads notes
- Timers and reminders
- Wikipedia answers, jokes, coin flip, dice roll
- Remembers your name
- Optional wake word mode
- Optional AI brain (Claude) for any question it can't handle

## 🛠️ Tech Stack
Python, SpeechRecognition, pyttsx3, PyAudio, Wikipedia API, wttr.in, Anthropic API

## 🚀 Run it
```bash
pip install -r requirements.txt
python shaakal_voice.py
```

To enable the AI brain, set your API key first:
```bash
set ANTHROPIC_API_KEY=your_key_here     # Windows
```

## 🗣️ Try saying
- "What's the time?"
- "Play Arijit Singh on YouTube"
- "Weather in Mumbai"
- "What is 25 times 4"
- "Take a note buy tractor oil"
- "Set a timer for 5 minutes"