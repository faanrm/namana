# Namana: Everyday Voice Assistant

Namana is a voice-first everyday assistant that understands natural requests, repeats what it understood, asks for confirmation before acting, and saves everything to a simple JSON file.

## Features
- **Reminders & Notes**: Create reminders with times and save quick notes.
- **Shopping List**: Add, remove, and read items on your shopping list.
- **Weather Forecast**: Check demo weather for today, tomorrow, or the weekend.
- **Nearby Places**: Find nearby pharmacies, groceries, hospitals, and bakeries (fixed demo position).
- **Object Memory**: Tell Namana where you put an object (e.g., *"I put my keys on the kitchen table"*) and ask later (*"Where are my keys?"*).
- **Confirmation Before Every Action**: Namana always repeats what it understood and waits for your approval.
- **Safety Limits**: Refuses medical diagnoses and blocks unapproved messages/payments.

## Quick Start

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

### Run the Streamlit Web/Voice App
```bash
.venv/bin/streamlit run app.py
```

### Run the REST API (for Mobile APK)
```bash
.venv/bin/uvicorn api:app --host 0.0.0.0 --port 8000
```

### Optional: Enable LLM Function Calling
Set `OPENAI_API_KEY` in your environment to use OpenAI function calling. Without an API key, Namana automatically uses its built-in offline intent parser.

## Running Tests
```bash
python3 -m unittest discover -s tests -v
```
