# Jarvis Build Plan

## Project goal

Build a home assistant that starts as a proof of concept on an existing desktop, then evolves into an always-on house system with switchable local/cloud intelligence, voice access, Discord access, family-safe rules, and a kitchen display.

The most important design rule is:

> Build the house system around **tools, routing, and interfaces**, not around any one AI provider.

That keeps the code portable as we move from cloud-backed proof of concept to hybrid/local deployment.

---

## Guiding principles

1. **Fast commands should not depend on heavy AI**
   - lights
   - list capture
   - speaker targeting
   - simple retrieval

2. **AI should be pluggable**
   - local
   - cloud
   - hybrid by task type

3. **The system should degrade gracefully**
   - if the AI is down, tools should still work
   - if voice is down, Discord and text UI should still work

4. **Phase 1 should prove architecture, not perfect the final hardware**
   - current desktop
   - headset / microphone
   - monitor
   - local web UI
   - Discord

---

# Phase 1 - Desktop proof of concept

## Hardware
Run everything on the existing desktop:
- 16 GB RAM
- RTX 2080
- existing monitor
- existing headset / microphone
- existing speakers or headset audio

## Core outcomes
Phase 1 should prove these core workflows:

### Required
- calendar summary generation
- list creation and retrieval
- Discord interface
- voice interface

### Strongly recommended
- recipe retrieval
- test device control stubs
- Bluetooth target registry / simulated music routing
- cloud/local provider switching
- event logging
- permissions / family-safe behavior stubs

## Scope of phase 1

### 1. Text-first house brain
Build a small local application that can:
- add item to grocery list
- retrieve grocery list
- create named lists
- summarize today's calendar for a person
- return stored recipes by ingredient or tag
- respond through browser UI and Discord

### 2. Voice proof
Add a single-user voice loop:
- push-to-talk first, wake word later
- speech-to-text
- route transcript into the same command system as text
- text-to-speech response

### 3. Provider abstraction
Support:
- local provider
- cloud provider
- hybrid routing

Examples:
- house commands -> no-LLM or tiny local logic
- calendar summarization -> cloud or local
- recipe search -> local retrieval, optional LLM phrasing
- coding help -> cloud for now

### 4. Mock device control
Before real smart-home control, build stubs:
- LED string on/off
- simulated room lights
- Bluetooth speaker target selection
- "play on kitchen speaker" style command parsing

### 5. Basic persistence
Use SQLite for:
- lists
- recipes
- people
- devices
- conversations / events
- provider settings
- permissions / profiles

## Phase 1 deliverables

By the end of phase 1, these should work:

1. Text UI or local API accepts commands
2. Discord can send the same commands
3. Voice can send the same commands
4. Lists persist and can be queried
5. Calendar summaries work for at least mock or live test data
6. Recipe retrieval works from local data
7. A command router decides whether to call:
   - direct tool
   - local model
   - cloud model
8. The system logs every interaction
9. Basic family rules can change output behavior

## Phase 1 non-goals
Do not try to complete these yet:
- whole-house microphones
- permanent always-on server
- perfect wake word
- final smart-home wiring
- final multi-room audio
- large local coding models
- production-grade security

---

# Phase 2 - Hybrid home pilot

Phase 2 moves from "desktop experiment" to "usable in the house".

## Hardware direction
- dedicated always-on server begins
- kitchen display added
- 1 to 2 room nodes added
- still allow cloud fallback
- local model use increases

## Main goals

### 1. Real interfaces
- kitchen dashboard
- one reliable room voice node
- Discord remote access
- browser control panel

### 2. Real integrations
- actual calendar integration
- actual Enphase solar integration
- actual list/recipe flows
- real Bluetooth / music targeting if feasible
- first smart-home device integrations

### 3. Reliability improvements
- service startup scripts
- config management
- logs and health checks
- backups of SQLite
- local cache for important data
- always-on mode policy: read Google Calendar live when internet is available, and keep a daily offline calendar cache refresh as fallback for outages

### 4. Privacy model
- wake-word or push-to-talk gating
- no passive transcription by default
- per-user or per-profile behavior rules
- per-user language adaptation packs (preferred phrasing, shorthand, clarification style)
- profile-scoped synonym maps for command interpretation (for example calendar/list/device wording)
- clear cloud/local routing rules

## What phase 2 proves
- same codebase can run on dedicated hardware
- interfaces are portable
- tool layer is stable
- cloud/local switching is real, not theoretical
- 1-2 rooms can work without redesign

---

# Completed product - Long-term vision

## House architecture
A modular home operating system with the following layers:

### Interfaces
- voice nodes in multiple rooms
- kitchen display
- Discord remote access
- browser/mobile UI
- optional IDE/coding interface

### Router
Routes requests to:
- direct tools
- local model
- cloud model
- coding provider

### Tools
- lists
- calendar
- recipes
- solar / Enphase
- lights
- music / speaker routing
- notifications
- device control
- eventually email and other household information

### Memory and storage
- local DB for structured memory
- optional vector search later
- logs
- profiles
- profile customization records (tone, defaults, phrase preferences)
- preferences
- rules
- device registry
- human-editable synonym/alias config files for routing and tool mapping

### Provider layer
- local provider
- cloud provider
- hybrid policy engine

## Completed product capabilities

### Household
- list making and retrieval
- daily summaries
- recipes and ingredient search
- room-targeted voice interaction
- device control
- simple family reminders
- remote Discord access

### Family-safe behavior
- children get hint-oriented responses
- adults can get direct answers
- risky commands require confirmation
- local-only routing for sensitive data

### Coding and advanced use
- optional cloud coding assistant
- optional local coding assistant later
- same system can be accessed from a kitchen display or remote terminal
- coding tasks can be routed differently than household tasks

---

# Migration strategy

## What should carry over from phase 1
Target at least 80-90% code reuse by keeping these stable:
- folder structure
- tool contracts
- DB schema
- provider interface
- router API
- event logging
- permissions logic
- UI contracts

## What will change later
- deployment method
- final voice stack
- final hardware node implementation
- final local model selection
- final integrations and auth secrets handling

---

# Recommended immediate next step

Use the current desktop to build a **single-machine development stack** with:
- FastAPI or equivalent local API
- SQLite
- Discord bot
- local browser UI
- provider abstraction
- first 4 tools:
  - lists
  - calendar
  - recipes
  - device stub / LED control

Once that works, add voice.


