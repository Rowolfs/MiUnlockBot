# MiUnlockBot

A work-in-progress Python script for timing Xiaomi bootloader-unlock applications and reporting status through Telegram.

## What the script does

The source synchronizes time, checks account state, sends an application request to Xiaomi endpoints, and includes retries and Telegram notifications. It submits requests; it does not itself unlock a device or guarantee approval.

## Local configuration

Requires Python and the dependencies in `requirements.txt`:

```sh
python -m pip install -r requirements.txt
```

Before running, configure:

- `.env`: `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.
- `token.txt`: your own account session value, on the line selected by `token_number` in `unlock.py`.
- `timeshift.txt`: a numeric timing adjustment on the corresponding line.

These account/session files must remain local. Review the target account and timing settings in the source before execution.

```sh
python unlock.py
```

## Packaging and limitations

`DockerFile` uses nonstandard capitalization, so builds require `docker build -f DockerFile .`. It copies `.env` and `token.txt` into the image; revise that credential handling before sharing any image.

The project depends on external Xiaomi endpoints and their behavior. The repository does not establish that the current request format still works. The checked-in `Mid.tar` archive is not needed for the documented source entry point and should be reviewed separately before redistribution.
