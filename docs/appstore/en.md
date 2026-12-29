# App Store: copy (English)

**Name:** Nachtwache
**Subtitle (max. 30):** Your AI worker at a glance
**Category:** Developer Tools (secondary: Productivity)
**Age rating:** 4+

## Promotional text (max. 170)
See on the go whether your local AI worker is running as it should: Lock Screen widgets, plus charts, queue and jobs.

## Description
Nachtwache is the companion app to the open-source dashboard of the same name for local AI workers (such as Clawbot or Hermes) that runs on your own computer. The app shows whether the worker is working, idle, stuck or failing, without walking over to the machine.

• Lock Screen and Home Screen widgets: state, queued and finished jobs, speed
• Overview with charts: tokens per second, GPU, memory, CPU
• Queue and all jobs with progress, result and detail
• A warning when your computer stops answering, instead of showing old numbers as current
• Pairing by QR code in seconds; everything encrypted, your computer's certificate is pinned
• No accounts, no ads, no analytics; data only travels between your phone and your computer
• Demo mode with sample data

Requires a running Nachtwache on your computer (free, open source; source and guide on GitHub: github.com/DGi-Solutions/nachtwache). To reach it away from home, you set up access to your computer yourself (see the guide on GitHub).

## Keywords (max. 100 characters)
AI,worker,dashboard,widget,lock screen,local,Ollama,LLM,monitoring,tokens,GPU,queue

## App Review notes
This is the companion app to a self-hosted dashboard (open source, github.com/DGi-Solutions/nachtwache); it needs a server instance of the user's own, which a reviewer does not have. Therefore there is a **demo mode**: on first launch the setup screen opens; tap "Demo ansehen (ohne Server)" at the very bottom. All screens (Overview, Jobs) then show sample data. Widgets: touch and hold the Home Screen, tap Plus, choose Nachtwache; without a server they show "einrichten" (set up).
Network: the app only connects over https to the address the user paired (usually on the local network) and pins that server's certificate by fingerprint; hence the local network usage description. No account, no sign-in, no purchases, no ads, no third-party SDKs.
Encryption: standard operating-system TLS only (exempt, ITSAppUsesNonExemptEncryption = NO).

## Privacy (App Privacy answers in App Store Connect)
**Data collection: "Data not collected".** The app sends no data to the developer or to third parties; it only reads from the user's own computer. Tracking: no.

## What's new (version 1.1)
• Running now: the current job with progress and estimated time left, also in the widget
• Savings: what your local tokens would have cost. With the current dashboard you choose the model to compare with
• Graphics card with model and specs, plus CPU and memory speed
• Security scans and tasks, if your computer reports them
• Arrange the overview tiles yourself: touch, hold and drag
