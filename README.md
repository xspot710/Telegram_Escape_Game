# TP Escape Game 🔐🎮

A Telegram-based escape room game where players solve puzzles and progress through different stages.

## Features ✨
- 📌 **Progress tracking** – The game saves moves and password attempts to a local file per chat.
- 🔢 **Password challenges** – Solve puzzles to unlock new areas.
- 📸 **Image-based hints** – Scenes can include image clues.
- 🎮 **Interactive gameplay** – Select actions via inline buttons.

## How to play

Run the commands below from the project root using Python 3.10 or newer.
Keep the original `saves/states.json` and `images/` alongside the scripts.

### Terminal

```sh
python3 tp_game.py
```

Type an action, `exit` to leave, or `reset` to clear the local player's progress.
The optional `ascii-image-converter` displays illustrations in the terminal.
Without it the game prints the image path so you can view clues separately.
Pillow is only needed if calling `display_with_image()` directly.

### Telegram

Use a virtual environment, install the bot library and set
`TELEGRAM_BOT_TOKEN_ESCAPEGAME` in the environment before starting the bot.
Keep the token private.

```sh
python3 -m pip install pyTelegramBotAPI
python3 telebot_game.py
```

Use a private chat with a single bot process. Progress is stored locally
in `saves/states_<player>.json`. Keep these files private.

- `/start` – Show commands
- `/TP_Escape` – Resume or start a session
- `/Delete_TP` – Delete your saved progress

### Offline tests

```sh
python3 -m unittest discover -s tests -v
```

Tests use synthetic rooms and a simulated bot. No token, network, image
files or existing player saves are required.

## License 📜  
This project is **not open source**. Unauthorized use, copying, modification,  
distribution, or any form of reproduction is strictly prohibited.  

See the [`LICENSE`](./LICENSE) file for more details.
