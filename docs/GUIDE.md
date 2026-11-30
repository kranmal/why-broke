# why-broke: a beginner's guide

**Something on your computer worked yesterday and is broken today. Why?**
why-broke helps you find out. No programming knowledge needed, just the
willingness to copy and paste a few lines.

> **About the pictures.** The screenshots below show a made-up laptop where the
> sound stopped working after an update. They are real output from why-broke,
> but nothing in them comes from a real person's computer.

---

## 1. What is it? (the 30-second version)

Think of why-broke as a **diary for your computer**.

Every half hour it quietly writes down what's installed and how things are
set up. When something stops working, you open the diary and see **exactly what
changed**, and in what order, right before the problem started.

It can also **point at the most likely cause** and **help you undo it**.

Things it keeps an eye on, in plain words:

| Word you'll see | What it means |
|---|---|
| **pkg** (package) | A program or system component that was installed, updated or removed. |
| **etc** (settings file) | A file where a program keeps its settings. Edited by you, or by an update. |
| **kernel** | The core of Linux. It changes after certain updates, once you restart. |
| **module** | A small driver the kernel loads to talk to your hardware (sound, Wi-Fi…). |
| **unit** (service) | A background program, like the one that manages sound. |
| **failed** | A background program that tried to start and couldn't. |
| **ERROR** | A complaint your computer wrote in its log. why-broke shows these in red. |

**Privacy:** everything stays on your computer. why-broke never connects to the
internet or sends anything anywhere. Its notes are stored in a private folder
that only your account (or the admin) can open. Files that look like passwords
or keys are never copied, only fingerprinted.

---

## 2. What you need

- A computer running **Linux** (Ubuntu, Pop!_OS, Mint, Fedora, Arch…).
- **Python 3.10 or newer.** Most Linux systems already have it. To check, open a
  terminal (next step) and type `python3 --version`.

### How to open a terminal

A *terminal* is a window where you type commands. Press **Ctrl + Alt + T**, or
search for "Terminal" in your applications menu.

You'll copy the commands from this guide and paste them into the terminal
(**Ctrl + Shift + V** to paste there), then press **Enter**.

---

## 3. Install

Paste this into the terminal and press Enter:

```
git clone https://github.com/kranmal/why-broke
cd why-broke
```

*No `git`?* Open https://github.com/kranmal/why-broke, press the green
**Code** button, choose **Download ZIP**, unzip it, open a terminal inside the
folder, and carry on below.

There's nothing else to install.

---

## 4. Take your first snapshot

A snapshot is one page in the diary. Take the first one **now, while everything
is working**:

```
python3 -m why_broke snapshot
```

![Taking the first snapshot](images/01-snapshot-first.png)

That's the *baseline*. why-broke now remembers how things look today. Later
snapshots only record what's **different**, so the diary stays small.

> **Tip:** if it says *"not root, so unreadable /etc files were skipped"*, that's
> fine. It just means a few protected settings files can't be watched. To
> include them, put `sudo` in front: `sudo python3 -m why_broke snapshot`.
> (Use the same way of running it every time, or the diary will have two separate
> histories.)

---

## 5. Let it write the diary automatically

You don't want to remember to do this. Run:

```
./contrib/install-user-timer.sh
```

It sets up a timer that takes a snapshot two minutes after you log in and then
every 30 minutes. Needs no password. **Don't move or delete the `why-broke`
folder afterwards**, because the timer points to it.

To check how the diary is doing at any time:

```
python3 -m why_broke status
```

![Checking status](images/02-status.png)

*(Taken from the example laptop after a few days of use.)*

That's all the setup. Now go about your day. 🎉

---

## 6. Prefer clicking? Use the app

If you'd rather not type commands, why-broke has a point-and-click app. Run:

```
python3 -m why_broke ui
```

Your web browser opens with the app. It runs only on your own computer: nothing
is sent over the internet. (Press **Ctrl + C** in the terminal to close it.)

![The What changed tab](images/06-ui-timeline.png)

- **What changed** lists everything the diary recorded, newest at the bottom.
  Pick a time range at the top and tick or untick the kinds of change you care
  about. **Show what changed** on a settings file shows the before and after.
- **Find the culprit** (below) lets you click what's not working, like *Sound*
  or *Wi-Fi*, and ranks the likely causes.
- **Take snapshot now** adds a page to the diary right away.

![The Find the culprit tab](images/07-ui-culprit.png)

**Undo…** never changes anything itself. It shows you a command to paste into
a terminal, where you'll be asked for your password:

![The undo window](images/08-ui-undo.png)

> **Want to try it first?** `python3 -m why_broke ui --demo` opens the app on
> the made-up example laptop used in this guide.

---

## 7. Something broke: what changed?

Say your sound stops working. Open a terminal in the `why-broke` folder and ask
for everything that changed in the last two days:

```
python3 -m why_broke timeline --since 2d
```

You can also write `--since 3h` (3 hours), `--since yesterday` or
`--since 2026-11-01`.

![The timeline](images/03-timeline.png)

### How to read it

Each line is one thing that happened, oldest at the top:

```
11-30 00:13 #2     pkg    pipewire  1.0.5-1 → 1.2.0-1
   │         │      │          │
   │         │      │          └─ what changed (old version → new version)
   │         │      └─ the kind of thing (see the table in section 1)
   │         └─ a number you can use later to undo it
   └─ date and time
```

- Lines in **red `ERROR`** are the computer complaining. The `(x3)` means the
  same complaint appeared three times.
- Under a settings file you may see lines starting with **`-`** (what the file
  said *before*) and **`+`** (what it says *now*).
- Look for a **cluster of changes shortly before the first red ERROR**. That's
  your crime scene. In the example, a big update happened at 00:13, the
  computer restarted at 01:13, and the sound system started complaining one
  minute later.

---

## 8. Which change is the culprit?

A long timeline can be overwhelming. Tell why-broke what's wrong and it ranks
the changes for you:

```
python3 -m why_broke suspect audio
```

![Ranking the suspects](images/04-suspect.png)

Words you can use instead of `audio`:
`wifi`, `network`, `display`, `gpu`, `bluetooth`, `boot`, `power`, `usb`, or
any word of your own (for example `printer`).

### How to read it

- Number 1 is the **most likely** culprit; the score in brackets is only for
  comparing items on this list.
- The line underneath explains **why** it's suspected: the name matches your
  problem, it shares a name with a program that's complaining, or it happened
  shortly before the first error.

> ⚠️ **These are leads, not proof.** In the example, the failed sound service
> ranks first only because it's the symptom. The real cause is lower down: the
> **pipewire** update and the settings file that came with it. Use your
> judgement, and compare with the timeline.

---

## 9. Undoing a change

Found a suspect? Use its `#` number from the timeline. Here we try to undo
change **#2**, the pipewire update:

```
python3 -m why_broke rollback 2
```

![A safe dry run](images/05-rollback.png)

**This only shows what it *would* do.** Nothing has changed yet. That's the
safety net: you can read the plan first.

If it looks right, run the real thing. The preview ends by printing the **exact
command to run**. Copy and paste that one. It needs administrator rights, so
you'll be asked for your password. It looks like this:

```
sudo python3 -m why_broke --db ~/.local/share/why-broke/db.sqlite rollback 2 --apply
```

> **Why is that long?** The `--db …` part tells why-broke *which diary* the
> change number comes from. Without it, `sudo` would look in a different
> (administrator's) diary, where `#2` could be a completely different change.
> Always copy the printed command instead of typing your own.

What it can undo:

| Change | What rollback does |
|---|---|
| A program was **updated** | Installs the previous version (if it's still available). |
| A program was **newly installed** | Removes it. |
| A **settings file** was edited | Puts the old text back, **after saving a copy of the current file** next to it. |
| A background service was **turned on/off** | Switches it back. |

It can't automatically undo kernel changes, drivers or failures. Those are
effects, and the underlying cause is usually one of the above. Restart your
computer afterwards if the problem was with hardware.

> If a settings file shows no `-`/`+` lines, or rollback says the old content
> "wasn't stored", it's a file that might hold secrets (passwords, keys). why-broke
> deliberately doesn't keep copies of those.

---

## 10. Common questions

**Will it slow down my computer?** No. A snapshot takes a few seconds twice an
hour and the diary is tiny, since only differences are stored.

**Where is the diary?** `~/.local/share/why-broke/db.sqlite` (or
`/var/lib/why-broke/` if you run it with `sudo`). It's private: only you can
read it. Don't send it to anyone, since it can contain copies of your settings.

**It says "No changes recorded in that window."** Either nothing changed, or
the diary doesn't go back that far. It only knows about things that happened
*after* your first snapshot, so install it before you need it!

**Does it work on Fedora/Arch?** The package watcher supports apt, pacman and
rpm, but it has only been tested on Ubuntu-family systems so far. Everything
else is distribution-independent.

**How do I stop it?**

```
./contrib/install-user-timer.sh --remove
```

This stops the timer. Your saved history is kept; delete the folder
`~/.local/share/why-broke` too if you want it gone.

**I found a bug / want a feature.** Please open an
[issue](https://github.com/kranmal/why-broke/issues/new/choose). Before
pasting any output, look it over and remove anything private.

---

## Cheat sheet

| I want to… | Type this |
|---|---|
| Save the current state | `python3 -m why_broke snapshot` |
| See what changed recently | `python3 -m why_broke timeline --since 2d` |
| Find the likely cause of a problem | `python3 -m why_broke suspect wifi` |
| Preview undoing change #7 | `python3 -m why_broke rollback 7` |
| Actually undo change #7 | Run the command printed under the preview (it ends in `--apply`) |
| Check the diary | `python3 -m why_broke status` |
| Open the point-and-click app | `python3 -m why_broke ui` |
| Start automatic watching | `./contrib/install-user-timer.sh` |
| Stop automatic watching | `./contrib/install-user-timer.sh --remove` |

*(Always run these from inside the `why-broke` folder. If you ran
`pip install .` you can type `why-broke` instead of `python3 -m why_broke`.)*
