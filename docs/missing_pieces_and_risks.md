# Jarvis Project Gaps, Risks, and Missing Pieces

This file is a catch-all for things that are easy to overlook when starting the proof of concept.

---

# 1. Decide text-first versus voice-first

The current plan should be:
- **text-first**
- then Discord
- then voice

Why:
- easier debugging
- easier testing
- avoids conflating AI issues with microphone/audio issues

If voice is added too early, debugging becomes much slower.

---

# 2. Decide whether phase 1 uses push-to-talk or wake word

Recommended:
- **push-to-talk first**
- optional wake word later in phase 1
- real wake-word design in phase 2

Reason:
- privacy
- easier testing
- fewer false triggers
- less audio plumbing up front

---

# 3. Decide provider policy now, not later

Recommended default:
- household/private data -> local or direct tool only when possible
- coding -> cloud allowed
- family-sensitive topics -> local only
- risky device actions -> no cloud-required path

Even if local models are not ready yet, define the policy now in code and config.

---

# 4. Build a provider abstraction before any real prompt work

This is one of the highest-value decisions.

Every feature should call an internal provider interface, not:
- OpenAI directly
- Ollama directly
- local model code directly

Without this, migration to local later becomes painful.

---

# 5. Tool contracts need to be explicit

Each tool should have:
- clear input schema
- clear output schema
- deterministic behavior
- errors that are visible to logs

For example:
- `add_to_list(list_name, item_text)`
- `get_list(list_name)`
- `get_calendar_summary(person_name, date)`
- `find_recipes(ingredients, tags=None)`

Keep tools dumb and reliable.

---

# 6. You need demo data early

The project will feel fake if there is no interesting data.

Create seed data for:
- people
- grocery list
- hardware list
- recipes
- calendar events
- speaker/device names

That lets you test flows before real integrations are connected.

---

# 7. Naming matters more than it seems

Pick stable names now for:
- rooms
- devices
- people
- speaker targets
- source interfaces

These names will leak into:
- code
- DB rows
- prompts
- logs
- Discord commands
- future automations

Use machine-safe names internally:
- `kitchen`
- `living_room`
- `lower_living`
- `office`
- `theo_room`
- `annabelle_room`
- `basement`

Display names can be prettier later.

---

# 8. Logging is not optional

You should log:
- incoming request
- interface used
- router decision
- provider chosen
- tool called
- output summary
- latency
- failure reason

Without this, debugging hybrid cloud/local behavior gets painful quickly.

---

# 9. Avoid over-investing in the first UI

Phase 1 UI should be ugly but useful.

Needed:
- submit command
- show result
- show logs
- inspect provider/tool decision
- inspect list/calendar/recipe data

Not needed yet:
- polished animations
- final kitchen layout
- production-grade responsive design

---

# 10. Security and privacy need minimum viable rules now

Even in a proof of concept:
- keep secrets in `.env`
- do not commit tokens
- keep a local-only mode
- log cloud/local routing decisions
- make risky actions require confirmation

If you add real device control, create a deny-by-default rule for:
- locks
- garage doors
- alarm systems

---

# 11. Think in terms of interfaces, not channels

You will eventually have multiple entry points:
- local browser
- Discord
- voice
- kitchen display
- maybe VS Code / coding interface

All of them should hit the same internal app API and router.

Do not fork the business logic by interface.

---

# 12. The first smart-home actions should be fake or harmless

Recommended first controllable actions:
- LED string
- test smart plug
- dummy software toggle
- speaker target selection registry

Avoid starting with:
- locks
- thermostats
- garage doors
- anything safety-critical

---

# 13. Decide how coding fits the architecture

Coding should be a task type, not a separate app if possible.

Recommended task types:
- home_control
- retrieval
- summarization
- family_assistant
- coding

Then the router can decide:
- direct tool
- local provider
- cloud provider

This keeps future "talk to Codex while working out" aligned with the same app architecture.

---

# 14. Plan for config and profile files

Not everything belongs in the DB initially.

Good candidates for config files:
- prompt templates
- room names
- environment defaults
- family profiles
- provider policies
- device aliases

That makes experimentation faster.

---

# 15. Testing plan is missing unless you write it down

Add at least these test categories:

## Unit tests
- list service
- recipe search
- router decision logic
- provider selection logic

## Integration tests
- Discord command -> router -> tool
- voice transcript -> router -> response
- provider fallback behavior

## Smoke tests
- app starts
- DB opens
- sample commands succeed

---

# 16. Backup and export strategy should exist early

Even in phase 1:
- backup the SQLite DB
- export recipes/lists to JSON occasionally
- version control seed/config files

This prevents prototype data loss from becoming demoralizing.

---

# 17. Realistic success criteria

The proof of concept is successful if:
- commands flow through one consistent architecture
- lists/calendar/recipes work from text
- Discord works
- voice works in at least one controlled loop
- provider switching works
- logs explain what happened

The proof of concept is **not** required to be:
- always on
- beautiful
- whole-house
- fully local
- production hardened

---

# 18. Recommended initial milestone order

1. Repo setup
2. SQLite schema + seed data
3. Lists tool
4. Recipes tool
5. Calendar summary tool
6. Router
7. Provider abstraction
8. Browser UI
9. Discord interface
10. Voice interface
11. Device stubs
12. Cloud/local policy refinement

---

# 19. Recommended first command set

Use a fixed command list at first:

- add milk to groceries
- show groceries
- what is on my calendar today
- what does Theo have today
- find a recipe with chicken and rice
- turn on office test light
- play music on kitchen speaker
- summarize my day
- help me code <topic>

That makes regression testing much easier.

---

# 20. The most important architectural rule

The system should be able to answer this question for every interaction:

> What came in, how was it classified, what tool/provider was used, and why?

If that remains visible, the project will stay debuggable as it grows.

---

# 21. Calendar/email data mode policy

Recommended policy:
- calendar and email should be live-read first from provider APIs
- lists should remain persistent in local SQLite
- in always-on mode, add a once-daily calendar cache refresh for offline fallback

This keeps day-to-day behavior fresh while still giving the household a degraded mode during internet outages.

---

# 22. Per-user language profiles and synonym registry

Long-term requirement:
- define a profile layer for each household user (for example Alex, Natasha, kids)
- store profile-level language preferences:
  - common phrasing style
  - preferred names/aliases for people/devices/lists
  - default clarification style
- maintain a human-editable synonym registry for command/function mapping
  - canonical command intent
  - phrase aliases/synonyms
  - optional per-profile overrides

Why this matters:
- avoids hardcoding phrase edge cases across router code
- lets each person speak naturally without retraining the whole system
- keeps command behavior explainable and auditable as the house grows

