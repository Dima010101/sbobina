<p align="center"><img src="risorse/icona.png" width="140" alt="Sbobina icon"></p>

<h1 align="center">Sbobina</h1>
<p align="center"><b>From lecture recordings to study notes, all on your PC.</b><br>
<sub>made by <code>@ov.dimitri</code></sub></p>

<p align="center">
  <a href="https://github.com/Dima010101/sbobina/archive/refs/heads/main.zip"><b>⬇ Download Sbobina</b></a>
  &nbsp;·&nbsp; Windows 10/11 &nbsp;·&nbsp; free and offline
  &nbsp;·&nbsp; 🇮🇹 <a href="README.md">Italiano</a>
</p>

Drag a lecture recording into the window: Sbobina transcribes it and, if you want, turns it into
organised notes (summary, notes by topic, key concepts, possible exam questions) as **PDF** or **Markdown**.

- 🧠 **Uses AI models downloaded to your PC**: Whisper for transcription and a language model
  (Gemma 4, Ministral 3...) through Ollama for the notes. After setup it works **without Internet**
  and your recordings never leave the PC.
- 🖥️ **Picks the models for your PC**: the setup checks RAM, graphics card (and its memory), processor and
  free space, offers **only the models your PC can run** and recommends which one to download.
  If your PC can afford a more accurate (but slower) model, it points it out.
- 🎓 **Helps you choose by subject too**: for each model the setup shows its **strengths** and **limits**
  by type of course, from **medicine** and biology to **engineering**, maths and physics, to law, economics
  and the humanities. So you pick the right model for what you study
  (see [Which model for which subject](#which-model-for-which-subject)).
- ⏱️ **Measured on real lectures**: with a 4 GB graphics card (GTX 1650) one hour of lecture is transcribed
  in about **5 minutes**; with the processor only in about **12 minutes**. Notes for one hour with the processor
  only take about **22 minutes**; formulas need checking. All the numbers are in [Real measurements](#real-measurements).
- 💻 It also runs on a PC with 16 GB of RAM and no graphics card.

> **Language:** the setup is available in **English and Italian**. The app itself and the transcription
> are currently set up for **Italian** lectures ("sbobina" is Italian student slang for a lecture transcript).

## How it works

Sbobina **does not use online services**: it works with artificial intelligence models that it
**downloads to your PC** during setup and then runs without Internet.

1. **Transcription** with [Whisper](https://github.com/SYSTRAN/faster-whisper) (by OpenAI, *faster-whisper*
   version): turns the audio into text.
2. **Notes** (optional) with a local language model through [Ollama](https://ollama.com)
   (for example Google's Gemma 4 or Mistral AI's Ministral 3): it reads the transcription and writes the notes.

**Which model to download depends on your PC.** The most accurate models are also the biggest and need more
memory: on a less powerful PC they would be very slow or would not run at all. So the setup:

- **checks your PC**: memory (RAM), graphics card and its memory (VRAM), processor and free disk space;
- **shows only the models your PC can run** and, for each, estimates how long the notes for one hour of
  lecture take and how much of the model fits on the graphics card (where it is much faster);
- **preselects the recommended one**: the most accurate model that writes the notes in a reasonable time
  (about 25 minutes at most for one hour of lecture);
- if your PC can run **an even more sophisticated model**, it marks it **"MORE ACCURATE, slower"**:
  better notes, if you are willing to wait longer;
- for models that are too heavy, it tells you **which NVIDIA card** (30, 40 or 50 series) would run them fast;
- after the download it **measures the real speed** and, if the model is too slow, offers a lighter one.

The list of recommended models is in [`modelli.json`](modelli.json) and the setup downloads it from here
every time: when a better model comes out, updating that file is enough.

## Setup (5 minutes, plus downloads)

**You need:** Windows 10 or 11, Internet only during setup, at least **5 GB free**
(10-25 GB if you also want offline notes).

1. Click **[⬇ Download Sbobina](https://github.com/Dima010101/sbobina/archive/refs/heads/main.zip)**:
   a small ZIP file (less than 1 MB).
2. Open your *Downloads* folder, **right-click** the ZIP → **Extract All...**
   and pick a folder you will not move, for example `Documents`.
   > Do not open the files straight from the ZIP without extracting them: the setup would not work.
3. In the extracted folder, **double-click `Installa.bat`**.
   > Windows may warn you that the file comes from the Internet or that *"Windows protected your PC"*:
   > this is normal for free, unsigned programs. Click **Run**, or **More info → Run anyway**.
4. Choose the setup language: **Italiano** or **English**.
5. The **"Preparing Sbobina"** window prepares the components it needs on its own
   (including a private Python inside the folder: you do not install anything and the rest of the PC is untouched).
6. Then the **setup wizard** checks your PC and lets you choose, with the recommended option preselected:
   - the **transcription model** (0.5 to 3 GB);
   - if you want, the **offline notes** model (Ollama + a 3 to 20 GB model).

   Anything already installed is detected and not downloaded again.
7. At the end, **Sbobina** appears on the desktop. Done!

Offline notes can also be added or changed later from the app (*Scegli / installa modello...*).

## Usage

1. Open **Sbobina** from the desktop and drag one or more recordings into the first area of the window
   (or drop them on the desktop icon). **Any format** works: mp3, m4a, wav, phone recordings, mp4 videos...
   Unusual or slightly damaged files are converted automatically.
2. When the transcription is done, the **Crea appunti →** (*Create notes*) button takes you to the
   *Appunti* (*Notes*) tab, where you check model and format and start the notes.
3. Results are saved **next to the audio file**.

Tips:
- Write the **subject and difficult terms** (e.g. "Pharmacology: beta blockers, ACE inhibitors, warfarin"):
  Whisper recognises them better.
- Record **close to the speaker**: with the phone far away or a lot of background chatter the transcription
  gets much worse (see the measurements below).
- **Notes with Gemini** (online, free, useful on PCs without a graphics card): open gemini.google.com,
  drag the `.trascrizione.md` file into the chat, paste the request from
  *💡 Consigli → Copia la richiesta per Gemini* and send. The lecture text is uploaded to the Internet.

## Recommended models

### For notes (depending on the PC)

Examples calculated by the setup's recommender. On your PC the numbers may differ:
the setup recalculates them and then measures the real speed.

| PC (RAM + graphics card) | Recommended | More accurate, slower |
|---|---|---|
| 8 GB, no graphics card | ministral-3:3b | - |
| 16 GB, no graphics card | gemma4:e4b (~19 min) | ministral-3:8b (~34 min) |
| 16 GB + GTX 1650 4 GB | gemma4:12b (~23 min) | ministral-3:14b (~28 min) |
| 16 GB + 6 GB (RTX 3050, 2060) | ministral-3:14b (~21 min) | - |
| 16 GB + 8 GB (RTX 3060 Ti / 3070, 4060, 5060) | ministral-3:14b (~13 min) | - |
| 32 GB + 12 GB (RTX 3060 12 GB, 4070, 5070) | gemma4:26b (~6 min) | - |
| 32 GB + 16 GB (RTX 4060 Ti 16 GB, 4080, 5060 Ti, 5070 Ti, 5080) | gemma4:26b (~4 min) | gemma4:31b (~32 min) |
| 32 GB + 24-32 GB (RTX 3090, 4090, 5090) | gemma4:31b (~9 min) | - |

*Minutes = notes for 1 hour of lecture, without revision cycles.* What matters most is **how much memory
the graphics card has**, more than its series: an RTX 3090 (24 GB) runs bigger models than an RTX 5070
(12 GB), even though it is older. Newer series are somewhat faster with the same memory.

Models in the list: **Gemma 4** (31b, 26b, 12b, e4b, e2b), **Ministral 3** (14b, 8b, 3b; by Mistral AI,
writes good Italian, needs Ollama 0.13.1 or newer), **Qwen 3.8** (27b) and Gemma 3 (4b).

### Which model for which subject

Not every model does equally well in every course: some are better with formulas and calculation steps,
others write smoother notes for discursive subjects. The setup (and the **ℹ Modelli: punti forti e limiti**
button in the app) shows this information next to each model.

| Course | Best models (if your PC can run them) | On less powerful PCs |
|---|---|---|
| **Medicine**, biology, health professions | gemma4:31b, gemma4:26b, ministral-3:14b, gemma4:12b | ministral-3:8b (check rare terms) |
| **Engineering**, maths, physics, chemistry, statistics | gemma4:31b, qwen3.8:27b | gemma4:12b (sometimes gets long formulas and calculations wrong) |
| Law, economics, psychology | gemma4:26b, ministral-3:14b, gemma4:12b | ministral-3:8b, gemma4:e4b |
| Literature, history, philosophy and the humanities | gemma4:26b, ministral-3:14b | ministral-3:8b, gemma4:e4b |

The smallest models (gemma4:e2b, ministral-3:3b, gemma3:4b) only write general summaries of discursive
subjects: fine if your PC allows nothing else, but always reread the notes.

The **transcription** adapts to the subject too: in the *Materia e termini difficili* (*subject and difficult
terms*) field, write the course and its technical words (e.g. "Pharmacology: beta blockers, ACE inhibitors,
warfarin" or "Electrical engineering: impedance, phasors, transformer") and Whisper recognises them better.

### For transcription

| Quality | Model | Accuracy | When |
|---|---|---|---|
| Maximum | large-v3 | the best | NVIDIA graphics card, or plenty of time |
| **Medium** (recommended) | large-v3-turbo | almost the same | Nearly always: good balance |
| Minimum | small | more mistakes | Slow PCs or quick tests |

## Real measurements

Tests on a laptop with **Ryzen 5 5600H, 16 GB of RAM and NVIDIA GTX 1650 (4 GB)**,
using real university lectures recorded with a phone (in Italian).

### Phone recordings (Medium quality, with the graphics card)

20 real recordings: **13 lectures** (about 20 hours in total) and 7 recordings that are not lectures,
to see whether the app notices. Names are generic and no sentence from the recordings is shown here.

| Recording | Topic | Length | Transcription time | Minutes per hour of audio | Words | "Is it a lecture?" |
|---|---|---|---|---|---|---|
| Lecture 1 | Physics: electric field, Gauss's law | 1 h 30 | 7.0 min | 4.7 | 6,422 | yes |
| Lecture 2 | Information theory: entropy and coding | 2 h 20 | 9.0 min | 3.9 | 9,104 | yes |
| Lecture 3 | Circuit theory: superposition | 1 h 25 | 6.2 min | 4.4 | 5,526 | yes |
| Lecture 4 | Physics: charge density | 2 h 00 | 8.3 min | 4.1 | 8,385 | yes |
| Lecture 5 | Circuit theory: resistor networks | 1 h 16 | 5.7 min | 4.5 | 5,441 | yes |
| Lecture 6 | Information theory: coding and compression | 1 h 57 | 10.4 min | 5.3 | 10,776 | yes |
| Lecture 7 | Programming | 1 h 34 | 9.2 min | 5.8 | 9,945 | yes |
| Lecture 8 | Maths: population models and stability | 2 h 15 | 16.5 min* | 7.3* | 13,435 | yes |
| Lecture 9 | Signals: autocorrelation | 55 min | 4.5 min | 4.9 | 5,273 | yes |
| Lecture 10 | Signals: sampling | 1 h 06 | 6.4 min | 5.8 | 7,180 | yes |
| Lecture 11 | Electronics: rectifiers and AM demodulation | 1 h 55 | 14.7 min* | 7.7* | 9,869 | yes |
| Lecture 12 | Computer science: web applications | 1 h 17 | 7.4 min | 5.8 | 9,421 | yes |
| Lecture 13 | Signals lab: modulation | 54 min | - | - | 5,896 | tested before the check existed |
| Private conversation | - | 56 min | 5.6 min | 6.0 | 5,013 | **no** (correct) |
| Short private conversation | - | 1 min 10 | 15 s | - | 141 | **no** (correct) |
| Conversation in Italian and Spanish | - | 1 h 35 | - | - | 1,057 | tested before the check existed |
| 5 voice notes | - | 3 to 51 s | 5 to 12 s | - | 12 to 127 | too short to tell (correct) |

\* The PC was being used for gaming during these two tests: longer times, and the "is it a lecture?"
check also took 3-7 minutes instead of 40 seconds.

- On average **about 5 minutes per hour of audio** (3.9 to 5.8). The "is it a lecture?" check takes 30-45 seconds.
- Lectures give about 3,900 to 7,300 words per hour. The Italian and Spanish conversation gave about 700:
  Whisper is set to Italian, so audio in other languages is transcribed poorly.
- No invented sentences found in the transcriptions.
- One revision cycle with a Ministral model left the text 99% unchanged and **doubled the time**:
  writing the subject and difficult terms helps the transcription more.

### Quality and noise (10 minutes of Lecture 1, Physics)

*"Different words" = how many words change compared with the reference transcription (Medium quality).
It is not a true error rate, but it shows how far the result drifts.*

| Test | Time per 1 hour of audio | Different words |
|---|---|---|
| Medium (reference) | 4.2 min | - |
| Maximum | 15.8 min | 13.8% |
| Minimum | 2.7 min | 33.8% |
| Medium + subject and difficult terms | 4.4 min | 5.9% |
| Loud classroom chatter (SNR 10 dB) | 6.6 min | 53.6% |
| Very loud classroom chatter (SNR 5 dB) | 7.1 min | 79% |
| Fan / air conditioning (SNR 10 dB) | 3.7 min | 20.6% |
| Fan louder than the voice (SNR 0 dB) | - | 100% (empty text) |
| Phone far away / poor audio | 6.1 min | 87.5% |
| **Processor only**, Medium | 12.4 min | 10.2% |
| **Processor only**, Minimum | 4.2 min | 36.8% |

### Offline notes

Notes made by Sbobina with a **Ministral model** of about 6 GB (half in the 4 GB graphics card, half in RAM),
starting from the transcriptions above. Each notes file was reread and compared with its transcription.

| Recording | Transcription | Notes | Topics | Formulas and numbers | Problems found |
|---|---|---|---|---|---|
| Lecture 1 (Physics, 1 h 30) | 6,422 words | 1,602 words, 4 parts | all present, in the right order | 3 formulas right, **5 wrong** (ε₀ missing, sometimes r or r² too) | a few vague sentences |
| Lecture 13 (Signals lab, 54 min) | 5,896 words | 1,541 words, 3 parts | all present, with the announced exam questions | frequencies right (500 Hz, 10 kHz, peaks at 9.5 and 10.5 kHz) | one point about demodulation turned upside down, repetition between parts, wrong words copied from the transcription |
| Conversation in Italian and Spanish | 1,057 words | 866 words, 1 part | - | - | it **invented a "translation lecture"**: this is why the "is it a lecture?" check was added |

- The notes are about **a quarter of the transcription**, follow the order of the lecture and include a summary,
  key concepts and possible exam questions.
- The weak point is **formulas**. In the Physics lecture the transcription had already written "x con 0" instead
  of "epsilon zero", and the model dropped ε₀ from the formulas. Writing difficult terms (e.g. "epsilon zero")
  in the *Materia e termini difficili* field helps, but formulas must **always be checked** against the book or slides.
- Notes made from a revised transcription turned out almost identical (1,128 vs 1,121 words).
- Time: with the **processor only** (Ryzen 5 5600H) about **22 minutes** for the notes of 1 hour of lecture.
  With a graphics card the time drops depending on how much of the model fits in its memory
  (see the recommended models table).
- These tests use only the Ministral model: the other models in the list have not been measured here yet.

## Updating

**Automatic:** when a new version is out, Sbobina asks on start-up whether to update.
One click updates it in under a minute: settings, models and downloaded components are kept.

**By hand:** download the ZIP again, extract it **over the Sbobina folder** (replacing the files) and run
`Installa.bat` again: it detects what is already there and downloads nothing twice.

## Uninstalling

Delete the Sbobina folder and the desktop shortcut. If you installed offline notes and do not use Ollama
for anything else, also uninstall **Ollama** from *Settings → Apps*.

## Common problems

| Problem | Solution |
|---|---|
| "Extract the ZIP first" | Right-click the ZIP → *Extract All*, then open `Installa.bat` from the extracted folder. |
| Windows blocks `Installa.bat` | *More info → Run anyway* (or *Run*). |
| Setup stops halfway | Check your connection and run `Installa.bat` again: it resumes where it stopped. Details in `installazione.log`. |
| A Ministral model fails to download | Update Ollama from [ollama.com](https://ollama.com) (0.13.1 or newer is needed) and try again. |
| You moved the folder and Sbobina does not start | Run `Installa.bat` again from the new location. |
| Notes are slow | Use fewer revision cycles or a lighter model (*Scegli / installa modello...*). |
| Empty or almost empty transcription | The voice is covered by noise: record closer to the speaker. |

## Privacy

Everything happens on your PC: recordings, transcriptions and notes are not sent to any service.
Sbobina only goes online to download the models, to check for updates and to fetch the updated
model list (from this GitHub page): it sends no data.

## Limits

- Notes written by a local model can contain mistakes: always check the important points against the recording.
- The transcription cannot see the blackboard (references such as "this" or "here" are lost) and sometimes
  gets the most technical terms wrong.
- With a lot of noise (loud chatter, phone far away) the transcription gets much worse.
- The app and the transcription are in Italian; the setup is also available in English.
- Tested on Windows 11.
