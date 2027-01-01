# JurisPath

**Beyond answers. Towards resolution.**

JurisPath helps people in India act on a legal problem. You say what happened in your own words, in English, Hindi or Bengali. It works out the facts, shows your rights with the law named, compares the places you can go, drafts the papers, organises your proof and warns you before each deadline.

It gives legal information, not legal advice.

## What it does

| Area | Features |
|---|---|
| **Case workspace** | Facts you can correct, rights that apply or depend on more facts, routes compared by cost, speed, effort and power, steps to tick off, readiness score, when to get an advocate |
| **Saath** (together) | Quietly finds other people who reported the same phone number, UPI ID or GST number. Each sees only “1 other person” until both agree. Then they can share proof and prepare one joint paper |
| **Evidence** | Encrypted uploads, text reading for photos and scans, SHA-256 fingerprints, ClaimCheck (which claims have proof), conflicts between files, provenance certificate |
| **Papers** | Demand notice, consumer complaint, police complaint, bank letter, RTI, electronic evidence certificate and more, as editable drafts and PDFs, plus one complete case file |
| **Dates** | Time limits worked out from the facts, reminders by email, calendar export, documents and warranties |
| **Tools** | ScamShield, LegalLens (contract check), Is it worth it? (cost and recovery), Court Simulator with voice, in a 3D courtroom that changes with the case and the city, with a tour, hands-free talking and a pause for breathing, Provenance Pack, government portals |
| **People** | Share a case with a trusted person, directory of advocates with checked enrolment, SOS alerts |
| **Private safe space** | A vault for people facing abuse, at `/daily`. It looks like an everyday page and opens with a code and PIN |

Everything works without any paid service. With an OpenRouter key, AI also helps read stories and documents, answer questions and translate. Rights, routes and deadlines always come from the written guide in `app/services/kb.py`, never from AI.

## Run it on your computer

You need Python 3.11 or newer.

```bash
pip install -r requirements-dev.txt
```

```bash
uvicorn app.main:app --reload
```

Open http://localhost:8000. No settings are needed: a SQLite database and a secret key are created in `var/`. To read text in photos, also install [Tesseract](https://tesseract-ocr.github.io/tessdoc/Installation.html) with the `hin` and `ben` languages.

## Put it online with Railway

1. In Railway, create a project from this GitHub repository. It finds the `Dockerfile` and `railway.json` by itself.
2. Add a **PostgreSQL** database to the same project. In the app service, open **Variables** and add `DATABASE_URL` with the value `${{Postgres.DATABASE_URL}}`. Without this, all data is lost at each deploy.
3. Add these variables:

   | Name | Value |
   |---|---|
   | `SECRET_KEY` | Output of `python -c "import secrets; print(secrets.token_hex(32))"` |
   | `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Your admin sign-in |
   | `SUPPORT_EMAIL` | The contact address shown on the site |

4. In **Settings > Networking**, create a domain, then deploy again so the app learns its address. If you use your own domain, set `APP_URL` to it.
5. Open `/health`. It should say `ok`.

**Keep a copy of `SECRET_KEY` somewhere safe.** If you lose or change it, saved evidence cannot be opened. Turn on database backups in Railway.

If the app does not start, open **Deploy logs**. A missing setting is named there in plain words.

The optional services (AI, voice, email) are listed in [`.env.example`](.env.example). Run one instance only: rate limits and reminders live in that process.

## Before you launch to the public

- Have an Indian advocate review `app/services/kb.py` and `app/services/documents.py`, and note the date in `REVIEWED_ON`. Review them again when laws change.
- Fill in `SUPPORT_EMAIL`, and have the privacy page and terms checked for your business.
- The advocate directory shows only checked enrolment details. Bar Council rules restrict advertising, ratings and paid leads, so take legal advice before you add any of these. `ADVOCATE_DIRECTORY_ENABLED=false` hides it.
- Turn on email and test SOS with real contacts.
- **Saath needs email on first.** Without it, nobody's address is checked, so one person can pose as many. `SAATH_ENABLED=false` hides it until you are ready.
- Saath lets users send each other messages and make claims about others. Ask an advocate about your duties under the IT Rules (such as a grievance officer) and about defamation, and check `/admin` for reports every day.

## How the code is laid out

```
app/
  main.py        start-up, security headers, error pages
  config.py      settings from the environment
  models.py      database tables        db.py, crypto.py   encryption
  routers/       one file per API area; pages.py serves the HTML
  services/      the thinking: kb.py is the legal guide, insights.py applies it,
                 documents.py and pdf.py make papers, saath.py matches people, scam.py, lens.py, roi.py,
                 court.py, reminders.py, ai.py (optional AI, redacts first)
  templates/     page shells            static/   styles, scripts, images; js/court3d/ draws the 3D courtroom
tests/           API, legal logic and page tests
docs/            pitch decks and concept papers
```

## Check your changes

```bash
ruff check . && pytest -q
```

To test against Postgres, set `TEST_DATABASE_URL` to an **empty scratch database**. The tests wipe it.

## Licences

3D drawing: [three.js](https://threejs.org) (MIT), a cut-down copy in `app/static/vendor/`. Icons: [Lucide](https://lucide.dev) (ISC). Fonts: Inter, Plus Jakarta Sans, Noto Sans (SIL Open Font License).
