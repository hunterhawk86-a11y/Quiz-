# Telegram Quiz Publisher Bot

This bot converts formatted text into native Telegram quiz polls in the same chat.

## Quiz format

```text
? What is the capital of England?
a) Paris
b) London
c) Rome
d) Madrid
answer: b
```

You can also use `javob: b` or put `+` before the correct option:

```text
? What is 2 + 2?
a) 3
+b) 4
c) 5
```

For more than one correct answer, use `answer: a, c`. An optional explanation can be added with `explanation:` or `izoh:`. You can send several quizzes in one message or upload a UTF-8 `.txt` file.

## Deploy on Railway

1. Create a new GitHub repository.
2. Upload every file from this folder. `Dockerfile` must be at the top level of the repository.
3. In Railway, choose **New Project → Deploy from GitHub repo**.
4. Select the new repository.
5. Open **Variables** and add:

   ```text
   BOT_TOKEN=your_private_BotFather_token
   ```

6. Deploy the service. No volume or database is needed.
7. Open your new bot in Telegram, send `/start`, then send a formatted quiz.

Never upload the real token to GitHub or send it in a chat. If it is exposed, revoke it in @BotFather and create a new one.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export BOT_TOKEN="your_private_token"
python bot.py
```

## Test the parser

```bash
python -m unittest discover -s tests -v
```
