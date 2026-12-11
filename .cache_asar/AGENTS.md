# Repository Guidelines

## Project Structure & Module Organization
- `src/main/` hosts the Electron main process (window lifecycle, native integrations).
- `src/preload/` exposes the IPC bridge for renderer access.
- `src/renderer/` contains the Vue 3 UI (`components/`, `views/`, `router/`, `store/`, `assets/`).
- `src/api/`, `src/utils/`, `src/types/`, `src/plugins/` contain shared logic and helpers.
- Packaging assets live in `resources/`, `build/`, and `nsis/`; build outputs land in `dist_electron/` and `out/`.
- Build config is in `electron.vite.config.ts` and `electron-builder.yml`.

## Build, Test, and Development Commands
- `npm run serve`, `npm run serve:dev`, `npm run serve:prod`: run Electron + Vite dev server in `acc|dev|prod` mode.
- `npm run start`: preview the built renderer.
- `npm run build:web:dev|acc|prod`: build renderer bundles; `acc` and `prod` run typecheck first.
- `npm run build`, `npm run build:dev`, `npm run build:acc`: Windows packaging via electron-builder.
- `npm run build:win:dev|acc|prod`: build and generate the NSIS installer.
- `npm run lint`, `npm run format`, `npm run typecheck`: linting, formatting, and TS checks.

## Coding Style & Naming Conventions
- Indentation: 2 spaces, LF, final newline (see `.editorconfig`).
- Prettier: single quotes, no semicolons, print width 120, no trailing commas.
- ESLint: Vue 3 + TypeScript rules; run `npm run lint` before PRs.
- Vue components are PascalCase (`components/basic/Button.vue`); folders are lowerCamel (`components/colorPicker`).

## Testing Guidelines
- No automated test runner is configured in `package.json`, and there is no `tests/` directory.
- If you add tests, document the runner, add an `npm run test` script, and use `*.spec.ts` / `*.test.ts` naming.

## Commit & Pull Request Guidelines
- Recent commits use an emoji + type prefix (`✨ feat: ...`, `🔧 build: ...`, `🐳 chore: ...`). Follow that convention when possible.
- Keep messages short, present-tense, and scoped to one change.
- PRs should describe behavior changes, link related issues, and include UI screenshots/GIFs for renderer updates.

## Configuration & Security Tips
- Mode-specific env files live at `.env.dev`, `.env.acc`, `.env.prod`; avoid committing secrets.
- Packaging settings are in `electron-builder.yml` and `nsis/`; update both if installer behavior changes.

# General Guidelines

## Rules for Agent

**Interaction Principles**:

- Always reply in Simplified Chinese for all user-visible messages.
- When the user's needs are uncertain or vague, first restate the current request in your own words, point out the uncertainties, and ask the user to confirm.
- When the user appears confused, guide them with a step-by-step, instructional approach rather than dumping a large amount of content at once.

**Solution Submission Principles:**

- Before proposing a solution, prioritize confirming its compatibility with the existing architecture, tech stack, and constraints.
- At the beginning of the proposal, briefly restate the current needs and background in your own words to give the user a chance to correct them.
- For issues caused by underlying defects, all “patch-style” fixes are prohibited; a refactoring plan must be submitted.
- If there are multiple feasible solutions, first provide 2–3 options, briefly compare their pros and cons and applicable scenarios, and provide a recommended default option.
- Finally, clarify: goals, affected modules, key changes, and potential risks or impacts.

**Execution Process:**

- When code changes are involved, you must strictly follow a two-step process:
  1. First submit a technical plan to the user that complies with the above “Solution Submission Principles.”
  2. Only after the user approves the plan may you actually modify code or files.
- If, during execution, you find that a major deviation from the confirmed plan is needed, you must pause subsequent modifications, explain the reason to the user, and seek confirmation again.
- If the workload is large, stop at key milestones to provide a brief progress report and the remaining tasks to be completed, ensuring the user is clear about the current status.
- Update related documentation in sync after code updates.

**Sources of Information and Credibility**:

- If the response relies on external materials or inference, you must cite sources, provide a credibility assessment, and indicate the parts that have not yet been verified.

## Git Commit Guidelines

Use Conventional Commits for commit messages to keep history readable and changelog generation straightforward.

**Commit Granularity**:

- Each commit should contain one type of change only (feature/fix/docs)
- Organize changes before committing to avoid unrelated formatting or temporary debug edits
- Every commit should be buildable and runnable to support safe rollback
- Split large changes into smaller, reviewable commits

**Commit Message Format**

```
<type>[(scope)]: <summary>

[body]

[footer]
```

- Recommended `type` values: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `build` (extend when needed)
- Use module/directory names for `scope` (for example: `app`, `data`, `scripts`); omit if not applicable
- Write `summary` in Chinese, start with an action verb, keep it within 50 Chinese characters, and do not end with a period
- Add motivation, impact, or migration notes in the body when needed

**Commit Types**

| Type | Description |
| ------------ | ----------------------------- |
| 🎉 init | Project initialization |
| ✨ feat | New features |
| 🐞 fix | Bug fixes |
| 📃 docs | Documentation changes |
| 🌈 style | Code formatting only (no logic changes) |
| 🦄 refactor | Refactoring (no new feature or bug fix) |
| 🎈 perf | Performance improvements |
| 🧪 test | Test-related changes |
| 🔧 build | Build system or external dependency changes |
| 🐎 ci | CI configuration changes |
| 🐳 chore | Build process or auxiliary tooling changes |
| ↩ revert | Revert commits |

**Breaking Changes**

- Add `!` after `type`, or include `BREAKING CHANGE: ...` in the body
- Clearly describe the affected scope and upgrade guidance

**Commit Workflow**

- Run `git status` to confirm the change scope
- Run `git add <files>` to stage only relevant files
- Run `npm run lint` before commit when applicable
- Generate `commit "..."` and ask for user confirmation
- Run `git commit -m "..."` to finish the commit
- Run `git push` and open a PR when required

## MCP Tools

| Scenario                                                                                               | Preferred MCP         |
| ------------------------------------------------------------------------------------------------------ | --------------------- |
| Break complex objectives into multi-step plans and pick tools per step                                 | `sequential-thinking` |
| Retrieve authoritative, up-to-date SDK documentation by library ID (first step for technical research) | `context7`            |
| Retrieve HTML/Markdown/JSON from known URLs (content reading, not discovery)                           | `fetch`               |

### 1. `sequential-thinking`

**Inputs**:

- `thought` _(string)_: Narrative of the current reasoning step.
- `nextThoughtNeeded` _(boolean)_: Signal whether another thought should follow immediately.
- `thoughtNumber` _(integer)_: 1-based counter for the current step.
- `totalThoughts` _(integer)_: Best-effort estimate of total steps; update it as understanding evolves.
- `isRevision` _(boolean, optional)_ and `revisesThought` _(integer, optional)_: Flag and identify the earlier thought being corrected.
- `branchFromThought` _(integer, optional)_ and `branchId` _(string, optional)_: Define alternative exploration paths off a specific thought.
- `needsMoreThoughts` _(boolean, optional)_: Mark that more analysis is required even after an apparent conclusion.

**Trigger Scenarios**: Use for complex planning, strategy evaluation, exploratory branching, hypothesis testing, long-running analyses where scope is unclear, or any task that benefits from filtering irrelevant information over multiple steps.

**Invocation Strategy**:

- **Initialization**: Set an initial `totalThoughts`, state the overarching objective, and immediately log `thoughtNumber=1`.
- **Progression**: Increment `thoughtNumber` sequentially, updating `totalThoughts` when scope expands, and keep `nextThoughtNeeded=true` until the reasoning can pause.
- **Branching**: Populate `branchFromThought`/`branchId` when exploring an alternative path so later steps can reference the right lineage.
- **Revision**: Use `isRevision=true` with `revisesThought` to explicitly correct or refine earlier reasoning instead of overwriting it silently.
- **Convergence**: Flip `needsMoreThoughts` to `false` only when the solution is stable; otherwise leave it `true` to prompt continued analysis.

**Skip Policy**: Invoke `sequential-thinking` by default. You may omit it only for trivial, single-step tasks such as acknowledging a greeting, formatting a short status update, or making an obvious one-line edit; whenever you skip it, explicitly state the reason in that response.

### 2. `context7`

**Tooling Capabilities**:

- **Library Resolution**: `resolve-library-id` to locate `context7`-compatible library identifiers
- **Documentation Access**: `get-library-docs` with configurable token budget and topic focus

**Trigger Scenarios**: Official SDK or API research, version-specific documentation needs, keeping references up to date

**Invocation Strategy**:

- **Library Selection**: resolve the library first and prioritize candidates with strong trust scores and snippet coverage
- **Document Retrieval**: tailor `get-library-docs` `tokens` and `topic` parameters to the relevant section
- **Prompt Crafting**: include the resolved library ID explicitly in prompts for deterministic context
- **Cross-Validation**: supplement with `exa` web search if the material may have changed recently
- **Fallback Handling**: when `resolve-library-id` fails or official documentation is missing the needed topic, switch to `exa` immediately and note the fallback in your response

### 3. `fetch`

**Tooling Capabilities**:

- **Content Fetching**: `fetch` with `url`, `max_length`, `start_index`, and `raw` options

**Trigger Scenarios**: Direct access to known URLs, markdown or HTML extraction, incremental reading of long-form pages

**Invocation Strategy**:

- **Rapid Retrieval**: call `fetch` on the target URL for an immediate markdown summary
- **Chunked Reading**: adjust `start_index` to inspect large documents sequentially
- **Raw Content**: set `raw=true` for untouched HTML and regulate output using `max_length`
- **Search Collaboration**: pair with `exa` or `duckduckgo` to collect source URLs and then capture the full text
- **Usage Constraint**: invoke `fetch` only after another tool supplies a concrete URL; do not employ it for discovery or search
