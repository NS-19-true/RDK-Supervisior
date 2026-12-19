# Step-by-step: run the RDK Supervisor on Ubuntu

This guide takes you from a freshly downloaded `rdk-prototype.zip` to the program running
in your browser. Each step has a short explanation of what it does and why.

You type the commands in the **Terminal**: open it with `Ctrl + Alt + T`. Copy one
command at a time, paste it into the Terminal with `Ctrl + Shift + V`, then press `Enter`.

Some lines in this guide start with `#`. Those are comments, so don't type them.

---

## Step 1 — Install the tools the program needs (one time only)

```bash
sudo apt update
```
**What it does:** refreshes Ubuntu's list of available software, so the next command
gets the latest versions.
**Why:** Ubuntu needs an up-to-date list before it can install anything.
`sudo` means "run as administrator", so it will ask for your laptop password. Nothing
appears on screen while you type the password. That is normal: type it and press Enter.

```bash
sudo apt install -y python3 python3-venv python3-pip g++ unzip
```
**What it does:** installs five tools.
- `python3`: the language the supervisor is written in.
- `python3-venv`: lets you create a private "box" for this project's Python packages
  (Step 4).
- `python3-pip`: the tool that downloads Python packages.
- `g++`: a C++ compiler. The student's Arduino code is turned into a program that runs
  on your laptop, so the simulator can play the role of the Arduino. Without `g++`,
  **▶ Run** won't work.
- `unzip`: opens the zip file.

`-y` answers "yes" automatically.

### Check that everything is installed
```bash
python3 --version
```
**Purpose:** shows your Python version. It must be **3.10 or newer**. Ubuntu 22.04 has
3.10 and Ubuntu 24.04 has 3.12, so both are fine.
If you see 3.8 (Ubuntu 20.04), see *Problems and fixes* at the bottom.

```bash
g++ --version
```
**Purpose:** confirms the C++ compiler is installed. Any version number is fine.

---

## Step 2 — Unzip the project

Suppose the zip is in your **Downloads** folder.

```bash
cd ~/Downloads
```
**What it does:** `cd` means "change directory". It moves the Terminal into your
Downloads folder (`~` is short for your home folder).
**Why:** commands work on files in the folder you are "standing in".

```bash
unzip rdk-prototype.zip -d ~/
```
**What it does:** extracts the zip into your home folder, which creates a folder
`~/rdk`.
**Why:** a permanent home for the project, outside Downloads.

```bash
cd ~/rdk
```
**What it does:** moves into the project folder. **All the following commands are run
from here.**

```bash
ls
```
**Purpose:** lists the files, to check you're in the right place. You should see
`README.md`, `STEPS.md`, `pyproject.toml`, `rdk`, `projects`, `firmware`, `sim`, `tests`, …

---

## Step 3 — (Optional) Understand what a virtual environment is

A **virtual environment** ("venv") is a private folder of Python packages just for this
project. It keeps the project's packages separate from the rest of your laptop:
- nothing you install here can break other Python programs;
- deleting the project folder removes everything cleanly.

Recent Ubuntu versions **block** `pip install` outside a venv (you'd see the error
*externally-managed-environment*), so a venv is the right way here.

---

## Step 4 — Create the virtual environment (one time only)

```bash
python3 -m venv .venv
```
**What it does:** creates a hidden folder `.venv` inside `~/rdk`, holding a private copy
of Python and pip.
**Why:** this is the private "box" from Step 3. The dot at the start of the name just
hides the folder from normal file listings.

---

## Step 5 — Switch the virtual environment on

```bash
source .venv/bin/activate
```
**What it does:** turns the venv on for **this Terminal window**. From now on, `python`
and `pip` mean the project's private ones.
**How you know it worked:** the prompt now starts with `(.venv)`, for example
`(.venv) you@laptop:~/rdk$`.
**Important:** you need to run this again **every time you open a new Terminal** to use
the project (see Step 10).

---

## Step 6 — Install the project and its packages (one time only)

```bash
pip install --upgrade pip
```
**What it does:** updates pip itself.
**Why:** older pip versions can't install projects described by a `pyproject.toml` file,
which this one is.

```bash
pip install -e .
```
**What it does:** reads `pyproject.toml` and installs what the project needs:
- **FastAPI** and **Uvicorn**, which run the small web server behind the dashboard;
- **pyserial**, which talks to a real ESP32 over USB (`rdk hardware`);
- the **`rdk` command** itself.

`.` means "the project in this folder". `-e` ("editable") means that if you change the
code later, the changes take effect without reinstalling.
**Note:** it may print a yellow/red *deprecation warning* from setuptools. That is
harmless. Look for `Successfully installed …` near the end.

```bash
rdk --help
```
**Purpose:** checks the `rdk` command works. It should print `usage: rdk …` and a list of
commands: `dashboard, check, report, scheduler, students, hardware`.

---

## Step 7 — Start the program

```bash
rdk dashboard
```
**What it does:** starts the supervisor's web server on your own laptop. It prints:
```
RDK dashboard: http://127.0.0.1:8000   (AI: templates only)
```
**Why:** the whole interface (the robot, your code, the robot's messages) is a web page served from
your laptop. Nothing goes on the internet. *"AI: templates only"* means no AI model is
configured, and everything still works with built-in hints (Step 11 adds AI).

**Leave this Terminal window open.** The program runs as long as it stays open.

---

## Step 8 — Open it in the browser

Open Firefox or Chrome and go to:

**http://127.0.0.1:8000**

(`127.0.0.1` means "this computer" and `8000` is the "door" the program listens on.)

Then try this:
1. Type your name (email and next-session time are optional) and click **Start**.
2. You are on the **🚗 Car** project. Click **▶ Run**. The code is compiled (the first
   time takes a few seconds) and the car drives. The starter code works, so the robot
   says nothing.
3. Make a mistake on purpose: in `goLeft()`, swap `LOW` and `HIGH` on the left wheel
   line. While you type, the status says *"You changed the code — press Run"* and the
   robot stays quiet. Click **▶ Run**: after the car has tried to turn, the robot
   tells you its GOAL doesn't match. **🔍 Show me** jumps to the function, **Show the
   answer** reveals the fix. Fix it, Run again, and the robot says *"That did it"*.
4. Break the hardware: click **Wiring** at the top of the stage, then click a wire to
   unplug it (or drag the 🔋 battery slider down to about 6 V). The robot works out
   what's wrong from what happens and makes the wires to check pulse.
   Click **3D** to see the real kit: the part to check glows and the robot looks at it.
5. Try **〰️ Line follower** and **🤸 Self-balancer** the same way.
6. Click **End session**. You get a report of what happened and a revision challenge:
   a sketch where the parts you got wrong are `___` for you to fill in.
7. Click **Do the challenge now** (or start a new session later: it is offered at the
   start). Replace every `___`, answer the wiring blanks, and click **▶ Run**. You pass
   when the robot does what every GOAL says.

What each step of the robot's coaching looks like is in `README.md` → *How it works*.

---

## Step 9 — Stop the program

Go back to the Terminal running `rdk dashboard` and press **`Ctrl + C`**.
**What it does:** stops the web server. The browser page stops updating.
Everything you did (students, mistakes, reports) is saved in the `data/` folder and is
still there next time.

```bash
deactivate
```
**What it does:** switches the virtual environment off, and `(.venv)` disappears from the
prompt. This is optional, because closing the Terminal does the same.

---

## Step 10 — Every time after the first

You only need three commands. Steps 1, 4 and 6 are one-time setup.

```bash
cd ~/rdk
```
Go to the project folder.

```bash
source .venv/bin/activate
```
Switch the private Python on.

```bash
rdk dashboard
```
Start the program, then open http://127.0.0.1:8000.

---

## Step 11 — (Optional) Turn on an AI model

Without AI, the program uses its built-in keyword reader and hand-written hints. With a
model, the AI reads the comments in the code, rewrites hints in friendlier words, and
writes the report summaries. The AI never decides what is wrong: the built-in checks
always decide.

Set **one** key in the Terminal **before** `rdk dashboard`. For example, for Zhipu GLM:

```bash
export ZHIPUAI_API_KEY="paste-your-key-here"
```
**What it does:** stores the key in this Terminal window only (it is forgotten when the
window closes).

Other options:
- `SILICONFLOW_API_KEY`;
- `MODELSCOPE_API_KEY`;
- a model running locally in Ollama: `export RDK_OLLAMA_MODEL="qwen2.5:7b"`.

When it works, the start-up line shows `AI: …` with the provider's name instead of
`templates only`.

To avoid typing the key every time, add the `export …` line to the end of the file
`~/.bashrc`. Run `nano ~/.bashrc`, paste the line, then save with `Ctrl+O`, `Enter`,
`Ctrl+X`.

---

## Step 12 — (Optional) Send real emails

By default, emails (report + challenge) are **saved as files** in `data/outbox/`.
Double-click one there to open it in Thunderbird or another mail app.

To really send them, for example from a QQ Mail account, set these before
`rdk dashboard`:
```bash
export RDK_SMTP_HOST="smtp.qq.com"
```
```bash
export RDK_SMTP_USER="your-address@qq.com"
```
```bash
export RDK_SMTP_PASS="your-SMTP-authorisation-code"
```
**What they do:** tell the program which mail server to use and how to log in. The
"authorisation code" is not your normal password: you generate it in QQ Mail's settings
(enable SMTP). For 163 Mail use `smtp.163.com`.

---

## Step 13 — (Optional) Run the automatic tests

```bash
pip install pytest
```
**What it does:** installs the testing tool, inside the venv.

```bash
python -m pytest
```
**What it does:** runs the project's self-checks (about a minute, because some of them
run real sketches on the simulated robots). The last line should say `22 passed`.
**Why:** a quick way to confirm everything works on your laptop, for example after you
change the code.

---

## Step 14 — (Optional) Useful extra commands

All of these are run with the venv switched on, from `~/rdk`.

```bash
rdk check car --seconds 10
```
Runs the car's starter sketch for 10 seconds and prints what the robot said, with no
browser needed. Use `lf` or `bal` for the other projects, or add a file name to run
your own sketch, e.g. `rdk check car my_car.cpp`.

```bash
rdk report Aarav
```
Builds the report and the revision challenge for a student and prints the challenge
sketch with its `___` blanks.

```bash
rdk students
```
Lists the students saved so far.

```bash
rdk --no-ai dashboard
```
Starts the dashboard with AI switched off, even if a key is set.

```bash
rdk dashboard --port 8001
```
Starts the dashboard on a different port. Open http://127.0.0.1:8001 instead.

---

## Step 15 — (Optional) Test with a real ESP32

The first hardware test (IR sensor bar → servo) has its own app on port 8001:
```bash
rdk hardware
```
Wiring, Arduino IDE setup and every step are in
[docs/HARDWARE_TEST.md](docs/HARDWARE_TEST.md). To try it without the board:
`rdk hardware --fake`.

---

## Problems and fixes

| What you see | What it means | Fix |
|---|---|---|
| `rdk: command not found` | The venv isn't switched on in this Terminal. | `cd ~/rdk` then `source .venv/bin/activate` |
| `error: externally-managed-environment` | You ran `pip` outside the venv. | Switch the venv on (Step 5), then repeat the command. |
| `The virtual environment was not created successfully because ensurepip is not available` | `python3-venv` is missing. | `sudo apt install python3-venv`, then `rm -rf .venv` and redo Step 4. |
| **▶ Run** shows an error mentioning `g++` | The C++ compiler isn't installed. | `sudo apt install g++` |
| `address already in use` | Another program (maybe an old `rdk dashboard`) is using port 8000. | Close the other Terminal, or use `rdk dashboard --port 8001`. |
| The browser says *Unable to connect* | The server isn't running. | Check the Terminal with `rdk dashboard` is still open and shows no error. |
| `python3 --version` shows 3.8 or 3.9 | Too old (Ubuntu 20.04). | `sudo add-apt-repository ppa:deadsnakes/ppa`, then `sudo apt install python3.11 python3.11-venv`, then use `python3.11 -m venv .venv` in Step 4. |
| After unzipping a new version, the dashboard looks the same as before (no **3D** tab) | `rdk` is still running the old files: the new zip went to another folder, or `unzip` asked *replace?* and the old files were kept. | Look at the second line `rdk dashboard` prints, *Running the code in: …*. That folder must be the one you unzipped. To update `~/rdk`: stop the program, then `unzip -o ~/Downloads/rdk-prototype.zip -d ~/` (`-o` replaces the old files without asking; your `data/` and `.venv` stay), start `rdk dashboard` again and press **Ctrl+Shift+R** in the browser. |
| You want a fresh start (no students, no history) | All saved data is in `data/`. | Stop the program, run `rm -rf ~/rdk/data`, and start again. It is recreated automatically. |
