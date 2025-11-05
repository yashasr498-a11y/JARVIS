# jarvis.py
import speech_recognition as sr
import pyttsx3
import webbrowser
import datetime
import os
import sys
import requests
import json
from dotenv import load_dotenv
import subprocess
import time

# Load optional environment variables (e.g., OPENAI_API_KEY, OPENWEATHER_API_KEY)
load_dotenv()

# ---------- CONFIG ----------
WAKE_WORD = "jarvis"          # Wake word to activate the assistant
VOICE_RATE = 150
VOICE_VOLUME = 1.0
USE_OPENAI = bool(os.getenv("OPENAI_API_KEY"))  # Optional: use OpenAI for smart replies if you set OPENAI_API_KEY
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")  # Optional: for weather queries
# ----------------------------

# Initialize speech engine (pyttsx3)
engine = pyttsx3.init()
engine.setProperty('rate', VOICE_RATE)
engine.setProperty('volume', VOICE_VOLUME)

# Optionally pick a voice (male/female). Index choice depends on your system.
voices = engine.getProperty('voices')
if voices:
    # Choose a default voice (0 or 1). You can change this index.
    engine.setProperty('voice', voices[0].id)




def speak(text: str):
    """Speak text aloud and also print it to console."""
    print("[Jarvis] " + text)
    engine.say(text)
    engine.runAndWait()


recognizer = sr.Recognizer()
microphone = sr.Microphone()


def listen_once(timeout=6, phrase_time_limit=10):
    """Listen from microphone once and return recognized text or None."""
    with microphone as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.6)
        print("Listening...")
        try:
            audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
        except sr.WaitTimeoutError:
            print("Listen timeout.")
            return None

    try:
        text = recognizer.recognize_google(audio)
        print("Heard:", text)
        return text.lower()
    except sr.UnknownValueError:
        print("Could not understand audio.")
        return None
    except sr.RequestError as e:
        print("Speech recognition error:", e)
        return None


# ---------- Utility command handlers ----------

def tell_time():
    now = datetime.datetime.now()
    speak("The time is " + now.strftime("%I:%M %p"))

def tell_date():
    today = datetime.date.today()
    speak("Today is " + today.strftime("%A, %B %d, %Y"))

def open_website(domain_or_query: str):
    if not domain_or_query:
        speak("Please tell me the website name or search query.")
        return
    # if looks like a domain, open directly
    if "." in domain_or_query:
        url = domain_or_query if domain_or_query.startswith("http") else "https://" + domain_or_query
    else:
        # treat as search
        url = "https://www.google.com/search?q=" + requests.utils.requote_uri(domain_or_query)
    webbrowser.open(url)
    speak(f"Opening {domain_or_query}")

def google_search(query: str):
    if not query:
        speak("What should I search for?")
        return
    url = "https://www.google.com/search?q=" + requests.utils.requote_uri(query)
    webbrowser.open(url)
    speak(f"Searching Google for {query}")

def play_music(folder_path: str = None):
    """Play a random song from folder (platform dependent)."""
    if not folder_path:
        # default music folder
        folder_path = os.path.expanduser("~/Music")
    if not os.path.exists(folder_path):
        speak("Music folder not found.")
        return
    files = [f for f in os.listdir(folder_path) if f.lower().endswith(('.mp3', '.wav', '.m4a'))]
    if not files:
        speak("No audio files found in the folder.")
        return
    # pick first file (or random if you want)
    song = os.path.join(folder_path, files[0])
    speak(f"Playing {files[0]}")
    if sys.platform == "win32":
        os.startfile(song)
    elif sys.platform == "darwin":
        subprocess.call(["open", song])
    else:
        subprocess.call(["xdg-open", song])

def make_note(content: str):
    filename = os.path.join(os.path.expanduser("~"), "jarvis_notes.txt")
    with open(filename, "a", encoding="utf-8") as f:
        timestamp = datetime.datetime.now().isoformat()
        f.write(f"{timestamp} - {content}\n")
    speak("Note saved.")

def shutdown_system():
    speak("Shutting down system in 10 seconds. Say 'cancel shutdown' to stop.")
    try:
        if sys.platform == "win32":
            subprocess.call(["shutdown", "/s", "/t", "10"])
        elif sys.platform == "darwin" or sys.platform.startswith("linux"):
            subprocess.call(["sudo", "shutdown", "-h", "+0"])  # needs sudo privileges
    except Exception as e:
        speak("I could not execute shutdown. " + str(e))

def cancel_shutdown():
    if sys.platform == "win32":
        subprocess.call(["shutdown", "/a"])
        speak("Shutdown cancelled.")
    else:
        # On Linux/mac, cancelling a shutdown requires tracking or sudo. We'll just inform user.
        speak("Unable to cancel shutdown automatically on this platform. If you scheduled it manually, cancel it yourself.")

def get_weather(city: str):
    if not OPENWEATHER_API_KEY:
        speak("Weather feature requires an OpenWeatherMap API key. Add OPENWEATHER_API_KEY to environment variables.")
        return
    if not city:
        speak("Please tell me the city name.")
        return
    try:
        url = f"https://api.openweathermap.org/data/2.5/weather?q={requests.utils.requote_uri(city)}&appid={OPENWEATHER_API_KEY}&units=metric"
        r = requests.get(url, timeout=6)
        data = r.json()
        if data.get("cod") != 200:
            speak("I could not get weather for that city.")
            return
        desc = data["weather"][0]["description"]
        temp = data["main"]["temp"]
        speak(f"The weather in {city} is {desc} with a temperature of {temp} degree Celsius.")
    except Exception as e:
        speak("Weather fetch error: " + str(e))

# Optional: small wrapper that calls OpenAI if enabled (requires OPENAI_API_KEY).
def openai_reply(prompt: str, max_tokens=150):
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        return "OpenAI key not set."
    try:
        # Minimal usage via OpenAI REST API to keep dependencies small.
        # NOTE: Replace "gpt-4o-mini" below with any model you have access to.
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {key}"
        }
        body = {
            "model": "gpt-4o-mini",  # change if needed
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens
        }
        response = requests.post("https://api.openai.com/v1/chat/completions", headers=headers, json=body, timeout=10)
        data = response.json()
        choice = data.get("choices", [{}])[0]
        message = choice.get("message", {}).get("content", "")
        return message or "I couldn't get a response from OpenAI."
    except Exception as e:
        return f"OpenAI request failed: {e}"

# ---------- Command dispatcher ----------
def handle_command(command: str):
    if not command:
        return
    # Basic keyword-based routing (you can make this more advanced)
    if "time" in command:
        tell_time()
    elif "date" in command or "day" in command:
        tell_date()
    elif command.startswith("open "):
        target = command.replace("open ", "", 1).strip()
        open_website(target)
    elif command.startswith("search "):
        query = command.replace("search ", "", 1).strip()
        google_search(query)
    elif "play music" in command or "play song" in command:
        # optionally extract path or just play default music
        play_music()
    elif command.startswith("note ") or command.startswith("remember "):
        content = command.split(" ", 1)[1]
        make_note(content)
    elif "shutdown" in command and "cancel" not in command:
        shutdown_system()
    elif "cancel shutdown" in command or "cancel" in command and "shutdown" in command:
        cancel_shutdown()
    elif "weather" in command:
        # e.g., "what's the weather in bangalore"
        parts = command.split("in")
        city = parts[-1].strip() if len(parts) > 1 else ""
        get_weather(city)
    elif "who are you" in command or "what are you" in command:
        speak("I am Jarvis, your assistant. How can I help?")
    elif "quit" in command or "exit" in command or "goodbye" in command:
        speak("Goodbye. Shutting down my system control. See you later.")
        sys.exit(0)
    else:
        # fallback: optionally call OpenAI for a reply if configured, otherwise a simple response
        if USE_OPENAI:
            speak("Thinking...")
            reply = openai_reply(command)
            speak(reply)
        else:
            speak("I did not understand that. I can open websites, tell time, take notes, or search the web. Try saying 'search' followed by something.")


# ---------- Main loop ----------
def main():
    speak("Jarvis online. Say 'Jarvis' to wake me.")
    while True:
        text = listen_once(timeout=8, phrase_time_limit=6)
        if text is None:
            # no input; loop
            continue
        # check for wake word
        if WAKE_WORD in text:
            # optionally strip wake word
            # get the rest of the command after wake word
            cmd = text.split(WAKE_WORD, 1)[1].strip()
            if not cmd:
                # if nothing after wake word, prompt for command
                speak("Yes? What can I do for you?")
                cmd = listen_once(timeout=8, phrase_time_limit=10)
            # if still None, go back to listening
            if cmd is None:
                continue
            # handle command
            handle_command(cmd)
        else:
            # wake word not present; you can change behaviour to always process
            print("Wake word not detected in:", text)
            # optionally, you could still handle direct commands (uncomment)
            # handle_command(text)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        speak("Jarvis shutting down. Bye.")
    except Exception as e:
        print("Unhandled error:", e)
        speak("I encountered an error and must stop. See console for details.")
